import { Link } from 'react-router-dom';
import { consentDetails } from '../services/consent.js';
import Icon from './Icon.jsx';

export default function ConsentField({ kind, granted, accepted, onChange, disabled = false, required = false, compact = false }) {
  const details = consentDetails[kind];
  if (compact && kind === 'send_image_to_ai_provider') return <div className="context-consent context-consent--compact">
    <div className="context-consent__heading"><Icon name="lock" size={16} /><strong>Quyền gửi ảnh</strong>
      {granted && <span className="context-consent__badge"><Icon name="check" size={13} />Đã cho phép</span>}
    </div>
    <p>Ảnh sẽ được gửi đến dịch vụ nhận diện bên ngoài khi bạn bắt đầu nhận diện.</p>
    {!granted && <label><input type="checkbox" checked={accepted} onChange={event => onChange(event.target.checked)} disabled={disabled} required={required} /><span>{details.label}</span></label>}
    <small>Xem hoặc thu hồi quyền tại <Link to="/cai-dat">Cài đặt & quyền riêng tư</Link>.</small>
  </div>;
  return <div className="context-consent">
    <p>{details.description}</p>
    {granted
      ? <p className="context-consent__granted">Bạn đã cấp quyền: {details.label}.</p>
      : <label><input type="checkbox" checked={accepted} onChange={event => onChange(event.target.checked)} disabled={disabled} required={required} /><span>{details.label}</span></label>}
    <small>Bạn có thể xem và thu hồi quyền trong <Link to="/cai-dat">Cài đặt & quyền riêng tư</Link>.</small>
  </div>;
}
