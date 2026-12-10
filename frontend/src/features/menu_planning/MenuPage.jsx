import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Modal, Notice, ResourceState } from '../../components/Feedback.jsx';
import { useAction } from '../../hooks/useAction.js';
import { useResource } from '../../hooks/useResource.js';
import { service, mealLabels } from '../../services/nutriplan.js';
import Icon from '../../components/Icon.jsx';

function today() {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

export default function MenuPage() {
  const family = useResource(service.getFamily);
  const plans = useResource(service.listPlans);
  const action = useAction();
  const [useProfile, setUseProfile] = useState(false);
  const [member, setMember] = useState('');
  const [date, setDate] = useState(today);
  const [energy, setEnergy] = useState(null);
  const [plan, setPlan] = useState(null);
  const [editing, setEditing] = useState(null);
  const memberId = member || family.data?.[0]?.id || '';
  const selectedMember = family.data?.find((person) => Number(person.id) === Number(memberId));
  const energyGoal = energy ?? (useProfile ? selectedMember?.energyGoalKcal : '') ?? '';
  const isPreview = plan && plan.planId == null;

  async function generate(event) {
    event.preventDefault();
    const result = await action.run(
      () => useProfile
        ? service.generateMenu(memberId, date, energyGoal)
        : service.previewMenu(date, energyGoal),
      useProfile ? 'Đã tạo và lưu thực đơn một ngày.' : 'Đã tạo thực đơn mẫu.',
    );
    if (result) {
      setPlan(result);
      if (useProfile) plans.refresh();
    }
  }
  async function open(id) {
    const result = await action.run(() => service.getPlan(id));
    if (result) setPlan(result);
  }
  async function modify(operation, message) {
    const result = await action.run(async () => {
      await operation();
      return service.getPlan(plan.planId);
    }, message);
    if (result) { setPlan(result); setEditing(null); plans.refresh(); }
  }
  async function choose(item) {
    const alternatives = await action.run(() => service.getAlternatives(plan.planId, item.itemId));
    if (alternatives) setEditing({ item, alternatives });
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
      const response = await service.exportMenu(plan.planId, format);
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
  return <div className="page menu-page">
    <header className="page-top">
      <div><h1>Thực đơn trong ngày</h1><p>Bữa sáng 1–2 món, bữa trưa và tối mỗi bữa 3–5 món. Bữa sáng và trưa có nhiều calo hơn bữa tối.</p></div>
      <Link className="text-link" to="/thuc-don/hom-nay">Hôm nay ăn gì?</Link>
    </header>
    <Notice message={action.notice} onClose={() => action.setNotice('')} />
    {action.error && !editing && <p className="form-error" role="alert">{action.error}</p>}
    <ResourceState loading={family.loading || plans.loading} error={family.error || plans.error}
      onRetry={() => { family.refresh(); plans.refresh(); }} />
    {useProfile && !family.loading && !memberId && <p>Thêm thành viên tại <Link to="/gia-dinh">Gia đình</Link> để lưu thực đơn.</p>}
    <div className="planner-layout">
    <form className="panel menu-panel menu-form" onSubmit={generate}>
      <div className="planner-form-heading"><span className="overview-icon"><Icon name="menu" size={24} /></span><div><h2>Lên thực đơn của bạn</h2><p>Một ngày được chuẩn bị, thêm thời gian bên nhau.</p></div></div>
      <label>Chế độ<select value={useProfile ? 'profile' : 'preview'} onChange={(event) => setUseProfile(event.target.value === 'profile')}>
        <option value="preview">Xem thử theo calo</option>
        <option value="profile">Tạo và lưu theo hồ sơ</option>
      </select></label>
      {useProfile && <label>Thành viên<select required value={memberId} onChange={(event) => { setMember(event.target.value); setEnergy(null); }}>
        <option value="">Chọn thành viên</option>
        {family.data?.map((person) => <option key={person.id} value={person.id}>{person.name}</option>)}
      </select></label>}
      <label>Ngày lên thực đơn<input required type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label>
      <label>Lượng calo mong muốn trong ngày (kcal)<input required type="number" min={1} max={10000} step={1}
        value={energyGoal} onChange={(event) => setEnergy(event.target.value)} aria-describedby="menu-energy-help" /></label>
      <p id="menu-energy-help" className="helper">Giá trị này chỉ áp dụng cho ngày đã chọn. Khẩu phần sẽ được tính theo dữ liệu dinh dưỡng của món ăn.</p>
      <button className="button button--primary" disabled={action.busy || (useProfile && !memberId)}><Icon name="sparkles" size={18} />{action.busy ? 'Đang tạo thực đơn…' : useProfile ? 'Tạo và lưu thực đơn' : 'Tạo thực đơn mẫu'}</button>
    </form>
    <aside className="planner-note"><span className="planner-note__icon"><Icon name="leaf" size={28} /></span><h2>Bữa ăn vừa ý,<br />theo nhịp nhà mình.</h2><p>Bạn luôn có thể điều chỉnh món ăn sau khi tạo thực đơn.</p><ul><li><Icon name="check" size={18} /> Đổi món để thêm lựa chọn</li><li><Icon name="lock" size={18} /> Giữ lại món cả nhà thích</li><li><Icon name="diary" size={18} /> Lưu và xem lại bất cứ lúc nào</li></ul></aside>
    </div>
    <section className="panel menu-panel saved-plans">
      <div className="section-head"><div><span className="eyebrow">GỌN GÀNG TRONG MỘT CHỖ</span><h2>Thực đơn đã lưu</h2></div><span className="saved-plans__count">{plans.data?.length ?? 0} thực đơn</span></div>
      {plans.data?.length === 0 && <div className="saved-plans__empty"><span className="overview-icon"><Icon name="menu" size={28} /></span><div><h3>Để bữa ăn tiếp theo bắt đầu từ đây</h3><p>Thực đơn bạn tạo sẽ được lưu lại để dễ xem và điều chỉnh.</p></div></div>}
      <ul className="menu-list">{plans.data?.map((item) => <li key={item.planId}>
        <button className={`saved-plan-button${plan?.planId === item.planId ? ' is-selected' : ''}`} disabled={action.busy} onClick={() => open(item.planId)} aria-pressed={plan?.planId === item.planId}><Icon name="menu" size={21} /><span><b>{item.startDate}</b><small>{item.days} ngày · {family.data?.find((person) => Number(person.id) === item.memberId)?.name || 'Thành viên'}</small></span><span className="saved-plan-button__label">{plan?.planId === item.planId ? 'Đang xem' : 'Xem thực đơn'}</span></button>
      </li>)}</ul>
    </section>
    {plan && <>
      <section className="panel menu-panel">
        <h2>Thực đơn ngày {plan.startDate}</h2>
        <p>{isPreview ? 'Bản xem thử (không lưu)' : family.data?.find((person) => Number(person.id) === plan.memberId)?.name || 'Thành viên'} · {plan.energyGoalKcal != null ? `${plan.energyGoalKcal} kcal đã nhập` : 'Chưa lưu mức năng lượng riêng'}</p>
        {isPreview && <p>Thực đơn mẫu không xét bệnh lý hoặc dị ứng của thành viên.</p>}
        {!isPreview && <div className="card-actions">
          <button className="text-button" disabled={action.busy} onClick={check}>Kiểm tra quy tắc</button>
          <button className="text-button" disabled={action.busy} onClick={() => modify(() => service.regenerateMenu(plan.planId), 'Đã cập nhật thực đơn.')}>Tạo lại món chưa khóa</button>
          <button className="text-button" disabled={action.busy || !plan.canUndo} onClick={() => modify(() => service.undoMenu(plan.planId), 'Đã hoàn tác.')}>Hoàn tác</button>
          <button className="text-button" disabled={action.busy} onClick={() => download('pdf')}>Tải PDF</button>
          <button className="text-button text-button--danger" disabled={action.busy} onClick={remove}>Xóa thực đơn</button>
        </div>}
        {plan.validation?.hardConstraintsPassed === false && <div className="menu-evidence" role="status">
          <strong>Bản dự thảo · Chưa xác nhận phù hợp bệnh lý</strong>
          <p>Hệ thống chưa có đủ dữ liệu để xác nhận thực đơn phù hợp với bệnh lý của thành viên.</p>
          {plan.validation?.warnings?.filter((issue) => issue.type === 'medical_kb')
            .map((issue) => <p key={issue.message}>{issue.message}</p>)}
        </div>}
      </section>
      {plan.days.map((day) => <section key={day.date}>
        <div className="section-head"><h2>{day.date}</h2>{day.dayTotals.energyKcal != null && <strong>Tổng cả ngày: {day.dayTotals.energyKcal} kcal</strong>}</div>
        {day.goalDiff?.energyKcal != null && <p className="helper">Chênh lệch với lượng calo đã nhập: {day.goalDiff.energyKcal > 0 ? '+' : ''}{day.goalDiff.energyKcal} kcal.</p>}
        <div className="menu-grid">{day.meals.map((meal) => <article className="panel menu-panel planned-meal" key={meal.mealType}>
          <div className="planned-meal__heading"><span className="overview-icon"><Icon name={meal.mealType === 'breakfast' ? 'sun' : meal.mealType === 'dinner' ? 'moon' : 'plate'} size={22} /></span><h3>{mealLabels[meal.mealType] || meal.mealType}</h3></div>
          {meal.totals?.energyKcal != null && <p>Tổng bữa: {meal.totals.energyKcal} kcal</p>}
          <ul className="menu-list">{meal.items.map((item) => <li key={item.itemId}>
            <strong>{item.name}</strong>
            <p className="menu-portion">Khẩu phần: <b>{item.grams} g</b> · {item.nutrition?.energyKcal ?? 'Chưa có'} kcal</p>
            {!isPreview && <div className="card-actions">
              <button className="text-button" disabled={action.busy || item.locked} onClick={() => choose(item)}>Đổi món</button>
              <button className="text-button" disabled={action.busy} onClick={() => modify(
                () => service.lockMenuItem(plan.planId, item.itemId, !item.locked), 'Đã cập nhật trạng thái khóa.',
              )}>{item.locked ? 'Mở khóa' : 'Khóa món'}</button>
            </div>}
          </li>)}</ul>
        </article>)}</div>
      </section>)}
    </>}
    {editing && <Modal title="Chọn món thay thế" onClose={() => setEditing(null)}>
      {action.error && <p className="form-error" role="alert">{action.error}</p>}
      {!editing.alternatives.length && <p>Chưa có món thay thế đáp ứng quy tắc.</p>}
      <div className="alternative-list">{editing.alternatives.map((item) => <button type="button" key={item.dishId} disabled={action.busy} onClick={() => modify(
        () => service.replaceMenuItem(plan.planId, editing.item.itemId, item.dishId, item.grams ?? editing.item.grams), 'Đã đổi món.',
      )}>{item.name} · {item.grams} g</button>)}</div>
    </Modal>}
  </div>;
}
