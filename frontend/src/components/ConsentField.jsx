import { Link } from 'react-router-dom';
import { consentDetails } from '../services/consent.js';

export default function ConsentField({ kind, granted, accepted, onChange, disabled = false, required = false }) {
  const details = consentDetails[kind];
  return <div className="context-consent">
    <p>{details.description}</p>
    {granted
      ? <p className="context-consent__granted">Bạn đã cấp quyền: {details.label}.</p>
      : <label><input type="checkbox" checked={accepted} onChange={event => onChange(event.target.checked)} disabled={disabled} required={required} /><span>{details.label}</span></label>}
    <small>Bạn có thể xem và thu hồi quyền trong <Link to="/cai-dat">Cài đặt & quyền riêng tư</Link>.</small>
  </div>;
}
