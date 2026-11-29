import { useEffect, useId, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { currentSession, levels, request } from '../../services/api.js';
import useRequest from '../../services/useRequest.js';
import Icon from '../../components/Icon.jsx';
import MedicalAdvicePanel from './MedicalAdvicePanel.jsx';

const alphabet = new Intl.Collator('vi');
const number = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });
const imageTypes = ['image/jpeg', 'image/png', 'image/webp'];
const maxImages = 3;
const estimateMethods = {
  similar_food_mean: 'Trung bình thực phẩm tương tự',
  dish_energy_ratio_mean: 'Trung bình tỉ lệ chất dinh dưỡng trên năng lượng của món tương ứng',
  plain_food_assumption: 'Giả định nguyên liệu nguyên chất, không thêm thành phần khác',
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
  const selected = dishes.find((dish) => dish.dishId === selectedId)
    ?? (!searchable && dishes.length === 1 ? dishes[0] : null);

  async function submit(event) {
    event.preventDefault();
    if (!selected) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const success = await onSubmit({ dishId: selected.dishId, grams: Number(data.get('grams')) });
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
    <label>Khối lượng (g)<input name="grams" type="number" required min="0.01" max="10000" step="0.01" defaultValue={grams} /></label>
    <button type="submit" disabled={!selected}>{button}</button>
  </form>;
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
        <dd>{metric.value == null ? 'Thiếu dữ liệu' : format(metric.value)}</dd>
        {metric.value == null && <dd className="helper">
          {metric.knownItems + estimated}/{metric.totalItems} món có số liệu
          {metric.availableSubtotal != null && <span className="nutrition-subtotal">
            Tạm tính {format(metric.availableSubtotal)}
          </span>}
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

function PhotoPreview({ urls, regions }) {
  const [selected, setSelected] = useState(0);
  const index = Math.min(selected, urls.length - 1);
  const boxes = regions.filter((region) => region.imageIndex === index);
  return <section className="preview-panel panel" aria-label="Ảnh bữa ăn">
    {index >= 0 ? <div className="photo-preview">
      {urls.length > 1 && <div className="photo-preview__tabs" aria-label="Chọn ảnh để xem">
        {urls.map((url, position) => <button key={url} type="button" aria-pressed={index === position}
          onClick={() => setSelected(position)}>Ảnh {position + 1}</button>)}
      </div>}
      <div className="photo-preview__image">
        <img src={urls[index]} alt={'Ảnh bữa ăn ' + (index + 1)} />
        {boxes.map(({ id, bbox: [x1, y1, x2, y2], name }) => (
          <div key={id} className={'detection-box' + (x1 > .65 ? ' detection-box--right' : '')} style={{
            left: x1 * 100 + '%', top: y1 * 100 + '%',
            width: (x2 - x1) * 100 + '%', height: (y2 - y1) * 100 + '%',
          }}><span>{name}</span></div>
        ))}
      </div>
      {regions.length > 0 && <p className="helper">{boxes.length ? boxes.length + ' vùng nhận diện trong ảnh này' : 'Ảnh này chưa có vùng nhận diện'}</p>}
    </div> : <div className="preview-empty"><Icon name="plate" size={68} /><p>Ảnh của bạn sẽ hiển thị ở đây</p></div>}
  </section>;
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
  const [nutrition, setNutrition] = useState(null);
  const [files, setFiles] = useState([]);
  const [previews, setPreviews] = useState([]);
  const [fileError, setFileError] = useState('');
  const nutritionPanel = useRef(null);
  const action = useRequest();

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
      const [profiles, catalog, draft] = await Promise.all([
        request('/members?householdId=' + session.householdId),
        loadDishes(),
        draftId ? request('/meals/' + draftId) : null,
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
      setAssessment(null);
      setNutrition(null);
    });
    return () => { cancelled = true; };
  }, [session, draftId]);

  function updateMeal(next) {
    setMeal(next);
    setNutrition(null);
    setAssessment(null);
    if (!draftId) setParams({ draft: next.mealId }, { replace: true });
  }

  function selectFiles(event) {
    const selected = Array.from(event.target.files);
    event.target.value = '';
    if (!selected.length) return;
    if (files.length + selected.length > maxImages) return setFileError('Chỉ chọn tối đa 3 ảnh cho mỗi bữa.');
    if (selected.some((file) => !imageTypes.includes(file.type) || file.size > 8 * 1024 * 1024)) {
      return setFileError('Chọn ảnh JPEG, PNG hoặc WebP, tối đa 8 MB mỗi ảnh.');
    }
    const names = [...files, ...selected].map((file) => [file.name, file.size, file.lastModified].join('|'));
    if (new Set(names).size !== names.length) return setFileError('Ảnh này đã được chọn.');
    setFileError('');
    setFiles([...files, ...selected]);
  }

  function upload(event) {
    event.preventDefault();
    const body = new FormData();
    files.forEach((file) => body.append('images', file));
    body.set('householdId', session.householdId);
    body.set('memberIds', JSON.stringify([Number(memberId)]));
    body.set('mealType', mealType);
    action.run(async () => {
      const result = await request('/meals/analyze', { method: 'POST', body });
      const found = (result.data.recognition ?? []).map((item, index) => ({ ...item, index }));
      updateMeal(result.data);
      setSuggestions(found);
      setRegions(found.flatMap((item) => (item.regions ?? []).map((region, index) => ({
        ...region, id: item.index + '-' + index, name: item.name,
      }))));
      setDishes(await loadDishes());
    });
  }

  function addDish(item, suggestionIndex) {
    return action.run(async () => {
      const result = meal
        ? await request('/meals/' + meal.mealId + '/items', { method: 'POST', body: { ...item, confirmWeight: true } })
        : await request('/meals', { method: 'POST', body: {
          householdId: session.householdId, mealType, memberIds: [Number(memberId)], items: [item],
        } });
      updateMeal(result.data);
      if (suggestionIndex !== undefined) dismiss(suggestionIndex);
      return true;
    });
  }

  function dismiss(index) {
    setSuggestions((previous) => previous.filter((suggestion) => suggestion.index !== index));
  }

  function editItem(itemId, method, body) {
    action.run(async () => {
      const result = await request('/meals/' + meal.mealId + '/items/' + itemId, { method, body });
      updateMeal(result.data);
    });
  }

  function calculate() {
    setNutrition(null);
    setAssessment(null);
    action.run(async () => {
      try {
        const result = await request('/meals/' + meal.mealId + '/nutrition?revision=' + meal.revision);
        setNutrition(result.data);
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

  function evaluate() {
    action.run(async () => {
      const result = await request('/meals/' + meal.mealId + '/assessments', {
        method: 'POST', body: { memberIds: [Number(memberId)] },
      });
      setAssessment(result.data.assessments[0]);
    });
  }

  function confirm() {
    action.run(async () => {
      await request('/meals/' + meal.mealId + '/confirm', {
        method: 'POST', body: { eatenBy: [Number(memberId)] },
      });
      setMeal({ ...meal, status: 'confirmed' });
    });
  }

  if (!session) return <><h1>Chụp bữa ăn</h1><p>Tạo phiên tại <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p></>;
  const confirmed = meal?.status === 'confirmed';
  const memberName = members.find((person) => person.memberId === Number(memberId))?.name;
  const hasEstimates = meal?.items.some((item) => item.isEstimate);
  const nutritionReady = Boolean(meal?.items.length && !hasEstimates && !suggestions.length);
  const showResults = nutrition && nutrition.revision === meal?.revision;
  const step = showResults || confirmed ? 2 : meal || manual ? 1 : 0;

  return <section className="page capture-page meal-flow">
    <div className="page-top">
      <div><h1>Chụp bữa ăn</h1><p>Tải ảnh, kiểm tra các món và tính dinh dưỡng cho bữa ăn.</p></div>
    </div>
    <ol className="stepper">{['Chọn ảnh', 'Kiểm tra món', 'Dinh dưỡng'].map((label, index) =>
      <li key={label} className={index <= step ? 'active' : ''} aria-current={index === step ? 'step' : undefined}>
        <span>{index + 1}</span>{label}
      </li>)}
    </ol>
    {action.error && <p className="meal-error" role="alert">{action.error}</p>}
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
            {files.length < maxImages && <label className="upload-zone">
              <input name="images" type="file" accept={imageTypes.join(',')} multiple onChange={selectFiles} />
              <span className="upload-icon"><Icon name="camera" size={32} /></span>
              <b>{files.length ? 'Thêm ảnh bữa ăn' : 'Chọn ảnh bữa ăn'}</b>
              <small>JPEG, PNG hoặc WebP · Tối đa 8 MB mỗi ảnh</small>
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
            <button className="button button--primary" type="submit" disabled={!files.length || !memberId}>Nhận diện món ăn</button>
            {!manual && <button type="button" onClick={() => setManual(true)} disabled={!memberId}>Nhập món không dùng ảnh</button>}
          </form>}
        </section>
        <PhotoPreview urls={previews} regions={regions} />
      </div>}
      {(meal || manual) && <div className={meal && previews.length ? 'capture-grid capture-grid--review' : undefined}>
      <section className="meal-panel" aria-labelledby="meal-review-title">
        <h2 id="meal-review-title">{confirmed ? 'Bữa ăn đã lưu' : 'Các món trong bữa ăn'}</h2>
        {meal && memberName && <p className="helper">Thành viên · {memberName}</p>}
        {meal && !meal.items.length && !suggestions.length && <p>Chưa có món trong bữa. Bạn có thể thêm từ danh mục bên dưới.</p>}
        {suggestions.length > 0 && <p>Kiểm tra tên món và tổng khối lượng ước lượng trước khi xác nhận.</p>}
        {suggestions.map((item) => <article key={item.index}>
          <h3>{item.name}</h3>
          <p>{item.grams == null ? 'Chưa có khối lượng ước lượng' : 'Tổng ước lượng ' + number.format(item.grams) + ' g'}
            {item.detectionCount > 1 && ' · ' + item.estimatedCount + '/' + item.detectionCount + ' vùng có số gram'}
          </p>
          {item.dishes.length > 0
            ? <DishForm dishes={item.dishes} grams={item.grams?.toFixed(2)} button="Xác nhận món và gram"
              onSubmit={(dish) => addDish(dish, item.index)} />
            : <p>Chưa có biến thể tương ứng. Tìm món trong danh mục bên dưới nếu có.</p>}
          <button type="button" onClick={() => dismiss(item.index)}>Bỏ gợi ý</button>
        </article>)}
        {meal?.items.map((item) => <article key={item.itemId}>
          <h3>{item.name}</h3>
          {confirmed ? <p>{number.format(item.grams)} g</p> :
            <form key={item.itemId + '-' + item.grams + '-' + item.isEstimate} className="meal-row" onSubmit={(event) => {
              event.preventDefault();
              editItem(item.itemId, 'PATCH', { grams: Number(new FormData(event.currentTarget).get('grams')) });
            }}>
              <label>Khối lượng (g)<input type="number" name="grams" min="0.01" max="10000" step="0.01" required defaultValue={item.grams} /></label>
              <button type="submit">{item.isEstimate ? 'Xác nhận gram' : 'Cập nhật gram'}</button>
              <button type="button" onClick={() => editItem(item.itemId, 'DELETE')}>Bỏ món</button>
            </form>}
        </article>)}
        {!confirmed && <details className="meal-add">
          <summary>Thêm món</summary>
          {dishes.length > 0
            ? <DishForm dishes={dishes} button="Thêm vào bữa" onSubmit={addDish} searchable />
            : <p>Danh mục dinh dưỡng hiện chưa có món.</p>}
        </details>}
        <button className="button button--primary" type="button" onClick={calculate} disabled={!nutritionReady}>
          Tính dinh dưỡng
        </button>
        {!nutritionReady && <p className="helper">Thêm ít nhất một món, xác nhận khối lượng và xử lý các gợi ý còn lại để tính dinh dưỡng.</p>}
      </section>
      {meal && previews.length > 0 && <PhotoPreview urls={previews} regions={regions} />}
      </div>}
    </fieldset>
    {showResults && <>
      <section className="meal-panel" aria-labelledby="meal-nutrition-title" tabIndex={-1} ref={nutritionPanel}>
        <h2 id="meal-nutrition-title">Dinh dưỡng của bữa ăn</h2>
        <NutritionValues metrics={nutrition.metrics} />
      </section>
      {memberId ? <MedicalAdvicePanel key={meal.mealId + ':' + meal.revision + ':' + memberId}
        mealId={meal.mealId} revision={nutrition.revision} memberId={memberId} />
        : <section className="meal-panel"><h2>Gợi ý theo hồ sơ</h2><p>Bữa này chưa gắn với hồ sơ thành viên.</p></section>}
      {!confirmed && memberId && <div className="meal-save">
        <button type="button" onClick={evaluate} disabled={action.busy}>Kiểm tra điều kiện lưu bữa</button>
        {assessment && <div>
          <h3>{levels[assessment.level] || assessment.level}</h3>
          <ul>{assessment.reasons.map((reason, index) => <li key={index}>{reason}</li>)}</ul>
          {assessment.level === 'INSUFFICIENT_DATA'
            ? <p>Bữa ăn được giữ ở bản nháp trong nhật ký.</p>
            : <button type="button" disabled={action.busy} onClick={confirm}>Xác nhận và lưu nhật ký</button>}
        </div>}
      </div>}
    </>}
    {meal && <Link className="button button--outline" to="/nhat-ky">Mở nhật ký</Link>}
  </section>;
}
