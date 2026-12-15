import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useSession } from '../../hooks/sessionContext.js';
import { useAction } from '../../hooks/useAction.js';
import { service } from '../../services/nutriplan.js';
import Icon from '../../components/Icon.jsx';
import { FoodPhoto } from '../../components/FoodPhotography.jsx';
import SystemIntroduction from './SystemIntroduction.jsx';

export default function RegisterPage() {
  const [method, setMethod] = useState('email');
  const [contact, setContact] = useState('');
  const [householdName, setHouseholdName] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const { setSession } = useSession();
  const action = useAction();

  async function submit(event) {
    event.preventDefault();
    if (password !== confirmation) return action.setError('Mật khẩu nhập lại chưa khớp.');
    const result = await action.run(() => service.register({
      householdName: householdName.trim(), password,
      ...(method === 'email' ? { email: contact.trim() } : { phoneNumber: contact.trim() }),
      termsAccepted: accepted, policyVersion: '0.1',
    }));
    if (result) setSession(result);
  }

  return <div className="auth-page auth-page--photographic">
    <Link className="brand" to="/welcome"><span className="brand__mark"><Icon name="logo" size={22} /></span> NutriPlan</Link>
    <div className="auth-photo-layout">
      <div className="auth-photo"><FoodPhoto variant="family" loading="eager" /><div><span className="feature-kicker">CÙNG NHAU BẮT ĐẦU</span><h2>Mỗi bữa ăn,<br />một chút quan tâm.</h2><p>Tạo tài khoản để lưu và mở lại không gian gia đình của bạn.</p></div></div>
      <div className="auth-card">
        <span className="eyebrow">CHÀO MỪNG ĐẾN VỚI NUTRIPLAN</span>
        <h1>Đăng ký</h1><p>Chọn email hoặc số điện thoại để tạo tài khoản.</p>
        <fieldset className="auth-methods" disabled={action.busy}><legend>Đăng ký bằng</legend>
          {[['email', 'Email'], ['phone', 'Số điện thoại']].map(([value, label]) => <label key={value} className={method === value ? 'is-selected' : ''}>
            <input type="radio" name="register-method" value={value} checked={method === value} onChange={() => { setMethod(value); setContact(''); action.setError(''); }} />{label}
          </label>)}
        </fieldset>
        <form onSubmit={submit}>
          <label>Tên gia đình<input required maxLength={100} value={householdName} autoComplete="organization" onChange={(event) => setHouseholdName(event.target.value)} /></label>
          <label>{method === 'email' ? 'Email' : 'Số điện thoại'}<input key={method} type={method === 'email' ? 'email' : 'tel'} required maxLength={method === 'email' ? 255 : 30} autoComplete={method === 'email' ? 'email' : 'tel'} autoCapitalize="none" spellCheck={false} placeholder={method === 'phone' ? '0901234567 hoặc +84901234567' : 'ban@example.com'} value={contact} onChange={(event) => setContact(event.target.value)} /></label>
          <label>Mật khẩu<input type={showPassword ? 'text' : 'password'} required minLength={12} maxLength={128} autoComplete="new-password" aria-describedby="register-password-help" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
          <p className="helper" id="register-password-help">Mật khẩu từ 12 đến 128 ký tự.</p>
          <label>Nhập lại mật khẩu<input type={showPassword ? 'text' : 'password'} required minLength={12} maxLength={128} autoComplete="new-password" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} /></label>
          <label className="auth-checkbox"><input type="checkbox" checked={showPassword} onChange={(event) => setShowPassword(event.target.checked)} />Hiện mật khẩu</label>
          <label className="auth-checkbox"><input type="checkbox" required checked={accepted} onChange={(event) => setAccepted(event.target.checked)} /><span>Tôi đồng ý với <Link to="/dieu-khoan" target="_blank" rel="noopener noreferrer">điều khoản sử dụng và quyền riêng tư</Link>.</span></label>
          {action.error && <p className="form-error" role="alert">{action.error}</p>}
          <button className="button button--primary button--full" disabled={action.busy}>{action.busy ? 'Đang tạo tài khoản…' : 'Tạo tài khoản'}</button>
        </form>
        <p className="auth-switch">Đã có tài khoản? <Link to="/dang-nhap">Đăng nhập</Link></p>
      </div>
    </div>
    <SystemIntroduction />
  </div>;
}
