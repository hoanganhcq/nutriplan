import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Input, Notice } from '../../components';
import { useSession } from '../../hooks/sessionContext.js';
import { useAction } from '../../hooks/useAction.js';
import { service } from '../../services/nutriplan.js';
import './auth.css';

export default function LoginPage() {
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fieldError, setFieldError] = useState({});
  const { setSession } = useSession();
  const action = useAction();

  async function handleSubmit(event) {
    event.preventDefault();
    const nextErrors = {};
    if (!identifier.trim()) nextErrors.identifier = 'Vui lòng nhập email hoặc số điện thoại.';
    if (!password) nextErrors.password = 'Vui lòng nhập mật khẩu.';
    setFieldError(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    const result = await action.run(() =>
      service.login({ identifier: identifier.trim(), password }),
    );
    if (result) setSession(result);
  }

  return (
    <div className="auth-page">
      <section className="auth-shell" aria-labelledby="login-heading">
        <header className="auth-shell__header">
          <Link to="/welcome" className="auth-shell__title" style={{ textDecoration: 'none' }}>
            NutriPlan · Đăng nhập
          </Link>
        </header>

        <div className="auth-shell__body">
          <div className="auth-shell__intro">
            <h1 id="login-heading" className="auth-shell__heading">
              Đăng nhập tài khoản
            </h1>
            <p className="auth-shell__subtitle">
              Xem lại nhật ký bữa ăn và hồ sơ dinh dưỡng của gia đình bạn.
            </p>
          </div>

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            <Input
              label="Email hoặc số điện thoại"
              name="identifier"
              type="text"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              placeholder="ten@email.com hoặc 09xxxxxxxx"
              value={identifier}
              onChange={(e) => {
                setIdentifier(e.target.value);
                setFieldError((prev) => ({ ...prev, identifier: undefined }));
              }}
              error={fieldError.identifier}
              required
            />

            <Input
              label="Mật khẩu"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              placeholder="Nhập mật khẩu"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                setFieldError((prev) => ({ ...prev, password: undefined }));
              }}
              error={fieldError.password}
              required
              action={
                <button
                  type="button"
                  className="input-action"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                  aria-pressed={showPassword}
                >
                  {showPassword ? 'Ẩn' : 'Hiện'}
                </button>
              }
            />

            {action.error && (
              <Notice tone="error" title="Đăng nhập không thành công">
                {action.error}
              </Notice>
            )}

            <Button type="submit" variant="primary" size="lg" fullWidth disabled={action.busy}>
              {action.busy ? 'Đang đăng nhập…' : 'Đăng nhập'}
            </Button>
          </form>

          <hr className="auth-divider" />

          <div className="auth-switch">
            <span>Chưa có tài khoản?</span>
            <Link to="/dang-ky" className="auth-switch__link">
              Đăng ký ngay
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
