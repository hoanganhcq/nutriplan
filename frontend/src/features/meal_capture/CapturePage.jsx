import { useEffect, useRef, useState } from 'react';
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
  const manualHeading = useRef(null);
  const [allowExternal, setAllowExternal] = useState(false);
  const [allowLlm, setAllowLlm] = useState(false);
  const permissions = useResource(service.getSettings);
  const explanationService = useResource(service.getExplanationService);
  const action = useRequest();

  function focusManualEntry() {
    manualHeading.current?.focus();
  }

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
    if (!file || file.size > 3 * 1024 * 1024) {
      action.run(async () => { throw new Error('Ảnh tối đa 3 MiB. Hãy giảm dung lượng ảnh rồi thử lại.'); });
      return;
    }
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
      } catch (error) {
        if (error.code === 'VISION_UNAVAILABLE' || ['PROXY_TIMEOUT', 'PROXY_UNAVAILABLE'].includes(error.code)) {
          setVision({ ...vision, status: 'unavailable' });
        }
        throw error;
      } finally {
        setAllowExternal(false);
        permissions.refresh();
      }
    });
  }

  function addDish(item, suggestionIndex) {
    action.run(async () => {
      const result = meal
        ? await request(`/meals/${meal.mealId}/items`, { method: 'POST', body: { ...item, confirmWeight: true } })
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
    <fieldset className="meal-flow__controls" disabled={action.busy || !members.length || confirmed}>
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
        {!meal && !draftId && <form onSubmit={upload} className="stack-form capture-form" aria-busy={action.busy}>
          <VisionStatus vision={vision} onManualEntry={focusManualEntry} />
          <label className={`upload-zone${vision?.status !== 'available' ? ' upload-zone--unavailable' : ''}`}>
            <input name="images" type="file" accept="image/jpeg,image/png,image/webp" required
              disabled={vision?.status !== 'available'}
              aria-label="Chọn ảnh bữa ăn" aria-describedby="capture-file-hint capture-ai-note"
              onChange={(event) => { setFile(event.target.files[0] || null); }} />
            <span className="upload-icon"><Icon name="camera" size={32} /></span>
            <b>{file?.name || (vision?.status === 'available' ? 'Chọn ảnh bữa ăn' : vision ? 'Nhận diện ảnh đang tạm ngưng' : 'Đang kiểm tra kết nối…')}</b>
            <small id="capture-file-hint">JPEG, PNG hoặc WebP · Một ảnh, tối đa 3 MiB</small>
          </label>
          <div className="capture-note" id="capture-ai-note">
            <Icon name="info" size={18} />
            <p><strong>AI chỉ đưa ra gợi ý.</strong> Bạn cần kiểm tra món và điều chỉnh gram trước khi thêm vào bữa ăn.</p>
          </div>
          {vision?.provider === 'http' && <ConsentField kind="send_image_to_ai_provider" compact
            granted={permissions.data?.consents.send_image_to_ai_provider === true}
            accepted={allowExternal} onChange={setAllowExternal} disabled={permissions.loading || action.busy || vision?.status !== 'available'} required />}
          <button className="button button--primary" type="submit" disabled={!file || vision?.status !== 'available' || (vision?.provider === 'http' && (permissions.loading || !!permissions.error))}>Nhận diện món ăn</button>
          {vision?.status === 'available' && !file && <p className="capture-action-hint">Chọn một ảnh để bật nút nhận diện.</p>}
        </form>}
      </section>
      {(!meal || file) && <div className={`preview-panel panel${file && preview ? '' : ' preview-panel--inspiration'}`}>
        {file && preview
          ? <img src={preview} alt="Ảnh bữa ăn đã chọn" />
          : <div className="capture-inspiration"><FoodPhoto variant="colorful" /><span className="capture-inspiration__label">Ảnh minh họa</span><div><Icon name="camera" size={25} /><h2>Mỗi bữa ăn có một câu chuyện.</h2><p>Chọn ảnh của bạn để bắt đầu ghi lại. Ảnh đã chọn sẽ hiển thị ở đây.</p></div></div>}
      </div>}
      </div>
      {recognitionEmpty && <p>Ảnh chưa có món nhận diện được. Bạn có thể thêm từ danh mục.</p>}
      {suggestions.length > 0 && <section className="meal-panel">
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
      {!confirmed && (!draftId || meal) && <section className="meal-panel" aria-labelledby="manual-food-heading">
        <h2 id="manual-food-heading" className="capture-manual-heading" tabIndex={-1} ref={manualHeading}>Thêm món từ danh mục</h2>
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
            editItem(item.itemId, 'PATCH', { grams: Number(new FormData(event.currentTarget).get('grams')) });
          }}>
            <label>Gram của {item.name}<input type="number" name="grams" min="0.01" max="10000" step="0.01" required defaultValue={item.grams} /></label>
            {!confirmed && <>
              <button type="submit">{item.isEstimate ? 'Xác nhận gram' : 'Cập nhật gram'}</button>
              <button type="button" onClick={() => editItem(item.itemId, 'DELETE')}>Bỏ món</button>
            </>}
          </form>
        </article>)}
        <h3>Tổng dinh dưỡng</h3>
        <dl className="meal-totals">{Object.entries(nutrients).map(([key, name]) => <div key={key}>
          <dt>{name}</dt><dd>{meal.totals[key] == null ? 'Thiếu dữ liệu' : `${meal.totals[key]} ${key === 'kcal' ? 'kcal' : 'g'}`}</dd>
        </div>)}</dl>
        {!confirmed && <button type="button" onClick={evaluate} disabled={!meal.items.length || hasEstimates || Boolean(suggestions.length)}>
          Đánh giá theo hồ sơ
        </button>}
        {assessment && <div>
          <h3>{levels[assessment.level] || assessment.level}</h3>
          {assessment.level === 'RED' && <p role="alert">Cảnh báo RED vẫn còn hiệu lực khi ghi nhận bữa ăn. Việc lưu nhật ký không có nghĩa bữa ăn an toàn hoặc đạt yêu cầu dinh dưỡng.</p>}
          <ResourceState loading={explanationService.loading} error={explanationService.error} onRetry={explanationService.refresh} />
          {!explanation && explanationService.data?.usesLlm && <ConsentField kind="llm_explanation"
            granted={permissions.data?.consents.llm_explanation === true} accepted={allowLlm} onChange={setAllowLlm}
            disabled={permissions.loading || action.busy} />}
          {!explanation && explanationService.data && !explanationService.data.usesLlm && <p className="helper">Giải thích hiện dùng nội dung mẫu, không gọi LLM và không cần cấp quyền LLM.</p>}
          {!explanation && <button type="button" onClick={explain} disabled={explanationService.loading || !!explanationService.error || (explanationService.data?.usesLlm && (permissions.loading || !!permissions.error || (!permissions.data?.consents.llm_explanation && !allowLlm)))}>Xem giải thích</button>}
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
