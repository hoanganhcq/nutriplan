import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { currentSession, levels, request } from '../../services/api.js';
import useRequest from '../../services/useRequest.js';
import Icon from '../../components/Icon.jsx';
import ConsentField from '../../components/ConsentField.jsx';
import { service } from '../../services/nutriplan.js';
import { runWithConsent } from '../../services/consent.js';
import { useResource } from '../../hooks/useResource.js';
import { ResourceState } from '../../components/Feedback.jsx';
import { FoodPhoto } from '../../components/FoodPhotography.jsx';
import MedicalAdvicePanel from './MedicalAdvicePanel.jsx';

const alphabet = new Intl.Collator('vi');
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });
const imageTypes = ['image/jpeg', 'image/png', 'image/webp'];
const maxImages = 3;
const estimateMethods = {
  similar_food_mean: 'Trung bình thực phẩm tương tự',
  dish_energy_ratio_mean: 'Trung bình tỉ lệ chất dinh dưỡng trên năng lượng của món tương ứng',
  plain_food_assumption: 'Giả định nguyên liệu nguyên chất, không thêm thành phần khác',
  same_cut_fat_ratio: 'Ước tính theo tỉ lệ chất béo bão hòa của cùng phần thịt chế biến khác cách',
  related_dish_portion: 'Ước tính từ khẩu phần cà pháo muối của Viện Dinh dưỡng. Độ mặn thay đổi theo cách muối.',
  reference_recipe: 'Ước tính theo số phần của công thức tham chiếu',
};
const normalize = (name) => name.toLocaleLowerCase('vi').normalize('NFD')
  .replace(/\p{M}/gu, '').replaceAll('đ', 'd').trim();

function DishPicker({ dishes, selected, onSelect }) {
  const inputId = useId();
  const listId = inputId + '-list';
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const term = normalize(query);
  const matches = dishes.filter((dish) => normalize(dish.name).includes(term));
  const activeId = open && matches[activeIndex] ? listId + '-' + activeIndex : undefined;

  useEffect(() => {
    if (activeId) document.getElementById(activeId)?.scrollIntoView({ block: 'nearest' });
  }, [activeId]);

  function close() {
    setOpen(false);
    setActiveIndex(-1);
  }

  function choose(dish) {
    onSelect(dish);
    setQuery('');
    close();
  }

  function handleKey(event) {
    if (event.key === 'Escape' && open) {
      event.preventDefault();
      close();
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      setOpen(true);
      if (!matches.length) return;
      const nextIndex = event.key === 'ArrowDown'
        ? Math.min(activeIndex + 1, matches.length - 1)
        : activeIndex < 0 ? matches.length - 1 : Math.max(activeIndex - 1, 0);
      setActiveIndex(nextIndex);
    } else if (event.key === 'Enter' && open) {
      event.preventDefault();
      const match = matches[activeIndex] ?? (matches.length === 1 ? matches[0] : null);
      if (match) choose(match);
    }
  }

  return <div className="dish-picker">
    <label htmlFor={inputId}>Món ăn</label>
    <input id={inputId} type="text" role="combobox" aria-expanded={open}
      aria-controls={open ? listId : undefined} aria-activedescendant={activeId}
      aria-autocomplete="list" autoComplete="off" placeholder="Nhập tên món, ví dụ cơm trắng"
      value={selected?.name ?? query} onFocus={() => setOpen(true)} onClick={() => setOpen(true)}
      onBlur={close} onKeyDown={handleKey}
      onChange={(event) => {
        setQuery(event.target.value);
        onSelect(null);
        setActiveIndex(-1);
        setOpen(true);
      }} />
    {open && <div className="dish-picker__popup">
      <ul id={listId} role="listbox" aria-label="Gợi ý món ăn">
        {matches.map((dish, index) => <li key={dish.dishId} id={listId + '-' + index}
          role="option" aria-selected={dish.dishId === selected?.dishId}
          data-active={index === activeIndex} onMouseDown={(event) => event.preventDefault()}
          onClick={() => choose(dish)}>{dish.name}</li>)}
      </ul>
      {!matches.length && <p role="status">Không tìm thấy món trong danh mục.</p>}
    </div>}
  </div>;
}

function DishForm({ dishes, grams, button, onSubmit, searchable = false }) {
  const [selectedId, setSelectedId] = useState(null);
  const gramInput = useRef(null);
  const editedGrams = useRef(false);
  const selected = dishes.find((dish) => dish.dishId === selectedId)
    ?? (!searchable && dishes.length === 1 ? dishes[0] : null);

  useEffect(() => {
    if (gramInput.current && grams != null && !editedGrams.current) gramInput.current.value = grams;
  }, [grams]);

  async function submit(event) {
    event.preventDefault();
    if (!selected) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const quantity = selected.referencePortion
      ? { referenceServings: Number(data.get('referenceServings')) }
      : { grams: Number(data.get('grams')) };
    const success = await onSubmit({ dishId: selected.dishId, ...quantity });
    if (success && searchable) {
      form.reset();
      setSelectedId(null);
    }
  }

  return <form className="meal-row" onSubmit={submit}>
    {searchable ? <DishPicker dishes={dishes} selected={selected} onSelect={(dish) => setSelectedId(dish?.dishId ?? null)} />
      : <label>Món trong danh mục
      <select required value={selected?.dishId ?? ''} onChange={(event) => setSelectedId(Number(event.target.value))}>
        <option value="">Chọn món</option>
        {dishes.map((dish) => <option key={dish.dishId} value={dish.dishId}>{dish.name}</option>)}
      </select>
    </label>}
    {selected?.referencePortion
      ? <label>Số phần theo công thức<input name="referenceServings" type="number"
        required min="0.01" max="20" step="0.01" defaultValue={1} /></label>
      : <label>Khối lượng (g)<input ref={gramInput} name="grams" type="number" required min="0.01" max="10000" step="0.01"
        defaultValue={grams} onChange={() => { editedGrams.current = true; }} /></label>}
    <button type="submit">{button}</button>
  </form>;
}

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

async function loadDishes() {
  const dishes = [];
  let cursor = 0;
  do {
    const result = await request('/dishes?limit=100&cursor=' + cursor);
    dishes.push(...result.data);
    cursor = result.meta.nextCursor;
  } while (cursor != null);
  return dishes.sort((left, right) => alphabet.compare(left.name, right.name));
}

function NutritionValues({ metrics }) {
  const hasEstimates = metrics.some((metric) => metric.estimatedItems > 0);
  return <>
    {hasEstimates && <p className="helper">
      Ký hiệu ≈ cho biết số liệu có phần ước tính. Đối chiếu y khoa dùng số liệu có nguồn cho đúng món.
    </p>}
    <dl className="meal-totals">{metrics.map((metric) => {
      const estimated = metric.estimatedItems || 0;
      const format = (value) => (estimated ? '≈ ' : '') + number.format(value) + ' ' + metric.unit;
      return <div key={metric.key}>
        <dt>{metric.label}</dt>
        <dd>{metric.value == null
          ? (metric.availableSubtotal == null ? 'Không có dữ liệu' : 'Thiếu dữ liệu')
          : format(metric.value)}</dd>
        {metric.value == null && metric.availableSubtotal != null && <dd className="helper">
          {metric.knownItems + estimated}/{metric.totalItems} món có số liệu
          <span className="nutrition-subtotal">
            Tạm tính {format(metric.availableSubtotal)}
          </span>
        </dd>}
        {metric.missingDishNames?.length > 0 && <dd className="helper">
          Chưa có số liệu cho {metric.missingDishNames.join(', ')}
        </dd>}
        {estimated > 0 && <dd>
          <details className="nutrition-estimates">
            <summary>{estimated} món ước tính</summary>
            <ul>
              {metric.estimates.map((entry, index) => <li key={entry.dishName + '-' + index}>
                {entry.dishName} · ≈ {number.format(entry.value)} {metric.unit}
                <small>{estimateMethods[entry.method]}{entry.sampleCount > 0 && ' · ' + entry.sampleCount + ' mẫu'}</small>
                <a href={entry.sourceUrl} target="_blank" rel="noopener noreferrer">Xem nguồn</a>
              </li>)}
            </ul>
          </details>
        </dd>}
      </div>;
    })}</dl>
  </>;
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

export default function CapturePage() {
  const [params, setParams] = useSearchParams();
  const draftId = params.get('draft');
  const [session] = useState(currentSession);
  const [members, setMembers] = useState([]);
  const [memberId, setMemberId] = useState('');
  const [dishes, setDishes] = useState([]);
  const [mealType, setMealType] = useState('lunch');
  const [meal, setMeal] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [regions, setRegions] = useState([]);
  const [manual, setManual] = useState(false);
  const [assessment, setAssessment] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const explanationService = useResource(service.getExplanationService);
  const [nutrition, setNutrition] = useState(null);
  const [advice, setAdvice] = useState(null);
  const [selectedRegion, setSelectedRegion] = useState(null);
  const [notice, setNotice] = useState('');
  const [files, setFiles] = useState([]);
  const [previews, setPreviews] = useState([]);
  const [fileError, setFileError] = useState('');
  const nutritionPanel = useRef(null);
  const captureHeading = useRef(null);
  const noticeTimer = useRef(null);
  const [vision, setVision] = useState(null);
  const [allowExternal, setAllowExternal] = useState(false);
  const [allowLlm, setAllowLlm] = useState(false);
  const permissions = useResource(service.getSettings);
  const manualHeading = useRef(null);
  function focusManualEntry() { setManual(true); setTimeout(() => manualHeading.current?.focus(), 0); }
  const action = useRequest();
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



  const notify = useCallback((message) => {
    clearTimeout(noticeTimer.current);
    setNotice(message);
    noticeTimer.current = setTimeout(() => setNotice(''), 2000);
  }, []);

  useEffect(() => () => clearTimeout(noticeTimer.current), []);

  useEffect(() => {
    const urls = files.map((file) => URL.createObjectURL(file));
    setPreviews(urls);
    return () => urls.forEach((url) => URL.revokeObjectURL(url));
  }, [files]);

  useEffect(() => {
    if (nutrition) nutritionPanel.current?.focus();
  }, [nutrition]);

  useEffect(() => {
    if (!session || (draftId && String(meal?.mealId) === draftId)) return;
    let cancelled = false;
    action.run(async () => {
      const [profiles, catalog, draft, savedAssessments] = await Promise.all([
        request('/members?householdId=' + session.householdId),
        loadDishes(),
        draftId ? request('/meals/' + draftId) : null,
        draftId ? request('/meals/' + draftId + '/assessments') : null,
      ]);
      if (cancelled) return;
      setMembers(profiles.data);
      setDishes(catalog);
      setMemberId((draft ? draft.data.memberIds[0] : profiles.data[0]?.memberId) ?? '');
      setMeal(draft?.data ?? null);
      setFiles([]);
      setRegions([]);
      setSuggestions([]);
      setManual(false);
      const selectedMember = (draft ? draft.data.memberIds[0] : profiles.data[0]?.memberId) ?? '';
      setAssessment(savedAssessments?.data.assessments.find((item) => item.memberId === Number(selectedMember)) ?? null);
      setNutrition(null);
      setAdvice(null);
      setSelectedRegion(null);
    });
    return () => { cancelled = true; };
  }, [session, draftId]);

  function updateMeal(next) {
    setExplanation(null);
    setMeal(next);
    setNutrition(null);
    setAssessment(null);
    setAdvice(null);
    if (!draftId) setParams({ draft: next.mealId }, { replace: true });
  }

  function selectFiles(event) {
    const selected = Array.from(event.target.files);
    event.target.value = '';
    if (!selected.length) return;
    if (files.length + selected.length > maxImages) return setFileError('Chỉ chọn tối đa 3 ảnh cho mỗi bữa.');
    if (selected.some((file) => !imageTypes.includes(file.type) || file.size > 3 * 1024 * 1024)) {
      return setFileError('Ảnh tối đa 3 MiB. Chọn JPEG, PNG hoặc WebP.');
    }
    const names = [...files, ...selected].map((file) => [file.name, file.size, file.lastModified].join('|'));
    if (new Set(names).size !== names.length) return setFileError('Ảnh này đã được chọn.');
    if ([...files, ...selected].reduce((sum, file) => sum + file.size, 0) > 3 * 1024 * 1024) return setFileError('Tổng ảnh tối đa 3 MiB để gửi qua proxy.');
    setFileError('');
    setFiles([...files, ...selected]);
  }

  function upload(event) {
    event.preventDefault();
    if (!files.length || !visionAvailable) return;
    const body = new FormData();
    files.forEach((file) => body.append('images', file));
    body.set('householdId', session.householdId);
    body.set('memberIds', JSON.stringify([Number(memberId)]));
    body.set('mealType', mealType);
    if (vision?.provider === 'http') body.set('useExternalVision', 'true');
    const analyze = async () => {
      const result = await request('/meals/analyze', { method: 'POST', body });
      const found = (result.data.recognition ?? []).map((item, index) => ({ ...item, index }));
      updateMeal(result.data);
      setSuggestions(found);
      setRegions(found.flatMap((item) => (item.regions ?? []).map((region, index) => ({
        ...region, id: item.index + '-' + index, name: item.name,
      }))));
      setDishes(await loadDishes());
    };
    action.run(async () => {
      try {
        if (vision?.provider === 'http') await runWithConsent('send_image_to_ai_provider', allowExternal, analyze);
        else await analyze();
      } catch (error) {
        if (['VISION_UNAVAILABLE', 'PROXY_TIMEOUT', 'PROXY_UNAVAILABLE'].includes(error.code)) setVision({ ...vision, status: 'unavailable' });
        throw error;
      } finally { setAllowExternal(false); permissions.refresh(); }
    });
  }

  function addDish(item, suggestionIndex, region) {
    return action.run(async () => {
      const result = meal
        ? await request('/meals/' + meal.mealId + '/items', { method: 'POST', body: { ...item, confirmWeight: true } })
        : await request('/meals', { method: 'POST', body: {
          householdId: session.householdId, mealType, memberIds: [Number(memberId)], items: [item],
        } });
      updateMeal(result.data);
      if (suggestionIndex !== undefined) dismiss(suggestionIndex);
      if (region) {
        const added = result.data.items.at(-1);
        setRegions((previous) => [...previous, { ...region, id: 'manual-' + added.itemId, name: added.name }]);
        setSelectedRegion(null);
      }
      notify('Đã xác nhận món và khẩu phần.');
      return true;
    });
  }

  function dismiss(index) {
    setSuggestions((previous) => previous.filter((suggestion) => suggestion.index !== index));
  }

  function chooseRegion(region) {
    setSelectedRegion(region);
    setNutrition(null);
    setAssessment(null);
    setAdvice(null);
  }

  function editItem(itemId, method, body) {
    return action.run(async () => {
      const result = await request('/meals/' + meal.mealId + '/items/' + itemId, { method, body });
      updateMeal(result.data);
      if (method === 'DELETE') setRegions((previous) => previous.filter((region) => region.id !== 'manual-' + itemId));
      else notify('Đã cập nhật khẩu phần.');
      return true;
    });
  }

  function calculate() {
    setNutrition(null);
    setAssessment(null);
    setAdvice(null);
    action.run(async () => {
      try {
        const result = await request('/meals/' + meal.mealId + '/nutrition?revision=' + meal.revision);
        setNutrition(result.data);
        notify('Đã tính dinh dưỡng của bữa ăn.');
      } catch (error) {
        if (error.status === 404 && error.code === 'HTTP_ERROR') {
          throw new Error('Backend đang chạy chưa có API tính dinh dưỡng. Khởi động lại backend từ thư mục dự án rồi thử lại.');
        }
        if (error.code === 'NOT_FOUND') {
          throw new Error('Không tìm thấy bữa ăn trong phiên hiện tại. Hãy mở lại bản nháp từ Nhật ký.');
        }
        throw error;
      }
    });
  }

  async function requestAdvice() {
    if (!showResults || !memberId || currentAdvice?.loading) return;
    const pending = { key: adviceKey, loading: true };
    setAdvice(pending);
    try {
      const generate = () => request('/meals/' + meal.mealId + '/medical-advice', {
        method: 'POST',
        body: { memberId: Number(memberId), revision: nutrition.revision, explainWithLlm: true },
      });
      const { data } = await runWithConsent('llm_explanation', allowLlm, generate);
      setAdvice((current) => current === pending ? { key: adviceKey, data } : current);
    } catch (error) {
      setAdvice((current) => current === pending ? { key: adviceKey, error: error.message } : current);
    } finally { setAllowLlm(false); permissions.refresh(); }
  }

  function evaluate() {
    setExplanation(null);
    action.run(async () => {
      const result = await request('/meals/' + meal.mealId + '/assessments', {
        method: 'POST', body: { memberIds: [Number(memberId)] },
      });
      setAssessment(result.data.assessments[0]);
    });
  }

  function explain() {
    action.run(async () => {
      // Recheck capabilities at the point of use, just like the consent itself.
      const { data: capability } = await service.getExplanationService();
      explanationService.setData(capability);
      const generate = async () => {
        const result = await request(`/assessments/${assessment.assessmentId}/explain`, {
          method: 'POST', body: { style: 'simple', maxWords: 120 },
        });
        setExplanation(result.data);
      };
      try {
        if (capability.usesLlm) {
          await runWithConsent('llm_explanation', allowLlm, generate);
        } else {
          await generate();
        }
      } finally {
        setAllowLlm(false);
        permissions.refresh();
      }
    });
  }

  function confirm() {
    action.run(async () => {
      const result = await request('/meals/' + meal.mealId + '/confirm', {
        method: 'POST', body: { eatenBy: [Number(memberId)] },
      });
      const savedLevel = result.data.journalEntries.find((item) => item.memberId === Number(memberId))?.level;
      if (savedLevel) setAssessment((previous) => ({ ...previous, level: savedLevel }));
      setMeal({ ...meal, status: 'confirmed' });
    });
  }

  function captureAnotherMeal() {
    setExplanation(null);
    setMeal(null);
    setFiles([]);
    setFileError('');
    setRegions([]);
    setSuggestions([]);
    setSelectedRegion(null);
    setManual(false);
    setNutrition(null);
    setAssessment(null);
    setAdvice(null);
    setNotice('');
    setParams((previous) => {
      const next = new URLSearchParams(previous);
      next.delete('draft');
      return next;
    }, { replace: true });
    captureHeading.current?.focus();
    captureHeading.current?.scrollIntoView({ block: 'start' });
  }

  if (!session) return <><h1>Chụp bữa ăn</h1><p>Tạo phiên tại <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p></>;
  const confirmed = meal?.status === 'confirmed';
  const memberName = members.find((person) => person.memberId === Number(memberId))?.name;
  const hasEstimates = meal?.items.some((item) => item.isEstimate);
  const nutritionReady = Boolean(meal?.items.length && !hasEstimates && !suggestions.length && !selectedRegion);
  const showResults = nutrition && nutrition.revision === meal?.revision;
  const adviceKey = showResults ? [meal.mealId, nutrition.revision, memberId].join(':') : null;
  const currentAdvice = advice?.key === adviceKey ? advice : null;
  const visionAvailable = vision?.status === 'available';
  const step = showResults || confirmed ? 2 : meal || manual ? 1 : 0;

  return <section className="page capture-page meal-flow">
    <div className="page-top">
      <div><h1 ref={captureHeading} tabIndex={-1}>Chụp bữa ăn</h1><p>Tải ảnh, kiểm tra các món và tính dinh dưỡng cho bữa ăn.</p></div>
    </div>
    <ol className="stepper">{['Chọn ảnh', 'Kiểm tra món', 'Dinh dưỡng'].map((label, index) =>
      <li key={label} className={index <= step ? 'active' : ''} aria-current={index === step ? 'step' : undefined}>
        <span>{index + 1}</span>{label}
      </li>)}
    </ol>
    {action.error && <p className="meal-error" role="alert">{action.error}</p>}
    <div className="meal-toast-region" role="status" aria-atomic="true">{notice && <span>{notice}</span>}</div>
    {action.busy && <p role="status">Đang xử lý…</p>}
    {!action.busy && !members.length && <p>Thêm thành viên ở <Link to="/gia-dinh">Gia đình</Link> trước khi nhận diện hoặc nhập món.</p>}
    <fieldset className="meal-flow__controls" disabled={action.busy}>
      {!meal && <div className="capture-grid">
        <section className="panel meal-panel">
          <h2>Tải ảnh bữa ăn</h2>
          <label>Thành viên
            <select value={memberId} disabled={!members.length} onChange={(event) => setMemberId(event.target.value)}>
              {!memberId && <option value="">Chưa có thành viên</option>}
              {members.map((person) => <option key={person.memberId} value={person.memberId}>{person.name}</option>)}
            </select>
          </label>
          <label>Loại bữa
            <select value={mealType} onChange={(event) => setMealType(event.target.value)}>
              <option value="breakfast">Bữa sáng</option><option value="lunch">Bữa trưa</option>
              <option value="dinner">Bữa tối</option><option value="snack">Bữa phụ</option>
            </select>
          </label>
          {!draftId && <form onSubmit={upload} className="stack-form">
            <VisionStatus vision={vision} onManualEntry={focusManualEntry} />
            {files.length < maxImages && <label className="upload-zone">
              <input aria-label="Chọn ảnh bữa ăn" disabled={!visionAvailable} name="images" type="file" accept={imageTypes.join(',')} multiple onChange={selectFiles} />
              <span className="upload-icon"><Icon name="camera" size={32} /></span>
              <b>{files.length ? 'Thêm ảnh bữa ăn' : 'Chọn ảnh bữa ăn'}</b>
              <small>JPEG, PNG hoặc WebP · Tổng tối đa 3 MiB</small>
            </label>}
            <small>Đã chọn {files.length}/{maxImages} ảnh. Chụp các phần khác nhau của bữa để tránh tính trùng món.</small>
            {fileError && <p className="meal-error" role="alert">{fileError}</p>}
            {files.length > 0 && <ul className="photo-list">{files.map((file, index) => <li key={file.name + index}>
              <span>{file.name}</span>
              <button type="button" aria-label={'Bỏ ảnh ' + file.name} onClick={() => {
                setFiles(files.filter((_, position) => position !== index));
                setFileError('');
              }}>Bỏ</button>
            </li>)}</ul>}
            {vision?.provider === 'http' && <ConsentField kind="send_image_to_ai_provider"
              granted={permissions.data?.consents.send_image_to_ai_provider === true} accepted={allowExternal} onChange={setAllowExternal}
              disabled={permissions.loading || action.busy} required />}
            <button className="button button--primary" type="submit" disabled={!visionAvailable || !files.length || !memberId}>Nhận diện món ăn</button>
            {visionAvailable && !files.length && <p>Chọn một ảnh để bật nút nhận diện.</p>}
            <p><strong>AI chỉ đưa ra gợi ý.</strong> Bạn cần kiểm tra món và điều chỉnh gram trước khi thêm vào bữa ăn.</p>
            {visionAvailable && !manual && <button type="button" onClick={focusManualEntry} disabled={!memberId}>Chọn món thủ công</button>}
          </form>}
        </section>
        <PhotoPreview urls={previews} regions={regions} />
      </div>}
      {(meal || manual || !visionAvailable) && <div className={meal && previews.length ? 'capture-grid capture-grid--review' : undefined}>
      <section className="meal-panel" aria-labelledby="meal-review-title">
        <h2 id="meal-review-title">{confirmed ? 'Bữa ăn đã ghi nhận' : 'Các món trong bữa ăn'}</h2>
        {meal && memberName && <p className="helper">Thành viên · {memberName}</p>}
        {meal && !meal.items.length && !suggestions.length && <p>Chưa có món trong bữa. Bạn có thể thêm từ danh mục bên dưới.</p>}
        {suggestions.length > 0 && <h3>Gợi ý từ ảnh</h3>}
        {suggestions.length > 0 && <p>Kiểm tra tên món và tổng khối lượng ước lượng trước khi xác nhận.</p>}
        {suggestions.map((item) => <article key={item.index}>
          <h3>{item.name}</h3>
          {!item.dishes.some((dish) => dish.referencePortion) && <p>{item.grams == null ? 'Chưa có khối lượng ước lượng' : 'Tổng ước lượng ' + number.format(item.grams) + ' g'}
            {item.detectionCount > 1 && ' · ' + item.estimatedCount + '/' + item.detectionCount + ' vùng có số gram'}
          </p>}
          {item.dishes.length > 0
            ? <DishForm dishes={item.dishes} grams={item.grams?.toFixed(2)} button="Xác nhận món và gram"
              onSubmit={(dish) => addDish(dish, item.index)} />
            : dishes.length > 0 && <DishForm dishes={dishes} grams={item.grams?.toFixed(2)}
              button="Xác nhận món từ danh mục" onSubmit={(dish) => addDish(dish, item.index)} searchable />}
          {item.dishes.some((dish) => dish.referencePortion) && <details>
            <summary>Chọn món khác</summary>
            <DishForm dishes={dishes} grams={item.grams?.toFixed(2)}
              button="Xác nhận món từ danh mục" onSubmit={(dish) => addDish(dish, item.index)} searchable />
          </details>}
          <button type="button" onClick={() => dismiss(item.index)}>Bỏ gợi ý</button>
        </article>)}
        {meal?.items.map((item) => <article key={item.itemId}>
          <h3>{item.name}</h3>
          {confirmed ? <p>{item.referenceServings != null
            ? number.format(item.referenceServings) + ' phần theo công thức'
            : number.format(item.grams) + ' g'}</p> :
            <form key={[item.itemId, item.grams, item.referenceServings, item.isEstimate].join('-')} className="meal-row" onSubmit={(event) => {
              event.preventDefault();
              const data = new FormData(event.currentTarget);
              editItem(item.itemId, 'PATCH', item.referenceServings != null
                ? { referenceServings: Number(data.get('referenceServings')) }
                : { grams: Number(data.get('grams')) });
            }}>
              {item.referenceServings != null
                ? <label>Số phần theo công thức<input type="number" name="referenceServings"
                  min="0.01" max="20" step="0.01" required defaultValue={item.referenceServings} /></label>
                : <label>Khối lượng (g)<input type="number" name="grams" min="0.01" max="10000"
                  step="0.01" required defaultValue={item.grams} /></label>}
              <button type="submit">{item.referenceServings != null ? 'Cập nhật số phần'
                : item.isEstimate ? 'Xác nhận gram' : 'Cập nhật gram'}</button>
              <button type="button" onClick={() => editItem(item.itemId, 'DELETE')}>Bỏ món</button>
            </form>}
          {!confirmed && item.isUnidentified && <details>
            <summary>Cập nhật loại canh</summary>
            <DishForm dishes={dishes.filter((dish) => dish.dishId !== item.dishId)}
              grams={item.grams} button="Lưu món đã xác định" searchable
              onSubmit={(dish) => editItem(item.itemId, 'PATCH', dish)} />
          </details>}
        </article>)}
        {!confirmed && <details className="meal-add" open={manual || !visionAvailable}>
          <summary>Thêm món</summary>
          <h3 ref={manualHeading} tabIndex={-1}>Thêm món từ danh mục</h3>
          {dishes.length > 0
            ? <DishForm dishes={dishes} button="Thêm món" onSubmit={addDish} searchable />
            : <p>Danh mục dinh dưỡng hiện chưa có món.</p>}
        </details>}
        {selectedRegion && <RegionDishForm key={selectedRegion.imageIndex + ':' + selectedRegion.bbox.join(',')}
          mealId={meal.mealId} region={selectedRegion} file={files[selectedRegion.imageIndex]} dishes={dishes}
          onAdd={(item) => addDish(item, undefined, selectedRegion)} onCancel={() => setSelectedRegion(null)} />}
        <button className="button button--primary" type="button" onClick={calculate} disabled={!nutritionReady}>
          Tính dinh dưỡng
        </button>
        {!nutritionReady && <p className="helper">Xác nhận món và khối lượng, rồi xử lý các gợi ý hoặc vùng đã chọn trước khi tính dinh dưỡng.</p>}
      </section>
      {meal && previews.length > 0 && <PhotoPreview urls={previews} regions={regions} disabled={action.busy}
        selectedRegion={selectedRegion} onChooseRegion={confirmed ? undefined : chooseRegion} />}
      </div>}
    </fieldset>
    {assessment && !showResults && <section className="meal-panel">
      <h3>{levels[assessment.level] || assessment.level}</h3>
      {assessment.level === 'RED' && <p role="alert">Cảnh báo RED vẫn còn hiệu lực khi ghi nhận bữa ăn. Việc lưu nhật ký không có nghĩa bữa ăn an toàn hoặc đạt yêu cầu dinh dưỡng.</p>}
      <p>Ghi nhận bữa ăn là lưu bữa đã ăn vào nhật ký, không chứng nhận an toàn sức khỏe hay đạt yêu cầu dinh dưỡng.</p>
      {!confirmed && assessment.level !== 'INSUFFICIENT_DATA' && <button type="button" onClick={confirm} disabled={action.busy}>Ghi nhận bữa ăn vào nhật ký</button>}
    </section>}
    {showResults && <>
      <section className="meal-panel" aria-labelledby="meal-nutrition-title" tabIndex={-1} ref={nutritionPanel}>
        <h2 id="meal-nutrition-title">Dinh dưỡng của bữa ăn</h2>
        <NutritionValues metrics={nutrition.metrics} />
        <ResourceState loading={permissions.loading} error={permissions.error} onRetry={permissions.refresh} />
        {memberId && <ConsentField kind="llm_explanation" granted={permissions.data?.consents.llm_explanation === true}
          accepted={allowLlm} onChange={setAllowLlm} disabled={permissions.loading || Boolean(currentAdvice?.loading)} />}
        {memberId ? <button className="button button--outline" type="button" aria-expanded={Boolean(currentAdvice)}
          aria-controls={currentAdvice ? 'meal-advice' : undefined} onClick={requestAdvice} disabled={Boolean(currentAdvice?.loading) || permissions.loading || !!permissions.error || (!permissions.data?.consents.llm_explanation && !allowLlm)}>
          Nêu ý nghĩa
        </button> : <p className="helper">Bữa này chưa gắn với hồ sơ thành viên.</p>}
      </section>
      {currentAdvice && memberId && <MedicalAdvicePanel key={adviceKey} state={currentAdvice} />}
      {memberId && assessment && <div>
          <h3>{levels[assessment.level] || assessment.level}</h3>
          {assessment.level === 'RED' && <p role="alert">Cảnh báo RED vẫn còn hiệu lực khi ghi nhận bữa ăn. Việc lưu nhật ký không có nghĩa bữa ăn an toàn hoặc đạt yêu cầu dinh dưỡng.</p>}
          <ul>{assessment.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
          <ResourceState loading={explanationService.loading} error={explanationService.error} onRetry={explanationService.refresh} />
          {!explanation && <button type="button" onClick={explain}
            disabled={action.busy || explanationService.loading || !!explanationService.error}>Xem giải thích</button>}
          {explanation && <><p>{explanation.explanation}</p><p>{explanation.disclaimer}</p></>}
          {assessment.level === 'INSUFFICIENT_DATA' && <p>Bữa ăn được giữ ở bản nháp trong nhật ký.</p>}
      </div>}
      <div className="meal-save">
        <p>Ghi nhận bữa ăn là lưu bữa đã ăn vào nhật ký, không chứng nhận an toàn sức khỏe hay đạt yêu cầu dinh dưỡng.</p>
        {!confirmed && memberId && (assessment && assessment.level !== 'INSUFFICIENT_DATA'
          ? <button type="button" disabled={action.busy} onClick={confirm}>Xác nhận và lưu nhật ký</button>
          : <button type="button" onClick={evaluate} disabled={action.busy}>Kiểm tra điều kiện lưu bữa</button>)}
        <button className="button button--outline" type="button" disabled={action.busy}
          onClick={captureAnotherMeal}>Chụp bữa khác</button>
      </div>
    </>}
    {meal && <div className="meal-save">
      {confirmed && !showResults && <button type="button" disabled={action.busy}
        onClick={captureAnotherMeal}>Chụp bữa khác</button>}
      <Link className="button button--outline" to="/nhat-ky">Mở nhật ký</Link>
    </div>}
  </section>;
}
