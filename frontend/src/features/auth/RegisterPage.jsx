import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Input, Notice } from '../../components';
import { useSession } from '../../hooks/sessionContext.js';
import { useAction } from '../../hooks/useAction.js';
import { service } from '../../services/nutriplan.js';
import './auth.css';

export default function RegisterPage() {
  const [method, setMethod] = useState('email');
  const [contact, setContact] = useState('');
  const [householdName, setHouseholdName] = useState('');
  const [password, setPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [errors, setErrors] = useState({});
  const { setSession } = useSession();
  const action = useAction();

  async function handleSubmit(event) {
    event.preventDefault();
    const next = {};
    if (!householdName.trim()) next.householdName = 'Hãy nhập tên gia đình.';
    if (!contact.trim()) {
      next.contact = method === 'email' ? 'Hãy nhập email.' : 'Hãy nhập số điện thoại.';
    }
    if (!password || password.length < 8) {
      next.password = 'Mật khẩu cần ít nhất 8 ký tự.';
    }
    if (confirmation !== password) {
      next.confirmation = 'Mật khẩu nhập lại chưa khớp.';
    }
    if (!accepted) {
      next.accepted = 'Cần đồng ý điều khoản và quyền riêng tư để tiếp tục.';
    }
    setErrors(next);
    if (Object.keys(next).length > 0) return;

    const result = await action.run(() =>
      service.register({
        householdName: householdName.trim(),
        password,
        ...(method === 'email' ? { email: contact.trim() } : { phoneNumber: contact.trim() }),
        termsAccepted: accepted,
        policyVersion: '0.1',
      }),
    );
    if (result) setSession(result);
  }

  return (
    <div className="auth-page">
      <section className="auth-shell" aria-labelledby="register-heading">
        <header className="auth-shell__header">
          <Link to="/welcome" className="auth-shell__title" style={{ textDecoration: 'none' }}>
            NutriPlan · Đăng ký
          </Link>
        </header>

        <div className="auth-shell__body">
          <div className="auth-shell__intro">
            <h1 id="register-heading" className="auth-shell__heading">
              Tạo tài khoản NutriPlan
            </h1>
            <p className="auth-shell__subtitle">
              Lưu hồ sơ sức khỏe gia đình và theo dõi dinh dưỡng mỗi ngày.
            </p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            <div className="auth-row-between" style={{ gap: '8px' }}>
              <Button
                type="button"
                variant={method === 'email' ? 'primary' : 'secondary'}
                onClick={() => setMethod('email')}
              >
                Dùng Email
              </Button>
              <Button
                type="button"
                variant={method === 'phone' ? 'primary' : 'secondary'}
                onClick={() => setMethod('phone')}
              >
                Dùng Số điện thoại
              </Button>
            </div>

            <Input
              label="Tên gia đình"
              name="householdName"
              type="text"
              placeholder="VD: Gia đình Minh Anh"
              value={householdName}
              onChange={(e) => {
                setHouseholdName(e.target.value);
                setErrors((p) => ({ ...p, householdName: undefined }));
              }}
              error={errors.householdName}
              required
            />

            <Input
              label={method === 'email' ? 'Email' : 'Số điện thoại'}
              name="contact"
              type={method === 'email' ? 'email' : 'tel'}
              autoComplete={method === 'email' ? 'email' : 'tel'}
              placeholder={method === 'email' ? 'ten@email.com' : '0912345678'}
              value={contact}
              onChange={(e) => {
                setContact(e.target.value);
                setErrors((p) => ({ ...p, contact: undefined }));
              }}
              error={errors.contact}
              required
            />

            <Input
              label="Mật khẩu"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Ít nhất 8 ký tự"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                setErrors((p) => ({ ...p, password: undefined }));
              }}
              error={errors.password}
              required
              action={
                <button
                  type="button"
                  className="input-action"
                  onClick={() => setShowPassword((v) => !v)}
                >
                  {showPassword ? 'Ẩn' : 'Hiện'}
                </button>
              }
            />

            <Input
              label="Nhập lại mật khẩu"
              name="confirmation"
              type={showPassword ? 'text' : 'password'}
              autoComplete="new-password"
              placeholder="Nhập lại mật khẩu ở trên"
              value={confirmation}
              onChange={(e) => {
                setConfirmation(e.target.value);
                setErrors((p) => ({ ...p, confirmation: undefined }));
              }}
              error={errors.confirmation}
              required
            />

            <div className="field">
              <label className={`auth-consent${errors.accepted ? ' auth-consent--error' : ''}`}>
                <input
                  type="checkbox"
                  className="auth-consent__checkbox"
                  checked={accepted}
                  onChange={(e) => {
                    setAccepted(e.target.checked);
                    setErrors((p) => ({ ...p, accepted: undefined }));
                  }}
                />
                <span className="auth-consent__text">
                  Tôi đồng ý với <Link to="/dieu-khoan">điều khoản sử dụng và quyền riêng tư</Link>.
                </span>
              </label>
              {errors.accepted && (
                <p className="field__error" role="alert">
                  {errors.accepted}
                </p>
              )}
            </div>

            {action.error && (
              <Notice tone="error" title="Không tạo được tài khoản">
                {action.error}
              </Notice>
            )}

            <Button type="submit" variant="primary" size="lg" fullWidth disabled={action.busy}>
              {action.busy ? 'Đang tạo tài khoản…' : 'Đăng ký'}
            </Button>
          </form>

          <hr className="auth-divider" />

          <div className="auth-switch">
            <span>Đã có tài khoản?</span>
            <Link to="/dang-nhap" className="auth-switch__link">
              Đăng nhập
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
