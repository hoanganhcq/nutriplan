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
import { Notice, ResourceState } from '../../components/Feedback.jsx';
import { allergyLabels } from '../family_profiles/conditions.js';
import { NutritionFacts } from '../../components/NutritionFacts.jsx';

const severityLabels = { avoid: 'Tránh', caution: 'Cần lưu ý', info: 'Tham khảo' };

function UnifiedMealNotes({ overview, advice = [], dishNames = {} }) {
  const macro = overview?.macroDistribution;
  const backendNotes = overview?.notes ?? [];
  const allergenAlerts = overview?.allergenAlerts ?? [];
  const highlights = overview?.highlights ?? [];
  const comorbidityNote = overview?.comorbidityNote;

  const groupedAdvice = [];
  const byAdviceId = new Map();
  for (const entry of advice) {
    const existing = byAdviceId.get(entry.adviceId);
    const namesFromEntry = entry.dishNames?.length
      ? entry.dishNames
      : entry.dishId && dishNames[entry.dishId]
        ? [dishNames[entry.dishId]]
        : [];
    if (existing) {
      for (const name of namesFromEntry) {
        if (!existing.dishNames.includes(name)) existing.dishNames.push(name);
      }
    } else {
      const cloned = { ...entry, dishNames: [...namesFromEntry] };
      byAdviceId.set(entry.adviceId, cloned);
      groupedAdvice.push(cloned);
    }
  }

  const absorbedAdviceIds = new Set();
  const rows = [];

  if (backendNotes.length > 0) {
    for (const note of backendNotes) {
      if (note.kind === 'macro') continue;
      let linkedAdvice = null;
      if (note.kind === 'allergy') {
        const targetId = note.severity === 'avoid' ? 'ALLERGY_AVOID' : 'ALLERGY_POSSIBLE';
        linkedAdvice = byAdviceId.get(targetId) ?? null;
        if (linkedAdvice) absorbedAdviceIds.add(targetId);
      }
      rows.push({
        key: `${note.kind}-${note.title}-${note.basis}`,
        severity: note.severity || 'info',
        title: note.title,
        basis: note.basis,
        detail: note.detail,
        adviceId: linkedAdvice?.adviceId,
        source: linkedAdvice?.source,
      });
    }
  } else {
    const groupedAlerts = new Map();
    for (const alert of allergenAlerts) {
      const key = `${alert.status}:${alert.code}`;
      const existing = groupedAlerts.get(key) ?? {
        status: alert.status,
        label: alert.label,
        dishes: [],
        evidence: alert.evidence || '',
      };
      if (!existing.dishes.includes(alert.dishName)) existing.dishes.push(alert.dishName);
      groupedAlerts.set(key, existing);
    }
    for (const [key, item] of groupedAlerts) {
      const targetId = item.status === 'contains' ? 'ALLERGY_AVOID' : 'ALLERGY_POSSIBLE';
      const linkedAdvice = byAdviceId.get(targetId) ?? null;
      if (linkedAdvice) absorbedAdviceIds.add(targetId);
      rows.push({
        key: `alert-${key}`,
        severity: item.status === 'contains' ? 'avoid' : 'caution',
        title: item.status === 'contains'
          ? `Tránh món có ${item.label.toLowerCase()}`
          : `Có thể có ${item.label.toLowerCase()} tùy cách nấu`,
        basis: `${item.dishes.join(', ')}${item.evidence ? ` (${item.evidence})` : ''}`,
        detail: item.status === 'contains'
          ? 'Trùng dị ứng trong hồ sơ — không nên dùng món này.'
          : 'Xác nhận nguyên liệu/gia vị hoặc bỏ nước chấm trước khi ăn.',
        adviceId: linkedAdvice?.adviceId,
        source: linkedAdvice?.source,
      });
    }
    if (comorbidityNote) {
      rows.push({
        key: 'comorbidity',
        severity: 'caution',
        title: 'Đa bệnh lý',
        basis: 'Hồ sơ nhiều bệnh lý nền',
        detail: comorbidityNote,
      });
    }
    for (const line of highlights) {
      rows.push({
        key: `highlight-${line}`,
        severity: 'info',
        title: 'Chỉ số nổi bật',
        basis: '',
        detail: line,
      });
    }
  }

  const macroNote = backendNotes.find((item) => item.kind === 'macro');
  if (macro) {
    rows.push({
      key: 'macro-summary',
      severity: 'info',
      title: 'Cơ cấu bữa ăn',
      basis: macroNote?.basis || '',
      detail: `Đạm ${number.format(macro.proteinG)} g (${macro.proteinPct}% năng lượng) · Bột đường ${number.format(macro.carbG)} g (${macro.carbPct}% năng lượng) · Béo ${number.format(macro.fatG)} g (${macro.fatPct}% năng lượng)${macro.fiberG != null ? ` · Chất xơ ${number.format(macro.fiberG)} g` : ''}`,
    });
  }

  for (const entry of groupedAdvice) {
    if (absorbedAdviceIds.has(entry.adviceId)) continue;
    rows.push({
      key: `advice-${entry.adviceId}`,
      severity: entry.severity || 'info',
      title: entry.dishNames.length ? entry.dishNames.join(', ') : '',
      basis: '',
      detail: entry.text,
      adviceId: entry.adviceId,
      source: entry.source,
    });
  }

  if (!rows.length) return null;

  return <section className="meal-unified-notes" aria-label="Lưu ý cần chú ý">
    <h4 className="meal-unified-notes__title">Lưu ý cần chú ý</h4>
    <ul className="meal-unified-notes__list">
      {rows.map((row) => <li key={row.key} className={`meal-unified-notes__item meal-unified-notes__item--${row.severity}`}>
        <div className="meal-unified-notes__head">
          <span className={`nutrition-advice__tag nutrition-advice__tag--${row.severity}`}>
            {severityLabels[row.severity] || 'Tham khảo'}
          </span>
          {row.title && <strong>{row.title}</strong>}
          {row.basis && <span className="meal-unified-notes__basis">· {row.basis}</span>}
        </div>
        <p className="meal-unified-notes__detail">{row.detail}</p>
        {row.adviceId && row.source && <small className="meal-unified-notes__source">
          <code>{row.adviceId}</code> · <a href={row.source.url} target="_blank" rel="noreferrer">{row.source.title}</a>
          {row.source.locator && <> · {row.source.locator}</>}
        </small>}
      </li>)}
    </ul>
  </section>;
}

const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });

const SUPPORTED_RECOGNITION_DISHES = [
  'Bánh canh', 'Bánh chưng', 'Bánh cuốn', 'Bánh khọt', 'Bánh mì', 'Bánh tráng',
  'Bánh tráng trộn', 'Bánh xèo', 'Bò kho', 'Bò lá lốt', 'Bông cải', 'Bún',
  'Bún bò Huế', 'Bún chả', 'Bún đậu', 'Bún mắm', 'Bún riêu', 'Cá', 'Cà chua',
  'Cà pháo muối', 'Canh', 'Chả', 'Chả giò', 'Chanh', 'Cơm', 'Cơm tấm',
  'Củ kiệu', 'Dưa chua', 'Gỏi cuốn', 'Hamburger', 'Heo quay', 'Hủ tiếu',
  'Khổ qua thịt', 'Khoai tây chiên', 'Lẩu', 'Lòng heo', 'Mì', 'Nấm', 'Ốc',
  'Ớt chuông', 'Phở', 'Phô mai', 'Rau', 'Thịt gà', 'Thịt kho', 'Thịt nướng',
  'Xôi', 'Bánh bèo', 'Cao lầu', 'Mì Quảng', 'Cơm chiên Dương Châu',
  'Bún chả cá', 'Cơm chiên gà', 'Cháo lòng', 'Nộm hoa chuối', 'Nui xào bò',
  'Súp cua',
];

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

function PhotoPreview({ url, imageIndex, totalPhotos = 1, regions, disabled, onChooseRegion, selectedRegion, reviewRef, children }) {
  const [drawing, setDrawing] = useState(false);
  const [anchor, setAnchor] = useState(null);
  const [cursor, setCursor] = useState([.5, .5]);
  const drag = useRef(null);
  const imageFrame = useRef(null);
  const isDrawing = Boolean(onChooseRegion && drawing);
  const boxes = regions.filter((region) => region.imageIndex === imageIndex);
  const preview = isDrawing && anchor ? rectangle(anchor, cursor)
    : selectedRegion?.imageIndex === imageIndex ? selectedRegion?.bbox : null;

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
    onChooseRegion({ imageIndex, bbox });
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

  function drawBox(bbox, name, id, status) {
    const [x1, y1, x2, y2] = bbox;
    return <div key={id} className={'detection-box detection-box--' + status
      + (x1 > .65 ? ' detection-box--right' : '')} style={{
      left: x1 * 100 + '%', top: y1 * 100 + '%',
      width: (x2 - x1) * 100 + '%', height: (y2 - y1) * 100 + '%',
    }}>{name && <span>{name}</span>}</div>;
  }

  return <section className="preview-panel panel capture-draft-heading" aria-label={totalPhotos > 1 ? `Ảnh bữa ăn ${imageIndex + 1}` : 'Ảnh bữa ăn'} ref={reviewRef} tabIndex={reviewRef ? -1 : undefined}>
    <div className="photo-preview">
      {totalPhotos > 1 && <div className="photo-preview__header">
        <strong>Ảnh {imageIndex + 1} / {totalPhotos}</strong>
        <span>{boxes.length > 0 ? `${boxes.length} vùng nhận diện` : 'Chưa có vùng nhận diện'}</span>
      </div>}
      <div ref={imageFrame} className={'photo-preview__image' + (isDrawing ? ' photo-preview__image--drawing' : '')}
        tabIndex={onChooseRegion ? 0 : undefined} onKeyDown={keyboard} onPointerDown={pointerDown}
        onPointerMove={(event) => { if (isDrawing && !disabled && anchor && event.isPrimary) setCursor(point(event)); }}
        onPointerUp={pointerUp} onPointerCancel={resetDrawing} role={onChooseRegion ? 'group' : undefined}
        aria-label={onChooseRegion ? 'Vùng ảnh để chọn món' : undefined}>
        <img src={url} alt={'Ảnh bữa ăn ' + (imageIndex + 1)} draggable={false} />
        {boxes.map(({ id, bbox, name, status }) => drawBox(bbox, name, id, status))}
        {preview && drawBox(preview, isDrawing ? '' : 'Vùng đã chọn', 'pending', 'pending')}
        {isDrawing && <span className="region-cursor" aria-hidden="true"
          style={{ left: cursor[0] * 100 + '%', top: cursor[1] * 100 + '%' }} />}
      </div>
      {boxes.length > 0 && <p className="helper photo-preview__legend">
        {boxes.some(({ status }) => status === 'suggested') && <span className="photo-preview__legend-ai">AI gợi ý</span>}
        {boxes.some(({ status }) => status === 'saved') && <span className="photo-preview__legend-saved">Món đã xác nhận</span>}
      </p>}
      {onChooseRegion && <button className="button button--primary photo-preview__draw"
        type="button" aria-pressed={isDrawing} disabled={disabled || Boolean(selectedRegion)} onClick={() => {
        if (drawing) resetDrawing();
        else { setCursor([.5, .5]); setDrawing(true); imageFrame.current.focus(); }
      }}><span className="photo-preview__draw-icon" aria-hidden="true" />
        {isDrawing ? 'Hủy khoanh vùng' : 'Khoanh món chưa nhận diện'}</button>}
      {isDrawing && <p className="helper">Kéo hoặc chọn hai góc đối diện. Với bàn phím, dùng phím mũi tên và Enter để chọn từng góc.</p>}
      {children}
    </div>
  </section>;
}

function RegionDishForm({ mealId, region, file, onAdd, onCancel }) {
  const [estimate, setEstimate] = useState({ pending: true });
  const heading = useRef(null);
  useEffect(() => { heading.current?.focus(); }, []);

  useEffect(() => {
    const controller = new AbortController();
    const body = new FormData();
    body.set('image', file);
    body.set('bbox', JSON.stringify(region.bbox));
    body.set('imageIndex', String(region.imageIndex));
    request('/meals/' + mealId + '/portion-estimate', { method: 'POST', body, signal: controller.signal })
      .then(({ data }) => { if (!controller.signal.aborted) setEstimate({ grams: data.grams }); })
      .catch((error) => { if (!controller.signal.aborted) setEstimate({ error: error.code === 'MEAL_IMAGE_MISMATCH' ? error.message : '' }); });
    return () => controller.abort();
  }, [mealId, region, file]);

  return <article className="region-dish">
    <h3 tabIndex={-1} ref={heading}>Món trong vùng đã chọn · Ảnh {region.imageIndex + 1}</h3>
    <p className="helper" role="status">{estimate.error || (estimate.pending ? 'Đang thử ước lượng. Bạn có thể nhập gram của mình.'
      : estimate.grams == null ? 'Chưa ước lượng được khối lượng. Hãy chọn món và nhập khối lượng bạn ước lượng.'
      : 'Hệ thống gợi ý khoảng ' + number.format(estimate.grams) + ' g. Kiểm tra và chỉnh trước khi xác nhận.')}</p>
    {!estimate.error && <DishLookup label="Tìm món trong vùng" grams={estimate.grams} button="Lưu món trong vùng" onSubmit={(item) => onAdd(item, file)} />}
    <button type="button" onClick={onCancel}>Bỏ vùng đã chọn</button>
  </article>;
}

function DishForm({ dishes, grams, button, onSubmit }) {
  const [selected, setSelected] = useState(() => dishes.length === 1 ? String(dishes[0].dishId) : '');
  const [details, setDetails] = useState(null);
  const [weight, setWeight] = useState(null);
  const dish = dishes.find((item) => String(item.dishId) === selected);
  const info = details?.dishId === dish?.dishId ? details : dish;
  const referencePortion = Boolean(info?.referencePortion);
  const rawGrams = grams != null && grams !== '' ? Number(grams) : null;
  const refGrams = info?.defaultPortionG;
  const outlierEstimate = !referencePortion && rawGrams != null && refGrams != null
    && rawGrams > Math.max(refGrams * 2.5, refGrams + 150);
  const defaultAmount = referencePortion
    ? 1
    : outlierEstimate
      ? refGrams
      : grams ?? refGrams ?? '';

  useEffect(() => {
    if (!selected || !dish) return;
    const controller = new AbortController();
    request(`/dishes/${selected}`, { signal: controller.signal })
      .then(({ data }) => {
        if (controller.signal.aborted) return;
        setDetails(data);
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
        setWeight(null);
      }}>
        <option value="">Chọn món</option>
        {dishes.map((dish) => <option key={dish.dishId} value={dish.dishId}>{dish.name}</option>)}
      </select>
    </label>
    <label>{referencePortion ? 'Số phần theo công thức' : 'Khối lượng (g)'}
      <input name="amount" type="number" required min="0.01" max={referencePortion ? 20 : 10000} step="0.01"
      value={weight ?? defaultAmount} onChange={(event) => setWeight(event.target.value)} /></label>
    <button type="submit">{button}</button>
    {outlierEstimate && weight == null && <p className="helper" role="status">
      Ước lượng từ ảnh ({Math.round(rawGrams)} g) cao bất thường so với khẩu phần thường gặp ({number.format(refGrams)} g) — đã đặt về mức tham chiếu để bạn kiểm tra.
    </p>}
    {(referencePortion ? info?.perServing : info?.per100g) && <details className="dish-nutrition">
      <summary>{referencePortion
        ? `Thành phần dinh dưỡng cho ${info.servingLabel || '1 phần tham chiếu'}`
        : 'Thành phần dinh dưỡng trong 100 g'}</summary>
      <NutritionFacts nutrition={referencePortion ? info.perServing : info.per100g} />
      {info.source?.url && <a href={info.source.url} target="_blank" rel="noreferrer">
        {info.source.name || 'Nguồn dinh dưỡng'}{info.source.recordId && ` · ${info.source.recordId}`}
      </a>}
      {info.allergens?.length > 0 && <p>{info.allergens.map(({ code, status }) =>
        `${status === 'contains' ? 'Có' : 'Có thể có'} ${allergyLabels[code] ?? code}`,
      ).join(' · ')}</p>}
    </details>}
  </form>;
}

let baseDishesCache = null;
let baseDishesCachedAt = 0;
let baseDishesPending = null;
const DISH_CACHE_TTL_MS = 30000;

async function fetchDishes(query, signal) {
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

async function loadDishes(query, signal) {
  if (query) return fetchDishes(query, signal);
  if (baseDishesCache && Date.now() - baseDishesCachedAt < DISH_CACHE_TTL_MS) return baseDishesCache;
  if (!baseDishesPending) {
    baseDishesPending = fetchDishes('', undefined)
      .then((dishes) => {
        if (dishes.length > 0) {
          baseDishesCache = dishes;
          baseDishesCachedAt = Date.now();
        }
        return dishes;
      })
      .finally(() => { baseDishesPending = null; });
  }
  return baseDishesPending;
}

function DishLookup({ label, grams, button, onSubmit }) {
  const [query, setQuery] = useState('');
  const [state, setState] = useState({ status: 'loading', dishes: [] });

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      loadDishes(query.trim(), controller.signal).then((dishes) => {
        if (!controller.signal.aborted) setState({ status: 'ready', dishes });
      }).catch(() => { if (!controller.signal.aborted) setState({ status: 'error', dishes: [] }); });
    }, query ? 200 : 0);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query]);

  return <>
    <label>{label}<input type="search" value={query} onChange={(event) => {
      setQuery(event.target.value);
      setState({ status: 'loading', dishes: [] });
    }} /></label>
    {state.status === 'loading' ? <p role="status">Đang tải món…</p>
      : state.status === 'error' ? <p role="alert">Không tải được danh mục. Hãy thử tìm lại.</p>
        : state.dishes.length > 0 ? <DishForm dishes={state.dishes} grams={grams} button={button} onSubmit={onSubmit} />
          : <p>Không có món khớp với từ khóa.</p>}
  </>;
}

export default function CapturePage() {
  const [params, setParams] = useSearchParams();
  const draftId = params.get('draft');
  const [session] = useState(currentSession);
  const [members, setMembers] = useState([]);
  const [memberId, setMemberId] = useState('');
  const [mealType, setMealType] = useState('lunch');
  const [meal, setMeal] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [files, setFiles] = useState([]);
  const [fileError, setFileError] = useState('');
  const [attachedPhotos, setAttachedPhotos] = useState([]);
  const [selectedRegion, setSelectedRegion] = useState(null);
  const [captureRun, setCaptureRun] = useState(0);
  const uploadHeading = useRef(null);
  const focusUpload = useRef(false);
  const manualHeading = useRef(null);
  const reviewHeading = useRef(null);
  const focusReview = useRef(false);
  const [previews, setPreviews] = useState([]);
  const [vision, setVision] = useState(null);
  const [allowExternal, setAllowExternal] = useState(false);
  const permissions = useResource(service.getSettings);
  const action = useRequest();
  const suggestions = meal?.status === 'draft' ? meal.recognition ?? [] : [];
  const mealPhotos = attachedPhotos.filter(
    (item) => item.mealId === meal?.mealId && (!draftId || draftId === String(meal.mealId)),
  );
  const displayedEntries = mealPhotos.length > 0
    ? mealPhotos
    : (!meal && !draftId ? files.map((file, imageIndex) => ({ file, imageIndex })) : []);
  const canRestorePhoto = Boolean(meal?.imageDigests?.length);
  const reviewPhoto = canRestorePhoto && mealPhotos.length > 0;
  const regions = [
    ...suggestions.flatMap((suggestion) => (suggestion.regions ?? []).map((region, index) => ({
      ...region, id: `suggestion-${suggestion.suggestionId}-${index}`, name: suggestion.name, status: 'suggested',
    }))),
    ...(meal?.items ?? []).flatMap((item) => (item.regions ?? []).map((region, index) => ({
      ...region, id: `item-${item.itemId}-${index}`, name: item.name, status: item.isEstimate ? 'suggested' : 'saved',
    }))),
  ];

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
    if (!displayedEntries.length) {
      setPreviews([]);
      return;
    }
    const created = displayedEntries.map((entry) => ({
      ...entry,
      url: URL.createObjectURL(entry.file),
    }));
    setPreviews(created);
    return () => {
      created.forEach((entry) => URL.revokeObjectURL(entry.url));
    };
  }, [attachedPhotos, files, meal?.mealId, draftId]);

  useEffect(() => {
    if (!session) return;
    if (draftId && String(meal?.mealId) === draftId) return;
    setAttachedPhotos([]);
    setSelectedRegion(null);
    setFileError('');
    action.run(async () => {
      const [profiles, draft] = await Promise.all([
        request(`/members?householdId=${session.householdId}`),
        draftId ? request(`/meals/${draftId}`) : null,
      ]);
      setMembers(profiles.data);
      const selectedMember = draft?.data.memberIds[0] || profiles.data[0]?.memberId || '';
      setMemberId((previous) => draft ? selectedMember
        : profiles.data.some((person) => person.memberId === Number(previous)) ? previous : selectedMember);
      if (draft) setMealType(draft.data.mealType);
      setMeal(draft?.data ?? null);
      setExplanation(null);
    });
  }, [session, draftId]);

  useEffect(() => {
    if (meal && focusReview.current && reviewHeading.current) {
      focusReview.current = false;
      reviewHeading.current.focus();
    }
  }, [meal?.mealId, previews.length]);

  useEffect(() => {
    if (focusUpload.current && !meal && !draftId && !action.busy) {
      focusUpload.current = false;
      uploadHeading.current?.focus();
    }
  }, [meal, draftId, action.busy]);

  function continueRecognition() {
    if (action.busy) return;
    focusReview.current = false;
    focusUpload.current = true;
    setMeal(null);
    setExplanation(null);
    setFiles([]);
    setFileError('');
    setAttachedPhotos([]);
    setSelectedRegion(null);
    setPreviews([]);
    setAllowExternal(false);
    action.setError('');
    action.setNotice('');
    setCaptureRun((current) => current + 1);
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.delete('draft');
      return next;
    }, { replace: true });
  }

  function updateMeal(next) {
    setMeal(next);
    setExplanation(null);
    setSelectedRegion(null);
    if (!draftId) setParams({ draft: next.mealId }, { replace: true });
  }

  function addSelectedFiles(selected) {
    if (!selected.length) return;
    if (selected.some((item) => item.size > 3 * 1024 * 1024)) {
      setFileError('Ảnh tối đa 3 MiB. Chọn JPEG, PNG hoặc WebP.');
      return;
    }
    const merged = [...files, ...selected];
    if (merged.length > 5) {
      setFiles(merged.slice(0, 5));
      setFileError('Chỉ gửi tối đa 5 ảnh cho mỗi bữa ăn (đã giữ 5 ảnh đầu tiên).');
      return;
    }
    setFiles(merged);
    setFileError('');
  }

  function removeSelectedFile(removeIndex) {
    setFiles((previous) => previous.filter((_, index) => index !== removeIndex));
    setFileError('');
  }

  function upload(event) {
    event.preventDefault();
    if (action.busy || !memberId || !files.length || vision?.status !== 'available') return;
    const body = new FormData();
    files.forEach((selected) => body.append('images', selected));
    body.set('householdId', session.householdId);
    body.set('memberIds', JSON.stringify([Number(memberId)]));
    body.set('mealType', mealType);
    if (vision?.provider === 'http') {
      body.set('useExternalVision', 'true');
    }
    const analyze = async () => {
      const result = await request('/meals/analyze', { method: 'POST', body });
      setAttachedPhotos(
        files.map((selected, imageIndex) => ({
          file: selected,
          mealId: result.data.mealId,
          imageIndex,
        })),
      );
      setFiles([]);
      focusReview.current = true;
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
    }, 'Đã xử lý ảnh bữa ăn.');
  }

  async function restorePhoto(event) {
    const selectedList = Array.from(event.target.files || []);
    event.target.value = '';
    setFileError('');
    if (!selectedList.length) return;
    if (selectedList.some((item) => item.size > 3 * 1024 * 1024)) {
      setFileError('Ảnh tối đa 3 MiB. Chọn đúng tệp ảnh đã dùng để nhận diện.');
      return;
    }
    try {
      const restored = [];
      for (const selected of selectedList) {
        const digest = await globalThis.crypto.subtle.digest('SHA-256', await selected.arrayBuffer());
        const hex = Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('');
        const imageIndex = meal.imageDigests.indexOf(hex);
        if (imageIndex < 0) {
          setFileError('Ảnh này khác ảnh đã dùng để nhận diện. Hãy chọn lại đúng tệp gốc.');
          return;
        }
        restored.push({ file: selected, mealId: meal.mealId, imageIndex });
      }
      setAttachedPhotos((prev) => {
        const remaining = prev.filter(
          (entry) =>
            entry.mealId !== meal.mealId ||
            !restored.some((next) => next.imageIndex === entry.imageIndex),
        );
        return [...remaining, ...restored].sort((a, b) => a.imageIndex - b.imageIndex);
      });
    } catch {
      setFileError('Không thể đối chiếu ảnh gốc trên trình duyệt này.');
    }
  }

  function addDish(item, suggestionId, photo) {
    action.run(async () => {
      let result;
      if (photo) {
        const body = new FormData();
        body.set('image', photo);
        body.set('item', JSON.stringify({
          ...item, confirmWeight: true, region: selectedRegion, expectedRevision: meal.revision,
        }));
        result = await request(`/meals/${meal.mealId}/items/region`, { method: 'POST', body });
      } else if (meal) {
        result = await request(`/meals/${meal.mealId}/items`, { method: 'POST', body: {
          ...item, confirmWeight: true, suggestionId,
        } });
      } else {
        result = await request('/meals', { method: 'POST', body: {
          householdId: session.householdId, mealType, memberIds: [Number(memberId)], items: [item],
        } });
      }
      updateMeal(result.data);
    }, 'Đã thêm món vào bữa ăn.');
  }

  function editItem(itemId, method, body) {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/items/${itemId}`, { method, body });
      updateMeal(result.data);
    }, method === 'DELETE' ? 'Đã bỏ món.' : 'Đã cập nhật khẩu phần.');
  }

  function dismiss(suggestionIds) {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/recognition/dismiss`, {
        method: 'POST', body: { suggestionIds },
      });
      updateMeal(result.data);
    }, 'Đã bỏ gợi ý.');
  }

  function explain() {
    action.run(async () => {
      setExplanation(null);
      const result = await request(`/meals/${meal.mealId}/explain`, {
        method: 'POST', body: { memberId: Number(memberId), mealRevision: meal.revision, maxWords: 160 },
      });
      setExplanation(result.data);
    });
  }

  function confirm() {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/confirm`, {
        method: 'POST', body: { eatenBy: [Number(memberId)] },
      });
      setMeal({ ...meal, status: result.data.status });
    }, 'Đã ghi nhận bữa ăn vào nhật ký.');
  }

  if (!session) return <><h1>Chụp bữa ăn</h1><p>Tạo phiên tại <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p></>;
  const confirmed = meal?.status === 'confirmed';
  const hasEstimates = meal?.items.some((item) => item.isEstimate);
  const canRecord = Boolean(meal?.items.length) && !hasEstimates && !selectedRegion;
  const profileAllergies = members.find((person) => person.memberId === Number(memberId))?.allergies ?? [];
  const missingNutrients = meal?.missingNutrients ?? [];
  const confirmedTotals = meal && { ...meal.totals, ...Object.fromEntries(missingNutrients.map((key) => [key, null])) };
  const step = explanation ? 3 : canRecord ? 2 : meal ? 1 : 0;

  const supportedDishes = vision?.supportedDishes?.length
    ? vision.supportedDishes
    : SUPPORTED_RECOGNITION_DISHES;

  return <section className="page capture-page meal-flow">
    <Notice message={action.notice} onClose={() => action.setNotice('')} />
    <div className="page-top">
      <div><span className="eyebrow">LƯU MỘT BỮA ĂN, GIỮ MỘT THÓI QUEN</span><h1>Chụp bữa ăn</h1><p>Tải ảnh, chọn món và xem tổng dinh dưỡng theo khẩu phần.</p></div>
    </div>
    <aside className="capture-supported-notice" aria-label="Danh sách món hệ thống hỗ trợ nhận diện">
      <Icon name="info" size={18} />
      <p>
        Hệ thống hiện chỉ nhận diện được các món sau đây:{' '}
        <span>{supportedDishes.join(', ')}</span>, các món khác vui lòng thêm ở dưới để đánh giá dinh dưỡng.
      </p>
    </aside>
    <ol className="stepper">{['Chụp ảnh', 'Xác nhận món', 'Dinh dưỡng', 'Phân tích & lời khuyên'].map((label, index) =>
      <li key={label} className={index <= step ? 'active' : ''} aria-current={index === step ? 'step' : undefined}>
        <span>{index + 1}</span>{label}
      </li>)}
    </ol>
    {action.error && <p className="meal-error" role="alert">{action.error}</p>}
    <ResourceState loading={false} error={permissions.error} onRetry={permissions.refresh} />
    {action.busy && <p role="status">Đang xử lý…</p>}
    {!action.busy && !members.length && <p>Hãy thêm thành viên ở <Link to="/gia-dinh">Gia đình</Link>.</p>}
    <fieldset key={captureRun} className="meal-flow__controls" disabled={action.busy || (!members.length && !confirmed)}>
      <div className={`capture-grid${meal ? ' capture-grid--review' : ''}`}>
      <section className="panel meal-panel">
        <h2 ref={uploadHeading} tabIndex={-1}>{meal ? 'Thông tin bữa ăn' : 'Tải ảnh bữa ăn'}</h2>
        <label>Thành viên
          <select value={memberId} disabled={Boolean(meal)} onChange={(event) => {
            setMemberId(event.target.value);
            setExplanation(null);
          }}>
            {members.map((person) => <option key={person.memberId} value={person.memberId}>{person.name}</option>)}
          </select>
        </label>
        {!meal && <label>Loại bữa
          <select value={mealType} onChange={(event) => setMealType(event.target.value)}>
            <option value="breakfast">Bữa sáng</option><option value="lunch">Bữa trưa</option>
            <option value="dinner">Bữa tối</option><option value="snack">Bữa phụ</option>
          </select>
        </label>}
        {!meal && !draftId && <form onSubmit={upload} className="stack-form capture-form">
          <VisionStatus vision={vision} onManualEntry={() => manualHeading.current?.focus()} />
          <p className="capture-quality-notice">
            Hãy kiểm tra chất lượng ảnh trước khi gửi. Vì hạn chế của Hệ thống, vui lòng chỉ gửi tối đa 5 ảnh, mỗi ảnh nhiều nhất 2 món ăn. Hệ thống có thể bỏ sót nếu ảnh có 3 món trở lên
          </p>
          {!files.length && vision?.status === 'available' && <p className="helper">Chọn một ảnh để bật nút nhận diện.</p>}
          {vision?.provider === 'http' && <ConsentField kind="send_image_to_ai_provider"
            granted={permissions.data?.consents.send_image_to_ai_provider === true}
            accepted={allowExternal} onChange={setAllowExternal} disabled={permissions.loading || action.busy}
            required />}
          <label className={`upload-zone${vision?.status !== 'available' || files.length >= 5 ? ' upload-zone--unavailable' : ''}`}>
            <input name="images" type="file" multiple accept="image/jpeg,image/png,image/webp"
              aria-label="Chọn ảnh bữa ăn" disabled={vision?.status !== 'available' || files.length >= 5}
              onChange={(event) => {
                const selected = Array.from(event.target.files || []);
                event.target.value = '';
                addSelectedFiles(selected);
              }} />
            <span className="upload-icon"><Icon name="camera" size={32} /></span>
            <b>{files.length === 0 ? 'Chọn ảnh bữa ăn (tối đa 5 ảnh)'
              : files.length < 5 ? `Thêm ảnh bữa ăn (${files.length}/5 ảnh đã chọn)`
                : 'Đã chọn đủ 5/5 ảnh bữa ăn'}</b>
            <small>{files.length >= 5
              ? 'Bỏ bớt ảnh nếu muốn đổi ảnh khác · Tối đa 3 MiB/ảnh'
              : 'JPEG, PNG hoặc WebP · Tối đa 3 MiB/ảnh · Có thể chọn thêm từng ảnh (tối đa 5 ảnh)'}</small>
          </label>
          {files.length > 0 && <ul className="capture-selected-list" aria-label="Danh sách ảnh đã chọn">
            {files.map((item, index) => <li key={`${item.name}-${item.size}-${item.lastModified}-${index}`}>
              <span><b>Ảnh {index + 1}:</b> {item.name}</span>
              <button type="button" onClick={() => removeSelectedFile(index)} aria-label={`Bỏ ảnh ${index + 1}`}>Bỏ ảnh</button>
            </li>)}
          </ul>}
          {fileError && <p role="alert">{fileError}</p>}
          <button className="button button--primary capture-submit" type="submit" disabled={action.busy || !memberId || !files.length || vision?.status !== 'available' || (vision?.provider === 'http' && (permissions.loading || !!permissions.error))}>
            {action.busy ? 'Đang nhận diện…' : 'Nhận diện món ăn'}
          </button>
        </form>}
      </section>
      {mealPhotos.length > 0 && previews.length > 0 ? <div className="capture-preview-stack">
        {previews.map((item, idx) => (
          <PhotoPreview key={`${meal.mealId}-${item.imageIndex}`} url={item.url}
            imageIndex={item.imageIndex} totalPhotos={previews.length} regions={regions} selectedRegion={selectedRegion} disabled={action.busy}
            reviewRef={reviewPhoto && idx === 0 ? reviewHeading : undefined}
            onChooseRegion={!confirmed && canRestorePhoto ? setSelectedRegion : undefined}>
            {selectedRegion?.imageIndex === item.imageIndex && <RegionDishForm key={selectedRegion.bbox.join(',')} mealId={meal.mealId}
              region={selectedRegion} file={item.file} onAdd={(item, photo) => addDish(item, undefined, photo)}
              onCancel={() => setSelectedRegion(null)} />}
          </PhotoPreview>
        ))}
        {canRestorePhoto && mealPhotos.length < meal.imageDigests.length && (
          <section className="panel meal-panel photo-restore" aria-label="Mở lại ảnh còn lại">
            <label>Chọn thêm ảnh gốc còn lại ({mealPhotos.length}/{meal.imageDigests.length})
              <input type="file" multiple accept="image/jpeg,image/png,image/webp" onChange={restorePhoto} />
            </label>
          </section>
        )}
      </div> : canRestorePhoto && !mealPhotos.length ? <section className="panel meal-panel photo-restore" aria-label="Mở lại ảnh bữa ăn">
        <label>Chọn lại ảnh gốc<input type="file" multiple accept="image/jpeg,image/png,image/webp" onChange={restorePhoto} /></label>
        <p className="helper">Chọn đúng các tệp đã dùng để xem lại các vùng đã nhận diện và gán nhãn.</p>
        {fileError && <p role="alert">{fileError}</p>}
      </section> : !meal && !draftId && <div className={`preview-panel panel${previews.length ? ' preview-panel--grid' : ' preview-panel--inspiration'}`}>
        {previews.length > 0 ? <div className="capture-preview-grid">
          {previews.map((item) => <figure className="capture-preview-card" key={`${item.imageIndex}-${item.file.name}`}>
            <img src={item.url} alt={`Ảnh bữa ăn đã chọn ${item.imageIndex + 1}`} />
            <figcaption>
              <span>Ảnh {item.imageIndex + 1}</span>
              <button type="button" onClick={() => removeSelectedFile(item.imageIndex)}>Bỏ</button>
            </figcaption>
          </figure>)}
        </div>
          : <div className="capture-inspiration"><FoodPhoto variant="colorful" /><span className="capture-inspiration__label">Ảnh minh họa</span><div><Icon name="camera" size={25} /><h2>Mỗi bữa ăn có một câu chuyện.</h2><p>Chọn ảnh của bạn để bắt đầu ghi lại. Ảnh đã chọn sẽ hiển thị ở đây.</p></div></div>}
      </div>}
      </div>
      {meal?.warnings?.includes('No dishes recognized; add items manually') && !meal.items.length &&
        <p>Ảnh chưa có món nhận diện được. Bạn có thể thêm từ danh mục.</p>}
      {!confirmed && suggestions.length > 0 && <section className="meal-panel">
        <h2 className="capture-draft-heading" ref={!reviewPhoto ? reviewHeading : undefined} tabIndex={-1}>Gợi ý từ ảnh</h2>
        <p>Kiểm tra các vùng trùng nhau, chọn đúng món và xác nhận gram trước khi thêm.</p>
        {suggestions.length > 1 && <button type="button" onClick={() => dismiss(suggestions.map((item) => item.suggestionId))}>Bỏ các gợi ý còn lại</button>}
        {suggestions.map((item, idx) => {
          const sameCount = suggestions.filter((s) => s.name === item.name).length;
          const dupIndex = sameCount > 1
            ? suggestions.slice(0, idx + 1).filter((s) => s.name === item.name).length
            : 0;
          return <article key={item.suggestionId}>
          <h3>{item.name}{dupIndex > 0 ? ` (vùng ${dupIndex})` : ''}</h3>
          {(meal?.imageDigests?.length ?? 0) > 1 && item.regions?.[0]?.imageIndex != null && (
            <p className="helper">Nhận diện từ Ảnh {item.regions[0].imageIndex + 1}</p>
          )}
          {item.grams != null && <p>Ước lượng từ ảnh {Math.round(item.grams)} g — cần kiểm tra và chỉnh lại theo khẩu phần thực tế.</p>}
          {item.dishes.length > 0
            ? <DishForm dishes={item.dishes} grams={item.grams?.toFixed(2)} button="Xác nhận món và gram"
                onSubmit={(dish) => addDish(dish, item.suggestionId)} />
            : <p>Chưa có món phù hợp. Bạn có thể tìm và thêm ở danh mục bên dưới.</p>}
          <button type="button" onClick={() => dismiss([item.suggestionId])}>
            Bỏ gợi ý
          </button>
        </article>; })}
      </section>}
      {!confirmed && (!draftId || meal) && <section className="meal-panel">
        <h2 tabIndex={-1} ref={manualHeading}>Thêm món từ danh mục</h2>
        <DishLookup label="Tìm theo tên món" button="Thêm món" onSubmit={addDish} />
      </section>}
      {meal && <section className="meal-panel">
        <h2 className="capture-draft-heading" ref={suggestions.length || reviewPhoto ? undefined : reviewHeading} tabIndex={-1}>{confirmed ? 'Bữa ăn đã ghi nhận' : 'Bữa ăn nháp'}</h2>
        {meal.items.map((item) => <article key={item.itemId}>
          <h3>{item.name}</h3>
          {item.allergens?.length > 0 && <ul aria-label={`Dị nguyên tham chiếu của ${item.name}`}>
            {item.allergens.map(({ code, status }) => <li key={code}>
              {status === 'contains' ? 'Danh mục ghi nhận có' : 'Danh mục ghi nhận có thể có'} {allergyLabels[code] ?? code}
              {item.allergenEvidence?.[code] && ` (${item.allergenEvidence[code]})`}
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
        <NutritionFacts nutrition={confirmedTotals} />
        {missingNutrients.length > 0 && <p className="helper">Dấu — cho biết ít nhất một món đã xác nhận còn thiếu dữ liệu cho chỉ số đó.</p>}
        {!confirmed && <>
          {hasEstimates && <p className="helper">Tổng dinh dưỡng tính từ những món đã xác nhận gram.</p>}
          {suggestions.length > 0 && <p className="helper">Còn {suggestions.length} gợi ý từ ảnh để chọn hoặc bỏ qua.</p>}
        </>}
        {canRecord && memberId && <section className="meal-guidance-unified" aria-label="Phân tích bữa ăn và lời khuyên">
          <button type="button" className="button button--primary" onClick={explain}>
            Phân tích bữa ăn và lời khuyên
          </button>
          {explanation && <div className="meal-guidance-unified__body">
            {explanation.explanation && <p className="meal-explanation-summary">{explanation.explanation}</p>}
            <UnifiedMealNotes
              overview={explanation.clinicalOverview}
              advice={explanation.advice}
              dishNames={Object.fromEntries(meal.items.map((item) => [item.dishId, item.name]))}
            />
            {explanation.disclaimer && <p className="helper">{explanation.disclaimer}</p>}
          </div>}
        </section>}
        {!confirmed && <>
          <button type="button" onClick={confirm} disabled={!canRecord}>Ghi nhận bữa ăn vào nhật ký</button>
          {!canRecord && <p className="helper">Để lưu bữa đã ăn, hãy thêm món và xác nhận gram.</p>}
        </>}
      </section>}
    </fieldset>
    {meal && <div className="form-actions">
      <button type="button" className="button button--primary" disabled={action.busy} onClick={continueRecognition}>
        <Icon name="camera" size={18} /> Tiếp tục nhận diện
      </button>
      <Link className="button button--outline" to="/nhat-ky">Mở nhật ký</Link>
    </div>}
  </section>;
}
