import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Modal, Notice, ResourceState } from '../../components/Feedback.jsx';
import { useAction } from '../../hooks/useAction.js';
import { useResource } from '../../hooks/useResource.js';
import { service, mealLabels } from '../../services/nutriplan.js';
import Icon from '../../components/Icon.jsx';
import { allergyLabels } from '../family_profiles/conditions.js';

const dateFormat = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'long', timeZone: 'UTC' });
const numberFormat = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 2 });

function profileAllergies(person) {
  return person?.allergies?.filter((code) => code !== 'none').map((code) => allergyLabels[code] ?? code) ?? [];
}

function today() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export default function MenuPage() {
  const family = useResource(service.getFamily);
  const plans = useResource(service.listPlans);
  const action = useAction();
  const [member, setMember] = useState('');
  const [date, setDate] = useState(today);
  const [energy, setEnergy] = useState(null);
  const [plan, setPlan] = useState(null);
  const [draftHistory, setDraftHistory] = useState([]);
  const [editing, setEditing] = useState(null);
  const resultHeading = useRef(null);
  const focusResult = useRef(false);
  const memberId = member || family.data?.[0]?.id || '';
  const selectedMember = family.data?.find((person) => Number(person.id) === Number(memberId));
  const resultMember = family.data?.find((person) => Number(person.id) === plan?.memberId);
  const isDraft = plan && plan.planId == null;
  const energyGoal = energy ?? selectedMember?.energyGoalKcal ?? '';
  const allergies = profileAllergies(selectedMember);
  const resultAllergies = profileAllergies(resultMember);
  const validationMessages = [...new Set((plan?.validation?.violations ?? [])
    .map((issue) => issue.message).filter(Boolean))];

  useEffect(() => {
    if (plan && focusResult.current) {
      focusResult.current = false;
      resultHeading.current?.focus();
    }
  }, [plan]);

  async function generate(event) {
    event.preventDefault();
    const result = await action.run(
      () => service.draftMenu(memberId, date, energyGoal),
      'Đã tạo thực đơn nháp. Hãy kiểm tra trước khi lưu.',
    );
    if (result) {
      focusResult.current = true;
      setPlan(result);
      setDraftHistory([]);
    }
  }
  async function confirm() {
    const result = await action.run(
      () => service.confirmMenu(plan),
      'Đã xác nhận và lưu thực đơn.',
    );
    if (result) {
      focusResult.current = true;
      setPlan(result);
      setDraftHistory([]);
      plans.refresh();
    }
  }
  async function open(id) {
    const result = await action.run(() => service.getPlan(id));
    if (result) {
      focusResult.current = true;
      setPlan(result);
    }
  }
  async function modify(operation, message) {
    const result = await action.run(async () => {
      await operation();
      return service.getPlan(plan.planId);
    }, message);
    if (result) { setPlan(result); setEditing(null); plans.refresh(); }
  }
  async function choose(item) {
    const alternatives = await action.run(() => isDraft
      ? service.getDraftAlternatives(plan, item.itemId)
      : service.getAlternatives(plan.planId, item.itemId));
    if (alternatives) setEditing({ item, alternatives });
  }
  function undoDraft() {
    const previous = draftHistory.at(-1);
    if (!previous) return;
    setPlan(previous);
    setDraftHistory((history) => history.slice(0, -1));
    setEditing(null);
  }
  function applyDraftAlternative(alternative) {
    setDraftHistory((history) => [...history, plan]);
    setPlan({
      ...plan,
      days: plan.days.map((day) => ({
        ...day,
        meals: day.meals.map((meal) => ({
          ...meal,
          items: meal.items.map((item) => item.itemId !== editing.item.itemId ? item : {
            ...item,
            dishId: alternative.dishId,
            name: alternative.name,
            grams: alternative.grams,
            nutrition: alternative.nutrition,
            source: alternative.source,
          }),
        })),
      })),
    });
    setEditing(null);
  }
  function checkDraft() {
    const passed = plan?.validation?.hardConstraintsPassed;
    action.setNotice(passed === false
      ? 'Thực đơn vẫn có cảnh báo theo hồ sơ.'
      : 'Đã đối chiếu bộ quy tắc hiện có.');
  }
  async function regenerateDraft() {
    const result = await action.run(
      () => service.draftMenu(memberId, date, energyGoal),
      'Đã tạo lại các món chưa khóa.',
    );
    if (result) {
      setDraftHistory((history) => [...history, plan]);
      setPlan(result);
      setEditing(null);
    }
  }
  async function check() {
    const result = await action.run(() => service.validateMenu(plan.planId));
    if (result) {
      setPlan({ ...plan, validation: result.validation || result });
      action.setNotice((result.validation || result).hardConstraintsPassed
        ? 'Đã đối chiếu bộ quy tắc hiện có.' : 'Thực đơn vẫn là bản dự thảo: chưa đủ căn cứ xác nhận phù hợp bệnh lý.');
    }
  }
  async function download(format) {
    await action.run(async () => {
      const response = isDraft
        ? await service.exportDraft(plan)
        : await service.exportMenu(plan.planId, format);
      const link = document.createElement('a');
      link.href = URL.createObjectURL(await response.blob());
      link.download = `nutriplan-${plan.startDate}.${format}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      return { data: true };
    });
  }
  async function remove() {
    if (!window.confirm('Xóa thực đơn đang mở?')) return;
    if (await action.run(() => service.removePlan(plan.planId), 'Đã xóa thực đơn.')) {
      setPlan(null);
      plans.refresh();
    }
  }
  return <div className="menu-page">
    <h2>Gợi ý 3 bữa 1 ngày</h2>
    <p>Lên thực đơn cho bữa sáng, trưa và tối.</p>
    <Notice message={action.notice} onClose={() => action.setNotice('')} />
    {action.error && !editing && <p className="form-error" role="alert">{action.error}</p>}
    <ResourceState loading={family.loading || plans.loading} error={family.error || plans.error}
      onRetry={() => { family.refresh(); plans.refresh(); }} />
    {!family.loading && !memberId && <p>Thêm thành viên tại <Link to="/gia-dinh">Gia đình</Link> để lưu thực đơn.</p>}
    <form className="panel menu-panel menu-form" onSubmit={generate}>
      <h2 className="planner-form-heading">Lên thực đơn</h2>
      <label>Thành viên<select required value={memberId} onChange={(event) => { setMember(event.target.value); setEnergy(null); }}>
        <option value="">Chọn thành viên</option>
        {family.data?.map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}
      </select></label>
      <label>Ngày<input required type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label>
      <label>Mục tiêu calo (kcal/ngày)<input required type="number" min={1} max={10000} step={1}
        value={energyGoal} onChange={(event) => setEnergy(event.target.value)} /></label>
      <div className="planner-submit">
        <p className="helper">{allergies.length ? `Dị ứng trong hồ sơ: ${allergies.join(', ')}.` : 'Dùng thông tin trong hồ sơ thành viên.'}</p>
        <button className="button button--primary" disabled={action.busy || !memberId}><Icon name="sparkles" size={18} />{action.busy ? 'Đang xử lý…' : 'Tạo thực đơn'}</button>
      </div>
    </form>
    {plan && <>
      <section className="panel menu-panel">
        <h2 className="menu-result-heading" ref={resultHeading} tabIndex={-1}>Thực đơn {dateFormat.format(new Date(plan.startDate))}</h2>
        <p>{resultMember?.name || plan.memberName || 'Thành viên'}{plan.energyGoalKcal != null && ` · Mục tiêu ${numberFormat.format(plan.energyGoalKcal)} kcal`}</p>
        {!isDraft && <div className="card-actions">
          <button className="text-button" disabled={action.busy} onClick={check}>Kiểm tra quy tắc</button>
          <button className="text-button" disabled={action.busy} onClick={() => modify(() => service.regenerateMenu(plan.planId), 'Đã cập nhật thực đơn.')}>Tạo lại món chưa khóa</button>
          <button className="text-button" disabled={action.busy || !plan.canUndo} onClick={() => modify(() => service.undoMenu(plan.planId), 'Đã hoàn tác.')}>Hoàn tác</button>
          <button className="text-button" disabled={action.busy} onClick={() => download('pdf')}>Tải PDF</button>
          <button className="text-button text-button--danger" disabled={action.busy} onClick={remove}>Xóa thực đơn</button>
        </div>}
        {isDraft && <div className="card-actions">
          <button className="text-button" disabled={action.busy} onClick={checkDraft}>Kiểm tra quy tắc</button>
          <button className="text-button" disabled={action.busy} onClick={regenerateDraft}>Tạo lại món chưa khóa</button>
          <button className="text-button" disabled={action.busy || draftHistory.length === 0} onClick={undoDraft}>Hoàn tác</button>
          <button className="text-button" disabled={action.busy} onClick={() => download('pdf')}>Tải PDF</button>
        </div>}
        {isDraft && <div className="planner-submit">
          <p className="helper">Kiểm tra món ăn, khẩu phần và cảnh báo theo hồ sơ trước khi lưu thực đơn.</p>
          <button className="button button--primary" disabled={action.busy} onClick={confirm}>
            <Icon name="check" size={18} />{action.busy ? 'Đang lưu…' : 'Xác nhận và lưu thực đơn'}
          </button>
        </div>}
        {(plan.validation?.hardConstraintsPassed === false || resultAllergies.length > 0) && <div className="menu-evidence">
          <strong>{plan.validation?.hardConstraintsPassed === false ? 'Bản dự thảo · Chưa đạt kiểm tra theo hồ sơ' : 'Lưu ý theo hồ sơ'}</strong>
          {resultAllergies.length > 0 && <p>Dị ứng: {resultAllergies.join(', ')}. Kiểm tra nguyên liệu thực tế và khả năng tiếp xúc chéo khi chế biến.</p>}
          {validationMessages.length > 0 && <ul>{validationMessages.map((message) => <li key={message}>{message}</li>)}</ul>}
        </div>}
      </section>
      {plan.days.map((day) => <section key={day.date}>
        <div className="section-head"><h2>{plan.days.length > 1 ? dateFormat.format(new Date(day.date)) : 'Các bữa trong ngày'}</h2>{day.dayTotals.energyKcal != null && <strong>{numberFormat.format(day.dayTotals.energyKcal)} kcal cả ngày</strong>}</div>
        {day.goalDiff?.energyKcal != null && <p className="helper">Chênh lệch với lượng calo đã nhập: {day.goalDiff.energyKcal > 0 ? '+' : ''}{day.goalDiff.energyKcal} kcal.</p>}
        <div className="menu-grid">{day.meals.map((meal) => <article className="panel menu-panel planned-meal" key={meal.mealType}>
          <div className="planned-meal__heading"><span className="overview-icon"><Icon name={meal.mealType === 'breakfast' ? 'sun' : meal.mealType === 'dinner' ? 'moon' : 'plate'} size={22} /></span><h3>{mealLabels[meal.mealType] || meal.mealType}</h3></div>
          {meal.totals?.energyKcal != null && <p>Tổng bữa: {meal.totals.energyKcal} kcal</p>}
          <ul className="menu-list">{meal.items.map((item) => <li key={item.itemId}>
            <strong>{item.name}</strong>
            <p className="menu-portion">{numberFormat.format(item.grams)} g · {item.nutrition?.energyKcal != null ? `${numberFormat.format(item.nutrition.energyKcal)} kcal` : 'Thiếu dữ liệu năng lượng'}</p>
            {/^https?:\/\//i.test(item.source?.url ?? '') && <a className="menu-source" href={item.source.url} target="_blank" rel="noreferrer">{item.source.name || 'Nguồn dinh dưỡng'}</a>}
            <div className="card-actions">
              <button className="text-button" disabled={action.busy || item.locked} onClick={() => choose(item)}>Đổi món</button>
              {!isDraft && <button className="text-button" disabled={action.busy} onClick={() => modify(
                () => service.lockMenuItem(plan.planId, item.itemId, !item.locked), 'Đã cập nhật trạng thái khóa.',
              )}>{item.locked ? 'Mở khóa' : 'Khóa món'}</button>}
            </div>
          </li>)}</ul>
        </article>)}</div>
      </section>)}
    </>}
    <section className="panel menu-panel saved-plans">
      <div className="section-head"><h2>Thực đơn đã lưu</h2>{plans.data && <span className="saved-plans__count">{plans.data.length} thực đơn</span>}</div>
      {plans.data?.length === 0 && <p className="helper">Chưa có thực đơn đã lưu.</p>}
      <ul className="menu-list">{plans.data?.map((item) => <li key={item.planId}>
        <button className={`saved-plan-button${plan?.planId === item.planId ? ' is-selected' : ''}`} disabled={action.busy} onClick={() => open(item.planId)} aria-pressed={plan?.planId === item.planId}><Icon name="menu" size={21} /><span><b>{dateFormat.format(new Date(item.startDate))}</b><small>{family.data?.find((person) => Number(person.id) === item.memberId)?.name || 'Thành viên'}</small></span><span className="saved-plan-button__label">{plan?.planId === item.planId ? 'Đang xem' : 'Xem thực đơn'}</span></button>
      </li>)}</ul>
    </section>
    {editing && <Modal title="Chọn món thay thế" onClose={() => setEditing(null)}>
      {action.error && <p className="form-error" role="alert">{action.error}</p>}
      {!editing.alternatives.length && <p>Chưa có món thay thế đáp ứng quy tắc.</p>}
      <div className="alternative-list">{editing.alternatives.map((item) => <button type="button" key={item.dishId} disabled={action.busy} onClick={() => isDraft
        ? applyDraftAlternative(item)
        : modify(() => service.replaceMenuItem(plan.planId, editing.item.itemId, item.dishId, item.grams ?? editing.item.grams), 'Đã đổi món.')
      }>{item.name} · {item.grams} g</button>)}</div>
    </Modal>}
  </div>;
}
