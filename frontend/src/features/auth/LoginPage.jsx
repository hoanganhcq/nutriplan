import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useSession } from '../../hooks/sessionContext.js';
import { useAction } from '../../hooks/useAction.js';
import { service } from '../../services/nutriplan.js';
import Icon from '../../components/Icon.jsx';
import { FoodPhoto } from '../../components/FoodPhotography.jsx';
import SystemIntroduction from './SystemIntroduction.jsx';

export default function LoginPage() {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const { setSession } = useSession();
  const action = useAction();
  async function submit(event) {
    event.preventDefault();
    if (!identifier.trim()) return action.setError('Vui lòng nhập email hoặc số điện thoại.');
    const result = await action.run(() => service.login({ identifier, password }));
    if (result) setSession(result);
  }
  return <div className="auth-page auth-page--photographic">
    <Link className="brand" to="/welcome"><span className="brand__mark"><Icon name="logo" size={22} /></span> NutriPlan</Link>
    <div className="auth-photo-layout">
    <div className="auth-photo"><FoodPhoto variant="family" loading="eager" /><div><span className="feature-kicker">BỮA CƠM LÀ NƠI TRỞ VỀ</span><h2>Một chút quan tâm.<br />Mỗi ngày, cho cả nhà.</h2><p>Bắt đầu câu chuyện bữa ăn của gia đình bạn.</p></div></div>
    <div className="auth-card">
      <span className="eyebrow">CHÀO MỪNG ĐẾN VỚI NUTRIPLAN</span>
      <h1>Đăng nhập</h1>
      <p>Chào mừng bạn trở lại với không gian gia đình.</p>
      <form onSubmit={submit}>
        <label>Email hoặc số điện thoại<input required maxLength={255} autoComplete="username" autoCapitalize="none" spellCheck={false} value={identifier} onChange={(event) => setIdentifier(event.target.value)} /></label>
        <label>Mật khẩu<input type={showPassword ? 'text' : 'password'} required maxLength={128} autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} /></label>
        <label className="auth-checkbox"><input type="checkbox" checked={showPassword} onChange={(event) => setShowPassword(event.target.checked)} />Hiện mật khẩu</label>
        {action.error && <p className="form-error" role="alert">{action.error}</p>}
        <button className="button button--primary button--full" disabled={action.busy}>{action.busy ? 'Đang đăng nhập…' : 'Đăng nhập'}</button>
      </form>
      <p className="auth-switch">Chưa có tài khoản? <Link to="/dang-ky">Đăng ký ngay</Link></p>
      <p className="auth-photo-tip"><Icon name="lock" size={17} /> Quyền sử dụng dữ liệu được hỏi ngay khi bạn sử dụng từng tính năng.</p>
    </div>
    </div>
    <SystemIntroduction />
  </div>;
}
