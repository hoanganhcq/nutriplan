import { useEffect, useState } from 'react';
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

function DishForm({ dishes, grams, button, onSubmit }) {
  const [selected, setSelected] = useState(() => dishes.length === 1 ? String(dishes[0].dishId) : '');
  const [details, setDetails] = useState(null);
  const [weight, setWeight] = useState(grams ?? '');
  const dish = dishes.find((item) => String(item.dishId) === selected);

  useEffect(() => {
    if (!selected || !dish) return;
    const controller = new AbortController();
    request(`/dishes/${selected}`, { signal: controller.signal })
      .then(({ data }) => {
        if (controller.signal.aborted) return;
        setDetails(data);
        setWeight((current) => current || data.defaultPortionG || '');
      })
      .catch(() => {});
    return () => controller.abort();
  }, [selected, dish?.dishId]);

  function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    onSubmit({ dishId: Number(data.get('dish')), grams: Number(data.get('grams')) });
  }

  const info = details?.dishId === dish?.dishId ? details : dish;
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
    <label>Khối lượng (g)<input name="grams" type="number" required min="0.01" max="10000" step="0.01"
      value={weight} onChange={(event) => setWeight(event.target.value)} /></label>
    <button type="submit">{button}</button>
    {info?.per100g && <details className="dish-nutrition">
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
  const [preview, setPreview] = useState('');
  const [vision, setVision] = useState(null);
  const [allowExternal, setAllowExternal] = useState(false);
  const permissions = useResource(service.getSettings);
  const action = useRequest();
  const suggestions = meal?.recognition ?? [];

  useEffect(() => {
    let active = true;
    const refresh = () => request('/services/vision', { auth: false })
      .then((result) => { if (active) setVision(result); })
      .catch(() => { if (active) setVision({ status: 'unavailable' }); });
    refresh();
    const timer = setInterval(refresh, 30000);
    return () => { active = false; clearInterval(timer); };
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
    if (!draftId) setParams({ draft: next.mealId }, { replace: true });
  }

  function upload(event) {
    event.preventDefault();
    const body = new FormData(event.currentTarget);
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
  const canRecord = Boolean(meal?.items.length) && !hasEstimates;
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
          <p role="status">{vision?.status === 'available'
            ? vision.processing === 'local' ? 'AI VietFood đã sẵn sàng · Ảnh được xử lý trên máy này.' : 'Dịch vụ nhận diện đã sẵn sàng.'
            : 'Nhận diện ảnh chưa sẵn sàng. Bạn vẫn có thể chọn món thủ công bên dưới.'}</p>
          {vision?.processing === 'local' && <p className="helper">Model gợi ý món và khẩu phần. Hãy kiểm tra món, các vùng trùng nhau và gram trước khi thêm vào bữa ăn.</p>}
          {vision?.provider === 'http' && <ConsentField kind="send_image_to_ai_provider"
            granted={permissions.data?.consents.send_image_to_ai_provider === true}
            accepted={allowExternal} onChange={setAllowExternal} disabled={permissions.loading || action.busy} required />}
          <label className="upload-zone">
            <input name="images" type="file" accept="image/jpeg,image/png,image/webp" required
              disabled={vision?.status !== 'available'}
              onChange={(event) => { setFile(event.target.files[0] || null); }} />
            <span className="upload-icon"><Icon name="camera" size={32} /></span>
            <b>{file?.name || 'Chọn ảnh bữa ăn'}</b>
            <small>JPEG, PNG hoặc WebP · {vision?.provider === 'http' ? 'Dưới 4 MiB' : 'Tối đa 8 MB'}</small>
          </label>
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
        <h2>Thêm món từ danh mục</h2>
        <label>Tìm theo tên món<input type="search" value={query} onChange={(event) => setQuery(event.target.value)} /></label>
        {searchState === 'loading' ? <p role="status">Đang tải món…</p>
          : searchState === 'error' ? <p role="alert">Không tải được danh mục. Hãy thử tìm lại.</p>
            : dishes.length > 0
              ? <DishForm key={query} dishes={dishes} button="Thêm món" onSubmit={addDish} />
              : <p>Không có món khớp với từ khóa.</p>}
      </section>}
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
            if (!confirmed) editItem(item.itemId, 'PATCH', { grams: Number(new FormData(event.currentTarget).get('grams')) });
          }}>
            <label>Gram của {item.name}<input type="number" name="grams" min="0.01" max="10000" step="0.01" required readOnly={confirmed} defaultValue={item.grams} /></label>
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
        {!confirmed && <>
          <button type="button" onClick={confirm} disabled={!canRecord}>Ghi nhận bữa ăn vào nhật ký</button>
          {!canRecord && <p className="helper">Để lưu bữa đã ăn, hãy thêm món và xác nhận gram.</p>}
        </>}
      </section>}
    </fieldset>
    {meal && <Link className="button button--outline" to="/nhat-ky">Mở nhật ký</Link>}
  </section>;
}
