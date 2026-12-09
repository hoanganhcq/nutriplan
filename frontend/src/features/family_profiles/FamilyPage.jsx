import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Modal, Notice, ResourceState } from '../../components/Feedback.jsx';
import { useResource } from '../../hooks/useResource.js';
import { useAction } from '../../hooks/useAction.js';
import { service } from '../../services/nutriplan.js';
import ConsentField from '../../components/ConsentField.jsx';
import { runWithConsent } from '../../services/consent.js';
import { conditionLabels as conditions, hasLegacyConditions, supportedConditions } from './conditions.js';
import familyBackground from '../../../../data/FE_images/OIP.webp';
import '../../styles/family.css';

const emptyProfile = { name: '', age: '', energyGoalKcal: '', conditions: [], allergies: [] };
const allergies = {
  milk: 'Sữa', egg: 'Trứng', peanut: 'Đậu phộng', tree_nut: 'Hạt cây', soy: 'Đậu nành',
  wheat: 'Lúa mì', fish: 'Cá', shellfish: 'Hải sản có vỏ',
};

function ProfileOptions({ title, options, values, onChange }) {
  return <fieldset className="profile-options">
    <legend>{title}</legend>
    <div className="profile-options__grid">{Object.entries(options).map(([id, label]) => <label className="profile-option" key={id}>
      <span>{label}</span>
      <input type="checkbox" checked={values.includes(id)} onChange={(event) =>
        onChange(event.target.checked ? [...values, id] : values.filter((value) => value !== id))} />
    </label>)}</div>
  </fieldset>;
}

export default function FamilyPage() {
  const { memberId } = useParams();
  const family = useResource(service.getFamily);
  const permissions = useResource(service.getSettings);
  const action = useAction();
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyProfile);
  const [allowProfile, setAllowProfile] = useState(false);
  const selected = family.data?.find((item) => item.id === memberId);
  function edit(person) {
    action.setError('');
    setAllowProfile(false);
    setEditing(person || 'new');
    setForm(person ? {
      name: person.name, age: person.age, energyGoalKcal: person.energyGoalKcal ?? '',
      conditions: supportedConditions(person.conditions),
      allergies: (person.allergies || []).filter((value) => value !== 'none'),
    } : emptyProfile);
  }
  async function save(event) {
    event.preventDefault();
    const values = {
      ...form, name: form.name.trim(), age: Number(form.age),
      energyGoalKcal: form.energyGoalKcal === '' ? null : Number(form.energyGoalKcal),
    };
    if (!values.name) return action.setError('Vui lòng nhập họ và tên.');
    const result = await action.run(() => runWithConsent('store_health_profile', allowProfile, () => editing === 'new'
      ? service.addMember(values) : service.updateMember(editing.id, values)), 'Đã lưu hồ sơ.');
    setAllowProfile(false);
    permissions.refresh();
    if (result) { setEditing(null); family.refresh(); }
  }
  async function remove(person) {
    if (!window.confirm(`Xóa hồ sơ của ${person.name}?`)) return;
    if (await action.run(() => service.removeMember(person.id), 'Đã xóa hồ sơ.')) family.refresh();
  }
  return <div className="page">
    <div className="page-top family-hero" style={{ '--family-background': `url("${familyBackground}")` }}><div className="family-hero__copy"><h1>{selected?.name || 'Gia đình của bạn'}</h1><p>Quản lý hồ sơ để ghi nhận bữa ăn theo từng thành viên.</p></div></div>
    <Notice message={action.notice} onClose={() => action.setNotice('')} />
    <ResourceState loading={family.loading || permissions.loading} error={family.error || permissions.error}
      onRetry={() => { family.refresh(); permissions.refresh(); }} />
    {action.error && !editing && <p className="form-error" role="alert">{action.error}</p>}
    {!permissions.loading && permissions.data?.consents.store_health_profile === false &&
      <p>Bạn có thể cấp quyền lưu hồ sơ sức khỏe ngay khi thêm hoặc chỉnh sửa thành viên.</p>}
    {memberId && <Link to="/gia-dinh">← Tất cả thành viên</Link>}
    {!memberId && <div className="section-head"><h2>Thành viên</h2>
      <button className="button button--primary" onClick={() => edit(null)} disabled={permissions.loading || action.busy || !!permissions.error}>Thêm thành viên</button>
    </div>}
    <div className="member-grid">{(memberId ? (selected ? [selected] : []) : family.data || []).map((person) =>
      <article className="member-card panel" key={person.id}>
        <span className="avatar avatar--large" style={{ background: person.color }}>{person.avatar}</span>
        <h2>{person.name}</h2><p>{person.age} tuổi · {person.goal || 'Chưa đặt mục tiêu năng lượng'}</p>
        <p>{supportedConditions(person.conditions).map((condition) => conditions[condition]).join(', ')
          || (hasLegacyConditions(person.conditions) ? 'Có bệnh lý thuộc danh mục cũ' : 'Chưa ghi nhận bệnh lý')}</p>
        {hasLegacyConditions(person.conditions) && <p className="helper">Hồ sơ cần cập nhật theo ba nhóm bệnh hiện tại.</p>}
        <p>{person.allergies?.map((allergy) => allergies[allergy]).filter(Boolean).join(', ') || 'Chưa ghi nhận dị ứng'}</p>
        <div className="card-actions">
          {!memberId && <Link to={`/gia-dinh/${person.id}`}>Xem hồ sơ</Link>}
          <button className="text-button" onClick={() => edit(person)} disabled={permissions.loading || action.busy || !!permissions.error}>Sửa</button>
          {!memberId && <button className="text-button text-button--danger" onClick={() => remove(person)}>Xóa</button>}
        </div>
      </article>)}</div>
    {editing && <Modal className="member-modal" title={editing === 'new' ? 'Thêm thành viên' : 'Chỉnh sửa thành viên'} onClose={() => { if (!action.busy) setEditing(null); }}>
      <form className="stack-form member-form" onSubmit={save}>
        <label className="member-form__name">Họ và tên<input required maxLength={100} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
        <label>Tuổi<input type="number" required min={1} max={120} value={form.age} onChange={(event) => setForm({ ...form, age: event.target.value })} /></label>
        <label>Mục tiêu năng lượng (kcal/ngày)<input type="number" min={1} max={10000} value={form.energyGoalKcal} onChange={(event) => setForm({ ...form, energyGoalKcal: event.target.value })} /></label>
        <ProfileOptions title="Bệnh lý đã biết" options={conditions} values={form.conditions} onChange={(values) => setForm({ ...form, conditions: values })} />
        {hasLegacyConditions(editing.conditions) && <p className="helper">Hồ sơ có bệnh lý thuộc danh mục cũ. Khi lưu, danh sách bệnh lý sẽ được thay bằng các lựa chọn ở trên.</p>}
        <ProfileOptions title="Dị ứng đã biết" options={allergies} values={form.allergies} onChange={(values) => setForm({ ...form, allergies: values })} />
        <ConsentField kind="store_health_profile" granted={permissions.data?.consents.store_health_profile === true} accepted={allowProfile} onChange={setAllowProfile} disabled={action.busy} required />
        {action.error && <p className="form-error" role="alert">{action.error}</p>}
        <div className="member-form__actions"><button className="button button--outline" type="button" disabled={action.busy} onClick={() => setEditing(null)}>Hủy</button><button className="button button--primary" disabled={action.busy}>{action.busy ? 'Đang lưu…' : 'Lưu thành viên'}</button></div>
      </form>
    </Modal>}
  </div>;
}
