import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { currentSession, levels, nutrients, request } from '../../services/api.js';
import useRequest from '../../services/useRequest.js';
import Icon from '../../components/Icon.jsx';
import { FoodPhoto } from '../../components/FoodPhotography.jsx';
import ConsentField from '../../components/ConsentField.jsx';
import { service } from '../../services/nutriplan.js';
import { runWithConsent } from '../../services/consent.js';
import { useResource } from '../../hooks/useResource.js';
import { ResourceState } from '../../components/Feedback.jsx';
import { allergyLabels, conditionLabels } from '../family_profiles/conditions.js';

function assessmentReason(reason) {
  const messages = {
    'Profile data is invalid': 'Thông tin trong hồ sơ không hợp lệ.',
    'Condition-specific evaluation is not configured': 'Chưa có đánh giá theo bệnh lý.',
    'Meal contains no dishes': 'Bữa ăn chưa có món.',
    'Verified rules have different versions': 'Các quy tắc đã xác minh khác phiên bản.',
    'Missing verified rule: general/nutrition': 'Chưa có quy tắc dinh dưỡng chung đã xác minh.',
  };
  if (messages[reason]) return messages[reason];
  const rule = reason.match(/^Missing verified rule: (condition|allergy)\/(\w+)$/);
  if (rule) {
    const [, kind, code] = rule;
    const label = (kind === 'allergy' ? allergyLabels : conditionLabels)[code] ?? code;
    return `Chưa có quy tắc đã xác minh cho ${label.toLowerCase()}.`;
  }
  const allergen = reason.match(/^(Allergen|Reference allergen|Possible allergen|Unknown allergens) ([\w,]+) in (.+)$/);
  if (allergen) {
    const [, status, codes, dish] = allergen;
    const labels = codes.split(',').map((code) => (allergyLabels[code] ?? code).toLowerCase()).join(', ');
    if (status === 'Allergen') return `${dish} chứa ${labels}.`;
    if (status === 'Reference allergen') return `Theo bản ghi tham chiếu, ${dish} có chứa ${labels}.`;
    if (status === 'Possible allergen') return `${dish} có thể chứa ${labels}. Chưa xác minh công thức.`;
    return `Chưa có dữ liệu về ${labels} trong ${dish}.`;
  }
  const prefixes = [
    ['Missing verified rule: ', 'Chưa có quy tắc đã xác minh cho '],
    ['Nutrition source incomplete for ', 'Chưa đủ dữ liệu dinh dưỡng cho '],
    ['Allergen data unverified for ', 'Thông tin dị ứng chưa được xác minh cho '],
    ['Allergen codes missing for ', 'Chưa có mã dị nguyên cho '],
    ['Texture not verified for ', 'Kết cấu món ăn chưa được xác minh cho '],
  ];
  const matching = prefixes.find(([prefix]) => reason.startsWith(prefix));
  return matching ? matching[1] + reason.slice(matching[0].length) : reason;
}

function DishForm({ dishes, grams, button, onSubmit }) {
  function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    onSubmit({ dishId: Number(data.get('dish')), grams: Number(data.get('grams')) });
  }

  return <form className="meal-row" onSubmit={submit}>
    <label>Món
      <select name="dish" required defaultValue={dishes.length === 1 ? dishes[0].dishId : ''}>
        <option value="">Chọn món</option>
        {dishes.map((dish) => <option key={dish.dishId} value={dish.dishId}>{dish.name}</option>)}
      </select>
    </label>
    <label>Khối lượng (g)<input name="grams" type="number" required min="0.01" max="10000" step="0.01" defaultValue={grams} /></label>
    <button type="submit">{button}</button>
  </form>;
}

async function loadDishes() {
  const dishes = [];
  let cursor = 0;
  do {
    const result = await request(`/dishes?limit=100&cursor=${cursor}`);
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
  const [mealType, setMealType] = useState('lunch');
  const [meal, setMeal] = useState(null);
  const [suggestions, setSuggestions] = useState([]);
  const [recognitionEmpty, setRecognitionEmpty] = useState(false);
  const [assessment, setAssessment] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [vision, setVision] = useState(null);
  const [allowExternal, setAllowExternal] = useState(false);
  const permissions = useResource(service.getSettings);
  const action = useRequest();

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
    if (draftId && String(meal?.mealId) === draftId) return;
    action.run(async () => {
      const [profiles, catalog, draft, savedAssessments] = await Promise.all([
        request(`/members?householdId=${session.householdId}`),
        loadDishes(),
        draftId ? request(`/meals/${draftId}`) : null,
        draftId ? request(`/meals/${draftId}/assessments`) : null,
      ]);
      setMembers(profiles.data);
      setDishes(catalog);
      const selectedMember = draft?.data.memberIds[0] || profiles.data[0]?.memberId || '';
      setMemberId(selectedMember);
      setMeal(draft?.data ?? null);
      setSuggestions([]);
      setRecognitionEmpty(false);
      setAssessment(savedAssessments?.data.assessments.find((item) => item.memberId === Number(selectedMember)) || null);
      setExplanation(null);
    });
  }, [session, draftId]);

  function updateMeal(next) {
    setMeal(next);
    setAssessment(null);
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
      setSuggestions((result.data.recognition || []).map((item, index) => ({ ...item, index })));
      setRecognitionEmpty(!result.data.recognition?.length && !result.data.items.length);
      setDishes(await loadDishes());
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

  function addDish(item, suggestionIndex) {
    const recognitionId = suggestions.find((suggestion) => suggestion.index === suggestionIndex)?.recognitionId;
    action.run(async () => {
      const result = meal
        ? await request(`/meals/${meal.mealId}/items`, { method: 'POST', body: { ...item, confirmWeight: true, recognitionId } })
        : await request('/meals', { method: 'POST', body: {
          householdId: session.householdId, mealType, memberIds: [Number(memberId)], items: [item],
        } });
      updateMeal(result.data);
      if (suggestionIndex !== undefined) {
        setSuggestions((previous) => previous.filter((suggestion) => suggestion.index !== suggestionIndex));
      }
    });
  }

  function editItem(itemId, method, body) {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/items/${itemId}`, { method, body });
      updateMeal(result.data);
    });
  }

  function evaluate() {
    action.run(async () => {
      setExplanation(null);
      const result = await request(`/meals/${meal.mealId}/assessments`, {
        method: 'POST', body: { memberIds: [Number(memberId)] },
      });
      setAssessment(result.data.assessments[0]);
    });
  }

  function explain() {
    action.run(async () => {
      setExplanation(null);
      const result = await request(`/assessments/${assessment.assessmentId}/explain`, {
        method: 'POST', body: { style: 'simple', maxWords: 120 },
      });
      setExplanation(result.data);
    });
  }

  function confirm() {
    action.run(async () => {
      const result = await request(`/meals/${meal.mealId}/confirm`, {
        method: 'POST', body: { eatenBy: [Number(memberId)] },
      });
      const savedLevel = result.data.journalEntries.find((item) => item.memberId === Number(memberId))?.level;
      if (savedLevel) setAssessment((previous) => ({ ...previous, level: savedLevel }));
      setExplanation(null);
      setMeal({ ...meal, status: result.data.status });
    });
  }

  if (!session) return <><h1>Chụp bữa ăn</h1><p>Tạo phiên tại <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p></>;
  const confirmed = meal?.status === 'confirmed';
  const hasEstimates = meal?.items.some((item) => item.isEstimate);
  const step = assessment || confirmed ? 2 : meal ? 1 : 0;

  return <section className="page capture-page meal-flow">
    <div className="page-top">
      <div><span className="eyebrow">LƯU MỘT BỮA ĂN, GIỮ MỘT THÓI QUEN</span><h1>Chụp bữa ăn</h1><p>Tải ảnh, xác nhận các món và xem đánh giá theo hồ sơ.</p></div>
    </div>
    <ol className="stepper">{['Chụp ảnh', 'Xác nhận món', 'Đánh giá'].map((label, index) =>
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
      {recognitionEmpty && <p>Ảnh chưa có món nhận diện được. Bạn có thể thêm từ danh mục.</p>}
      {!confirmed && suggestions.length > 0 && <section className="meal-panel">
        <h2>Gợi ý từ ảnh</h2>
        <p>Kiểm tra các vùng trùng nhau, chọn đúng món và xác nhận gram trước khi thêm.</p>
        {suggestions.map((item) => <article key={item.index}>
          <h3>{item.name}</h3>
          {item.confidence != null && <p>Điểm nhận diện: {(item.confidence * 100).toFixed(1)}% · không phải độ tin cậy của gram</p>}
          {item.grams != null && <p>Ước lượng từ ảnh {Math.round(item.grams)} g — cần kiểm tra và chỉnh lại theo khẩu phần thực tế.</p>}
          {item.dishes.length > 0
            ? <DishForm dishes={item.dishes} grams={item.grams?.toFixed(2)} button="Xác nhận món và gram"
                onSubmit={(dish) => addDish(dish, item.index)} />
            : <p>Chưa có món tương ứng trong KB. Có thể tìm trong danh mục bên dưới.</p>}
          <button type="button" onClick={() => setSuggestions(suggestions.filter((suggestion) => suggestion.index !== item.index))}>
            Bỏ gợi ý
          </button>
        </article>)}
      </section>}
      {!confirmed && (!draftId || meal) && <section className="meal-panel">
        <h2>Thêm món từ danh mục</h2>
        {dishes.length > 0
          ? <DishForm dishes={dishes} button="Thêm món" onSubmit={addDish} />
          : <p>Danh mục dinh dưỡng hiện chưa có món.</p>}
      </section>}
      {meal && <section className="meal-panel">
        <h2>{confirmed ? 'Bữa ăn đã ghi nhận' : 'Bữa ăn nháp'}</h2>
        <p>Ghi nhận bữa ăn là lưu bữa đã ăn vào nhật ký, không chứng nhận an toàn sức khỏe hay đạt yêu cầu dinh dưỡng.</p>
        {meal.items.map((item) => <article key={item.itemId}>
          <h3>{item.name}</h3>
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
        </article>)}
        <h3>Tổng dinh dưỡng</h3>
        <dl className="meal-totals">{Object.entries(nutrients).map(([key, name]) => {
          const value = (meal.knownTotals ?? meal.totals)[key];
          const unit = key === 'kcal' ? 'kcal' : 'g';
          const marker = meal.missingNutrients?.includes(key) ? ' *' : '';
          return <div key={key}><dt>{name}</dt><dd>{
            value == null ? 'Chưa có số liệu' : `${value} ${unit}${marker}`
          }</dd></div>;
        })}</dl>
        {meal.missingNutrients?.length > 0 && <p className="helper">* Tổng phần đã biết. Một số món chưa có số liệu cho chỉ số này.</p>}
        {!confirmed && <button type="button" onClick={evaluate} disabled={!meal.items.length || hasEstimates || Boolean(suggestions.length)}>
          Đánh giá theo hồ sơ
        </button>}
        {assessment && <div>
          <h3>{levels[assessment.level] || assessment.level}</h3>
          {['INSUFFICIENT_DATA', 'RED'].includes(assessment.level) && assessment.reasons?.length > 0 && <ul>
            {assessment.reasons.map((reason, index) => <li key={index}>{assessmentReason(reason)}</li>)}
          </ul>}
          {assessment.level === 'RED' && <p role="alert">Cảnh báo RED vẫn còn hiệu lực khi ghi nhận bữa ăn. Việc lưu nhật ký không có nghĩa bữa ăn an toàn hoặc đạt yêu cầu dinh dưỡng.</p>}
          <button type="button" onClick={explain}>Nêu ý nghĩa</button>
          {explanation && <><p>{explanation.explanation}</p><p>{explanation.disclaimer}</p></>}
          {!confirmed && (assessment.level === 'INSUFFICIENT_DATA'
            ? <p>Bữa ăn được giữ ở bản nháp trong nhật ký.</p>
            : <button type="button" onClick={confirm}>Ghi nhận bữa ăn vào nhật ký</button>)}
        </div>}
      </section>}
    </fieldset>
    {meal && <Link className="button button--outline" to="/nhat-ky">Mở nhật ký</Link>}
  </section>;
}
