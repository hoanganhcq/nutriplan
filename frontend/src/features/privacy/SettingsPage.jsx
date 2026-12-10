import { Notice, ResourceState } from '../../components/Feedback.jsx';
import { useResource } from '../../hooks/useResource.js';
import { useAction } from '../../hooks/useAction.js';
import { service } from '../../services/nutriplan.js';
import { Link } from 'react-router-dom';
import { consentDetails } from '../../services/consent.js';

const consentLocations = {
  store_health_profile: { to: '/gia-dinh', label: 'Xin quyền khi thêm hoặc chỉnh sửa thành viên' },
  send_image_to_ai_provider: { to: '/chup-bua-an', label: 'Xin quyền khi nhận diện ảnh bằng dịch vụ bên ngoài' },
  llm_explanation: { to: '/chup-bua-an', label: 'Xin quyền khi yêu cầu giải thích có dùng LLM' },
};

export default function SettingsPage() {
  const settings = useResource(service.getSettings);
  const action = useAction();
  async function change(key, granted) {
    const result = await action.run(() => service.updateSettings({ [key]: granted }), 'Đã lưu quyền riêng tư.');
    if (result) settings.setData(result);
  }
  return <div className="page">
    <div className="page-top"><div><h1>Cài đặt & quyền riêng tư</h1><p>Quản lý quyền sử dụng dữ liệu của hộ gia đình.</p></div></div>
    <Notice message={action.notice} onClose={() => action.setNotice('')} />
    <ResourceState loading={settings.loading} error={settings.error} onRetry={settings.refresh} />
    {action.error && <p className="form-error" role="alert">{action.error}</p>}
    {settings.data && <section className="panel local-meal-section">
      <h2>Quyền sử dụng dữ liệu</h2>
      <p>NutriPlan xin quyền ngay tại thao tác cần sử dụng dữ liệu. Bạn có thể xem và thu hồi các quyền đã cấp tại đây.</p>
      {Object.entries(consentDetails).map(([key, details]) => <div className="setting-row" key={key}>
        <div><strong>{details.label}</strong><p>{details.description}</p><p><Link to={consentLocations[key].to}>{consentLocations[key].label}</Link></p></div>
        <div className="privacy-status"><small>{settings.data.consents[key] ? 'Đã cấp quyền' : 'Chưa cấp quyền'}</small>
          {settings.data.consents[key] && <button className="text-button text-button--danger" disabled={action.busy} onClick={() => change(key, false)} aria-label={`Thu hồi quyền: ${details.label}`}>Thu hồi quyền</button>}
        </div>
      </div>)}
      <p className="helper">Thu hồi quyền không tự xóa dữ liệu đã lưu. Bạn có thể xóa hồ sơ hoặc bữa ăn trong mục tương ứng.</p>
      <label className="setting-row"><span>Chia sẻ thống kê sử dụng</span><input type="checkbox" checked={Boolean(settings.data.consents.usage_analytics)} disabled={action.busy} onChange={event => change('usage_analytics', event.target.checked)} /></label>
    </section>}
  </div>;
}
