import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { currentSession, request } from '../../services/api.js';
import useRequest from '../../services/useRequest.js';
import Icon from '../../components/Icon.jsx';
import { FoodPhoto } from '../../components/FoodPhotography.jsx';
import ConsentField from '../../components/ConsentField.jsx';
import { service } from '../../services/nutriplan.js';
import { runWithConsent } from '../../services/consent.js';
import { useResource } from '../../hooks/useResource.js';
import { ResourceState } from '../../components/Feedback.jsx';
import { allergyLabels } from '../family_profiles/conditions.js';
import { NutritionAdvice, NutritionFacts } from '../../components/NutritionFacts.jsx';

import MedicalAdvicePanel from './MedicalAdvicePanel.jsx';

const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });

function VisionStatus({ vision, onManualEntry }) {
  const state = !vision ? 'checking' : vision.status === 'available' ? 'ready' : 'unavailable';
  const content = {
    checking: { icon: 'clock', title: 'Đang kiểm tra dịch vụ nhận diện…', description: 'Bạn vẫn có thể chọn món thủ công trong lúc chờ.' },
    ready: { icon: 'check', title: 'Nhận diện ảnh đã sẵn sàng', description: 'Chọn ảnh bữa ăn để AI gợi ý món và khẩu phần.' },
    unavailable: { icon: 'alert-circle', title: 'Nhận diện ảnh tạm thời chưa khả dụng', description: 'Bạn vẫn có thể ghi lại bữa ăn bằng cách chọn món từ danh mục.' },
  }[state];
  return <div className={`capture-status capture-status--${state}`}>
    <div className="capture-status__message" role="status" aria-live="polite" aria-atomic="true">
      <span className="capture-status__icon"><Icon name={content.icon} size={19} /></span>
      <div><strong>{content.title}</strong><p>{content.description}</p></div>
    </div>
    {state !== 'ready' && <button className="capture-status__manual" type="button" onClick={onManualEntry}>
      <Icon name="plus" size={16} />Chọn món thủ công
    </button>}
  </div>;
}

const clamp = (value) => Math.min(1, Math.max(0, value));
const rectangle = ([x1, y1], [x2, y2]) => [Math.min(x1, x2), Math.min(y1, y2), Math.max(x1, x2), Math.max(y1, y2)];

function PhotoPreview({ urls, regions, disabled, onChooseRegion, selectedRegion }) {
  const [selected, setSelected] = useState(0);
  const [drawing, setDrawing] = useState(false);
  const [anchor, setAnchor] = useState(null);
  const [cursor, setCursor] = useState([.5, .5]);
  const drag = useRef(null);
  const imageFrame = useRef(null);
  const isDrawing = Boolean(onChooseRegion && drawing);
  const index = Math.min(selected, urls.length - 1);
  const boxes = regions.filter((region) => region.imageIndex === index);
  const preview = isDrawing && anchor ? rectangle(anchor, cursor)
    : selectedRegion?.imageIndex === index ? selectedRegion?.bbox : null;

  function resetDrawing() {
    drag.current = null;
    setAnchor(null);
    setDrawing(false);
  }

  function point(event) {
    const bounds = event.currentTarget.getBoundingClientRect();
    return [clamp((event.clientX - bounds.left) / bounds.width),
      clamp((event.clientY - bounds.top) / bounds.height)];
  }

  function finish(first, last) {
    const bbox = rectangle(first, last);
    if (bbox[2] - bbox[0] < .01 || bbox[3] - bbox[1] < .01) return false;
    resetDrawing();
    onChooseRegion({ imageIndex: index, bbox });
    return true;
  }

  function pointerDown(event) {
    if (!isDrawing || disabled || !event.isPrimary || event.button !== 0) return;
    const position = point(event);
    drag.current = { id: event.pointerId, start: anchor ?? position, hadAnchor: Boolean(anchor) };
    event.currentTarget.setPointerCapture(event.pointerId);
    setAnchor(anchor ?? position);
    setCursor(position);
  }

  function pointerUp(event) {
    if (drag.current?.id !== event.pointerId) return;
    const { start, hadAnchor } = drag.current;
    drag.current = null;
    const end = point(event);
    if (isDrawing && !disabled && !finish(start, end) && hadAnchor) setAnchor(end);
  }

  function keyboard(event) {
    if (!isDrawing || disabled) return;
    const directions = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    const direction = directions[event.key];
    if (direction) {
      event.preventDefault();
      const step = event.shiftKey ? .1 : .02;
      setCursor(([x, y]) => [clamp(x + step * direction[0]), clamp(y + step * direction[1])]);
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (!anchor) setAnchor(cursor);
      else finish(anchor, cursor);
    } else if (event.key === 'Escape') resetDrawing();
  }

  function drawBox(bbox, name, id, pending = false) {
    const [x1, y1, x2, y2] = bbox;
    return <div key={id} className={'detection-box' + (x1 > .65 ? ' detection-box--right' : '')
      + (pending ? ' detection-box--pending' : '')} style={{
      left: x1 * 100 + '%', top: y1 * 100 + '%',
      width: (x2 - x1) * 100 + '%', height: (y2 - y1) * 100 + '%',
    }}>{name && <span>{name}</span>}</div>;
  }

  return <section className="preview-panel panel" aria-label="Ảnh bữa ăn">
    {index >= 0 ? <div className="photo-preview">
      {urls.length > 1 && <div className="photo-preview__tabs" aria-label="Chọn ảnh để xem">
        {urls.map((url, position) => <button key={url} type="button" aria-pressed={index === position}
          onClick={() => { resetDrawing(); setSelected(position); }}>Ảnh {position + 1}</button>)}
      </div>}
      <div ref={imageFrame} className={'photo-preview__image' + (isDrawing ? ' photo-preview__image--drawing' : '')}
        tabIndex={onChooseRegion ? 0 : undefined} onKeyDown={keyboard} onPointerDown={pointerDown}
        onPointerMove={(event) => { if (isDrawing && !disabled && anchor && event.isPrimary) setCursor(point(event)); }}
        onPointerUp={pointerUp} onPointerCancel={resetDrawing} role={onChooseRegion ? 'group' : undefined}
        aria-label={onChooseRegion ? 'Vùng ảnh để chọn món' : undefined}>
        <img src={urls[index]} alt={'Ảnh bữa ăn ' + (index + 1)} draggable={false} />
        {boxes.map(({ id, bbox, name }) => drawBox(bbox, name, id))}
        {preview && drawBox(preview, isDrawing ? '' : 'Vùng đã chọn', 'pending', true)}
        {isDrawing && <span className="region-cursor" aria-hidden="true"
          style={{ left: cursor[0] * 100 + '%', top: cursor[1] * 100 + '%' }} />}
      </div>
      {regions.length > 0 && <p className="helper">{boxes.length ? boxes.length + ' vùng nhận diện trong ảnh này' : 'Ảnh này chưa có vùng nhận diện'}</p>}
      {onChooseRegion && <button className="button button--primary photo-preview__draw"
        type="button" aria-pressed={isDrawing} disabled={disabled} onClick={() => {
        if (drawing) resetDrawing();
        else { setCursor([.5, .5]); setDrawing(true); imageFrame.current.focus(); }
      }}><span className="photo-preview__draw-icon" aria-hidden="true" />
        {isDrawing ? 'Hủy khoanh vùng' : 'Khoanh món chưa nhận diện'}</button>}
      {isDrawing && <p className="helper">Kéo hoặc chọn hai góc đối diện. Với bàn phím, dùng phím mũi tên và Enter để chọn từng góc.</p>}
    </div> : <div className="preview-empty"><Icon name="plate" size={68} /><p>Ảnh của bạn sẽ hiển thị ở đây</p></div>}
  </section>;
}

function RegionDishForm({ mealId, region, file, dishes, onAdd, onCancel }) {
  const [estimate, setEstimate] = useState({ pending: true });
  const heading = useRef(null);
  useEffect(() => { heading.current?.focus(); }, []);

  useEffect(() => {
    const controller = new AbortController();
    const body = new FormData();
    body.set('image', file);
    body.set('bbox', JSON.stringify(region.bbox));
    request('/meals/' + mealId + '/portion-estimate', { method: 'POST', body, signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setEstimate({ grams: data.grams }); })
      .catch(() => { if (!controller.signal.aborted) setEstimate({}); });
    return () => controller.abort();
  }, [mealId, region, file]);

  return <article className="region-dish">
    <h3 tabIndex={-1} ref={heading}>Món trong vùng đã chọn · Ảnh {region.imageIndex + 1}</h3>
    <p className="helper" role="status">{estimate.pending ? 'Đang thử ước lượng. Bạn có thể nhập gram của mình.'
      : estimate.grams == null ? 'Chưa có ước lượng từ model. Hãy chọn món và nhập khối lượng bạn ước lượng.'
      : 'Model gợi ý khoảng ' + number.format(estimate.grams) + ' g. Kiểm tra và chỉnh trước khi xác nhận.'}</p>
    <DishForm dishes={dishes} grams={estimate.grams} button="Xác nhận món và gram" onSubmit={onAdd} searchable />
    <button type="button" onClick={onCancel}>Bỏ vùng đã chọn</button>
  </article>;
}

function DishForm({ dishes, grams, button, onSubmit }) {
  const [selected, setSelected] = useState(() => dishes.length === 1 ? String(dishes[0].dishId) : '');
  const [details, setDetails] = useState(null);
  const [weight, setWeight] = useState(grams ?? '');
  const dish = dishes.find((item) => String(item.dishId) === selected);
  const info = details?.dishId === dish?.dishId ? details : dish;
  const referencePortion = Boolean(info?.referencePortion);

  useEffect(() => {
    if (grams != null) setWeight((current) => current || grams);
  }, [grams]);

  useEffect(() => {
    if (!selected || !dish) return;
    const controller = new AbortController();
    request(`/dishes/${selected}`, { signal: controller.signal })
      .then(({ data }) => {
        if (controller.signal.aborted) return;
        setDetails(data);
        setWeight((current) => data.referencePortion ? 1 : current || data.defaultPortionG || '');
      })
      .catch(() => {});
    return () => controller.abort();
  }, [selected, dish?.dishId]);

  function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    onSubmit({
      dishId: Number(data.get('dish')),
      [referencePortion ? 'referenceServings' : 'grams']: Number(data.get('amount')),
    });
  }

  return <form className="meal-row" onSubmit={submit}>
    <label>Món
      <select name="dish" required value={dish ? selected : ''} onChange={(event) => {
        setSelected(event.target.value);
        setWeight(grams ?? '');
      }}>
        <option value="">Chọn món</option>
        {dishes.map((dish) => <option key={dish.dishId} value={dish.dishId}>{dish.name}</option>)}
      </select>
    </label>
    <label>{referencePortion ? 'Số phần theo công thức' : 'Khối lượng (g)'}
      <input name="amount" type="number" required min="0.01" max={referencePortion ? 20 : 10000} step="0.01"
      value={weight} onChange={(event) => setWeight(event.target.value)} /></label>
    <button type="submit">{button}</button>
    {info?.per100g && !referencePortion && <details className="dish-nutrition">
      <summary>Thành phần dinh dưỡng trong 100 g</summary>
      <NutritionFacts nutrition={info.per100g} />
      {info.source?.url && <a href={info.source.url} target="_blank" rel="noreferrer">
        {info.source.name || 'Nguồn dinh dưỡng'}{info.source.recordId && ` · ${info.source.recordId}`}
      </a>}
      {info.allergens?.length > 0 && <p>{info.allergens.map(({ code, status }) =>
        `${status === 'contains' ? 'Có' : 'Có thể có'} ${allergyLabels[code] ?? code}`,
      ).join(' · ')}</p>}
    </details>}
  </form>;
}

async function loadDishes(query, signal) {
  const dishes = [];
  let cursor = 0;
  do {
    const filter = query ? `&q=${encodeURIComponent(query)}` : '';
    const result = await request(`/dishes?limit=100&cursor=${cursor}${filter}`, { signal });
    dishes.push(...result.data);
    cursor = result.meta.nextCursor;
  } while (cursor != null);
  return dishes;
}

export default function CapturePage() {
  const [params, setParams] = useSearchParams();
  const draftId = params.get('draft');
  const [session] = useState(currentSession);
  const [members, setMembers] = useState([]);
  const [memberId, setMemberId] = useState('');
  const [dishes, setDishes] = useState([]);
  const [query, setQuery] = useState('');
  const [searchState, setSearchState] = useState('loading');
  const [mealType, setMealType] = useState('lunch');
  const [meal, setMeal] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [file, setFile] = useState(null);
  const [fileError, setFileError] = useState('');
  const [selectedRegion, setSelectedRegion] = useState(null);
  const [medical, setMedical] = useState(null);
  const [allowLlm, setAllowLlm] = useState(false);
  const manualHeading = useRef(null);
  const [preview, setPreview] = useState('');
  const [vision, setVision] = useState(null);
  const [allowExternal, setAllowExternal] = useState(false);
  const permissions = useResource(service.getSettings);
  const action = useRequest();
  const suggestions = meal?.recognition ?? [];

  useEffect(() => {
    let active = true;
    let pending = false;
    const refresh = () => {
      if (document.hidden || pending) return;
      pending = true;
      request('/services/vision', { auth: false })
        .then((result) => { if (active) setVision(result); })
        .catch(() => { if (active) setVision({ status: 'unavailable' }); })
        .finally(() => { pending = false; });
    };
    refresh();
    const timer = setInterval(refresh, 60000);
    document.addEventListener('visibilitychange', refresh);
    return () => {
      active = false;
      clearInterval(timer);
      document.removeEventListener('visibilitychange', refresh);
    };
  }, []);

  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => {
    if (!session) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setSearchState('loading');
      loadDishes(query.trim(), controller.signal).then((result) => {
        if (controller.signal.aborted) return;
        setDishes(result);
        setSearchState('ready');
      }).catch(() => { if (!controller.signal.aborted) setSearchState('error'); });
    }, query ? 200 : 0);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [session, query]);

  useEffect(() => {
    if (!session) return;
    if (draftId && String(meal?.mealId) === draftId) return;
    action.run(async () => {
      const [profiles, draft] = await Promise.all([
        request(`/members?householdId=${session.householdId}`),
        draftId ? request(`/meals/${draftId}`) : null,
      ]);
      setMembers(profiles.data);
      const selectedMember = draft?.data.memberIds[0] || profiles.data[0]?.memberId || '';
      setMemberId(selectedMember);
      setMeal(draft?.data ?? null);
      setExplanation(null);
    });
  }, [session, draftId]);

  function updateMeal(next) {
    setMeal(next);
    setExplanation(null);
    setMedical(null);
    setSelectedRegion(null);
    if (!draftId) setParams({ draft: next.mealId }, { replace: true });
  }

  function upload(event) {
    event.preventDefault();
    if (!file || vision?.status !== 'available') return;
    const body = new FormData();
    body.set('images', file);
    body.set('householdId', session.householdId);
    body.set('memberIds', JSON.stringify([Number(memberId)]));
    body.set('mealType', mealType);
    if (vision?.provider === 'http') body.set('useExternalVision', 'true');
    const analyze = async () => {
      const result = await request('/meals/analyze', { method: 'POST', body });
      updateMeal(result.data);
    };
    action.run(async () => {
      try {
        if (vision?.provider === 'http') {
          await runWithConsent('send_image_to_ai_provider', allowExternal, analyze);
        } else {
          await analyze();
        }
      } catch (error) {
        if (error.code === 'VISION_UNAVAILABLE') setVision({ status: 'unavailable' });
        throw error;
      } finally {
        setAllowExternal(false);
        permissions.refresh();
      }
    });
  }

  function addDish(item, suggestionId) {
    action.run(async () => {
      const result = meal
        ? await request(`/meals/${meal.mealId}/items`, { method: 'POST', body: { ...item, confirmWeight: true, suggestionId } })
        : await request('/meals', { method: 'POST', body: {
          householdId: session.householdId, mealType, memberIds: [Number(memberId)], items: [item],
        } });
      updateMeal(result.data);
    });
  }

  function editItem(itemId, method, body) {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/items/${itemId}`, { method, body });
      updateMeal(result.data);
    });
  }

  function dismiss(suggestionIds) {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/recognition/dismiss`, {
        method: 'POST', body: { suggestionIds },
      });
      updateMeal(result.data);
    });
  }

  function explain() {
    action.run(async () => {
      setExplanation(null);
      const result = await request(`/meals/${meal.mealId}/explain`, {
        method: 'POST', body: { memberId: Number(memberId), mealRevision: meal.revision, maxWords: 120 },
      });
      setExplanation(result.data);
    });
  }

  function explainMedical() {
    action.run(async () => {
      try {
        const generate = () => request(`/meals/${meal.mealId}/medical-advice`, {
          method: 'POST', body: { memberId: Number(memberId), revision: meal.revision, explainWithLlm: true },
        });
        const result = await runWithConsent('llm_explanation', allowLlm, generate);
        setMedical({ data: result.data });
      } finally {
        setAllowLlm(false);
        permissions.refresh();
      }
    });
  }

  function confirm() {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/confirm`, {
        method: 'POST', body: { eatenBy: [Number(memberId)] },
      });
      setMeal({ ...meal, status: result.data.status });
    });
  }

  if (!session) return <><h1>Chụp bữa ăn</h1><p>Tạo phiên tại <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p></>;
  const confirmed = meal?.status === 'confirmed';
  const hasEstimates = meal?.items.some((item) => item.isEstimate);
  const canRecord = Boolean(meal?.items.length) && !hasEstimates && !selectedRegion;
  const profileAllergies = members.find((person) => person.memberId === Number(memberId))?.allergies ?? [];
  const step = explanation ? 3 : canRecord ? 2 : meal ? 1 : 0;

  return <section className="page capture-page meal-flow">
    <div className="page-top">
      <div><span className="eyebrow">LƯU MỘT BỮA ĂN, GIỮ MỘT THÓI QUEN</span><h1>Chụp bữa ăn</h1><p>Tải ảnh, chọn món và xem tổng dinh dưỡng theo khẩu phần.</p></div>
    </div>
    <ol className="stepper">{['Chụp ảnh', 'Xác nhận món', 'Dinh dưỡng', 'Nêu ý nghĩa'].map((label, index) =>
      <li key={label} className={index <= step ? 'active' : ''} aria-current={index === step ? 'step' : undefined}>
        <span>{index + 1}</span>{label}
      </li>)}
    </ol>
    {action.error && <p className="meal-error" role="alert">{action.error}</p>}
    <ResourceState loading={false} error={permissions.error} onRetry={permissions.refresh} />
    {action.busy && <p role="status">Đang xử lý…</p>}
    {!action.busy && !members.length && <p>Hãy thêm thành viên ở <Link to="/gia-dinh">Gia đình</Link>.</p>}
    <fieldset className="meal-flow__controls" disabled={action.busy || (!members.length && !confirmed)}>
      <div className="capture-grid">
      <section className="panel meal-panel">
        <h2>{meal ? 'Thông tin bữa ăn' : 'Tải ảnh bữa ăn'}</h2>
        <label>Thành viên
          <select value={memberId} disabled={Boolean(meal)} onChange={(event) => setMemberId(event.target.value)}>
            {members.map((person) => <option key={person.memberId} value={person.memberId}>{person.name}</option>)}
          </select>
        </label>
        {!meal && <label>Loại bữa
          <select value={mealType} onChange={(event) => setMealType(event.target.value)}>
            <option value="breakfast">Bữa sáng</option><option value="lunch">Bữa trưa</option>
            <option value="dinner">Bữa tối</option><option value="snack">Bữa phụ</option>
          </select>
        </label>}
        {!meal && !draftId && <form onSubmit={upload} className="stack-form">
          <VisionStatus vision={vision} onManualEntry={() => manualHeading.current?.focus()} />
          <p className="helper">AI chỉ đưa ra gợi ý.</p>
          {!file && vision?.status === 'available' && <p className="helper">Chọn một ảnh để bật nút nhận diện.</p>}
          {vision?.provider === 'http' && <ConsentField kind="send_image_to_ai_provider"
            granted={permissions.data?.consents.send_image_to_ai_provider === true}
            accepted={allowExternal} onChange={setAllowExternal} disabled={permissions.loading || action.busy} required />}
          <label className="upload-zone">
            <input name="images" type="file" accept="image/jpeg,image/png,image/webp" required
              aria-label="Chọn ảnh bữa ăn" disabled={vision?.status !== 'available'}
              onChange={(event) => {
                const selected = event.target.files[0] || null;
                const tooLarge = selected?.size > 3 * 1024 * 1024;
                setFile(tooLarge ? null : selected);
                setFileError(tooLarge ? 'Ảnh tối đa 3 MiB. Chọn JPEG, PNG hoặc WebP.' : '');
                if (tooLarge) event.target.value = '';
              }} />
            <span className="upload-icon"><Icon name="camera" size={32} /></span>
            <b>{file?.name || 'Chọn ảnh bữa ăn'}</b>
            <small>JPEG, PNG hoặc WebP · Tối đa 3 MiB</small>
          </label>
          {fileError && <p role="alert">{fileError}</p>}
          <button className="button button--primary" type="submit" disabled={!file || vision?.status !== 'available' || (vision?.provider === 'http' && (permissions.loading || !!permissions.error))}>Nhận diện món ăn</button>
        </form>}
      </section>
      {(!meal || file) && <div className={`preview-panel panel${file && preview ? '' : ' preview-panel--inspiration'}`}>
        {file && preview
          ? <img src={preview} alt="Ảnh bữa ăn đã chọn" />
          : <div className="capture-inspiration"><FoodPhoto variant="colorful" /><span className="capture-inspiration__label">Ảnh minh họa</span><div><Icon name="camera" size={25} /><h2>Mỗi bữa ăn có một câu chuyện.</h2><p>Chọn ảnh của bạn để bắt đầu ghi lại. Ảnh đã chọn sẽ hiển thị ở đây.</p></div></div>}
      </div>}
      </div>
      {meal?.warnings?.includes('No dishes recognized; add items manually') && !meal.items.length &&
        <p>Ảnh chưa có món nhận diện được. Bạn có thể thêm từ danh mục.</p>}
      {!confirmed && suggestions.length > 0 && <section className="meal-panel">
        <h2>Gợi ý từ ảnh</h2>
        <p>Kiểm tra các vùng trùng nhau, chọn đúng món và xác nhận gram trước khi thêm.</p>
        {suggestions.length > 1 && <button type="button" onClick={() => dismiss(suggestions.map((item) => item.suggestionId))}>Bỏ các gợi ý còn lại</button>}
        {suggestions.map((item) => <article key={item.suggestionId}>
          <h3>{item.name}</h3>
          {item.confidence != null && <p>Điểm nhận diện: {(item.confidence * 100).toFixed(1)}% · không phải độ tin cậy của gram</p>}
          {item.grams != null && <p>Ước lượng từ ảnh {Math.round(item.grams)} g — cần kiểm tra và chỉnh lại theo khẩu phần thực tế.</p>}
          {item.dishes.length > 0
            ? <DishForm dishes={item.dishes} grams={item.grams?.toFixed(2)} button="Xác nhận món và gram"
                onSubmit={(dish) => addDish(dish, item.suggestionId)} />
            : <p>Chưa có món tương ứng trong KB. Có thể tìm trong danh mục bên dưới.</p>}
          <button type="button" onClick={() => dismiss([item.suggestionId])}>
            Bỏ gợi ý
          </button>
        </article>)}
      </section>}
      {!confirmed && (!draftId || meal) && <section className="meal-panel">
        <h2 tabIndex={-1} ref={manualHeading}>Thêm món từ danh mục</h2>
        <label>Tìm theo tên món<input type="search" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        {searchState === 'loading' ? <p role="status">Đang tải món…</p>
          : searchState === 'error' ? <p role="alert">Không tải được danh mục. Hãy thử tìm lại.</p>
            : dishes.length > 0
              ? <DishForm key={query} dishes={dishes} button="Thêm món" onSubmit={addDish} />
              : <p>Không có món khớp với từ khóa.</p>}
      </section>}
      {selectedRegion && <RegionDishForm key={selectedRegion.bbox.join(',')}
        mealId={meal.mealId} region={selectedRegion} file={file} dishes={dishes}
        onAdd={addDish} onCancel={() => setSelectedRegion(null)} />}
      {meal && <section className="meal-panel">
        <h2>{confirmed ? 'Bữa ăn đã ghi nhận' : 'Bữa ăn nháp'}</h2>
        {meal.items.map((item) => <article key={item.itemId}>
          <h3>{item.name}</h3>
          {item.allergens?.length > 0 && <ul aria-label={`Dị nguyên tham chiếu của ${item.name}`}>
            {item.allergens.map(({ code, status }) => <li key={code}>
              {status === 'contains' ? 'Danh mục ghi nhận có' : 'Danh mục ghi nhận có thể có'} {allergyLabels[code] ?? code}
              {profileAllergies.includes(code) && <strong> · Trùng dị ứng trong hồ sơ</strong>}
            </li>)}
          </ul>}
          <form key={`${item.itemId}-${item.grams}-${item.isEstimate}`} className="meal-row" onSubmit={(event) => {
            event.preventDefault();
            const quantity = item.referenceServings != null ? 'referenceServings' : 'grams';
            if (!confirmed) editItem(item.itemId, 'PATCH', { [quantity]: Number(new FormData(event.currentTarget).get('amount')) });
          }}>
            <label>{item.referenceServings == null ? 'Gram' : 'Số phần'} của {item.name}
              <input type="number" name="amount" min="0.01" max={item.referenceServings == null ? 10000 : 20}
                step="0.01" required readOnly={confirmed} defaultValue={item.referenceServings ?? item.grams} /></label>
            {!confirmed && <>
              <button type="submit">{item.isEstimate ? 'Xác nhận gram' : 'Cập nhật gram'}</button>
              <button type="button" onClick={() => editItem(item.itemId, 'DELETE')}>Bỏ món</button>
            </>}
          </form>
          {!item.isEstimate && <details>
            <summary>Dinh dưỡng của {item.name}</summary>
            <NutritionFacts nutrition={item.nutrition} />
          </details>}
        </article>)}
        <h3>Tổng dinh dưỡng</h3>
        <NutritionFacts nutrition={meal.totals} />
        {meal.items.some((item) => !item.isEstimate) && <p className="helper">Số liệu tham chiếu theo khẩu phần. Chỉ số nguồn bỏ trống dùng giá trị 0.</p>}
        {!confirmed && <>
          {hasEstimates && <p className="helper">Tổng dinh dưỡng tính từ những món đã xác nhận gram.</p>}
          {suggestions.length > 0 && <p className="helper">Còn {suggestions.length} gợi ý từ ảnh để chọn hoặc bỏ qua.</p>}
        </>}
        {canRecord && memberId && <div>
          <button type="button" onClick={explain}>Nêu ý nghĩa</button>
          {explanation && <>
            {explanation.generatedBy === 'template' && <p className="helper">LLM chưa phản hồi. Đang hiển thị giải thích có sẵn.</p>}
            <NutritionAdvice advice={explanation.advice}
              names={Object.fromEntries(meal.items.map((item) => [item.dishId, item.name]))} />
            <p>{explanation.disclaimer}</p>
          </>}
        </div>}
        {canRecord && memberId && <details className="meal-medical">
          <summary>Lời khuyên theo bệnh lý</summary>
          <ConsentField kind="llm_explanation" granted={permissions.data?.consents.llm_explanation === true}
            accepted={allowLlm} onChange={setAllowLlm} disabled={permissions.loading || action.busy} />
          <button type="button" onClick={explainMedical}
            disabled={permissions.loading || (!permissions.data?.consents.llm_explanation && !allowLlm)}>
            Xem lời khuyên theo bệnh lý
          </button>
          {medical && <MedicalAdvicePanel state={medical} />}
        </details>}
        {!confirmed && <>
          <button type="button" onClick={confirm} disabled={!canRecord}>Ghi nhận bữa ăn vào nhật ký</button>
          {!canRecord && <p className="helper">Để lưu bữa đã ăn, hãy thêm món và xác nhận gram.</p>}
        </>}
      </section>}
    </fieldset>
    {meal && <Link className="button button--outline" to="/nhat-ky">Mở nhật ký</Link>}
  </section>;
}
