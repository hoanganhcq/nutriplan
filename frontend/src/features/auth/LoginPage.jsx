import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Input, Notice } from '../../components';
import { ApiError } from '../../services/apiClient.js';
import { authApi } from '../../services/authApi.js';
import './auth.css';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateLogin(form) {
  const next = {};
  if (!form.email.trim()) {
    next.email = 'Hãy nhập email.';
  } else if (!EMAIL_RE.test(form.email.trim())) {
    next.email = 'Email chưa đúng định dạng (ví dụ: ten@email.com).';
  }

  if (!form.password) {
    next.password = 'Hãy nhập mật khẩu.';
  }
  return next;
}

export default function LoginPage() {
  const [form, setForm] = useState({ email: '', password: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [showResetForm, setShowResetForm] = useState(false);
  const [resetEmail, setResetEmail] = useState('');
  const [resetSent, setResetSent] = useState(false);
  const [resetError, setResetError] = useState('');
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [loggedInUser, setLoggedInUser] = useState(null);

  const updateField = (field) => (value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => ({ ...prev, [field]: undefined }));
    setSubmitError('');
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError('');
    setLoggedInUser(null);

    const validationErrors = validateLogin(form);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    setSubmitting(true);
    try {
      const result = await authApi.login({
        email: form.email,
        password: form.password,
      });
      setLoggedInUser(result.user);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError ? err.message : 'Chưa đăng nhập được. Hãy thử lại sau.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetRequest = (event) => {
    event.preventDefault();
    setResetError('');
    const target = resetEmail.trim();
    if (!target || !EMAIL_RE.test(target)) {
      setResetError('Hãy nhập đúng địa chỉ email đã đăng ký.');
      return;
    }
    setResetSent(true);
  };

  return (
    <div className="auth-page">
      <section className="auth-shell" aria-labelledby="login-heading">
        <header className="auth-shell__header">
          <p className="auth-shell__title">Đăng nhập</p>
        </header>

        <div className="auth-shell__body">
          <div className="auth-shell__intro">
            <h1 id="login-heading" className="auth-shell__heading">
              Đăng nhập tài khoản
            </h1>
            <p className="auth-shell__subtitle">
              Xem lại nhật ký bữa ăn và hồ sơ dinh dưỡng của gia đình.
            </p>
          </div>

          {loggedInUser ? (
            <Notice
              tone="success"
              title="Đăng nhập thành công"
              actions={
                <Button to="/chup-bua-an" variant="primary">
                  Tải ảnh bữa ăn
                </Button>
              }
            >
              Đã đăng nhập với tài khoản {loggedInUser.full_name} ({loggedInUser.email}).
            </Notice>
          ) : (
            <form className="auth-form" onSubmit={handleSubmit} noValidate>
              <Input
                label="Email"
                name="email"
                type="email"
                autoComplete="email"
                placeholder="ten@email.com"
                value={form.email}
                onChange={(e) => updateField('email')(e.target.value)}
                error={errors.email}
                required
              />

              <Input
                label="Mật khẩu"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder="Nhập mật khẩu"
                value={form.password}
                onChange={(e) => updateField('password')(e.target.value)}
                error={errors.password}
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

              <div className="auth-row-between">
                <button
                  type="button"
                  className="auth-text-btn"
                  onClick={() => {
                    setShowResetForm((v) => !v);
                    setResetSent(false);
                    setResetError('');
                    if (!resetEmail && form.email) setResetEmail(form.email);
                  }}
                  aria-expanded={showResetForm}
                >
                  Quên mật khẩu?
                </button>
              </div>

              {submitError && (
                <Notice tone="error" title="Đăng nhập không thành công">
                  {submitError}
                </Notice>
              )}

              <Button type="submit" variant="primary" size="lg" fullWidth disabled={submitting}>
                {submitting ? 'Đang đăng nhập…' : 'Đăng nhập'}
              </Button>
            </form>
          )}

          {showResetForm && !loggedInUser && (
            <div className="auth-reset-box">
              {resetSent ? (
                <Notice tone="success" title="Đã ghi nhận yêu cầu">
                  Nếu email <strong>{resetEmail.trim()}</strong> đã đăng ký, hướng dẫn đặt lại mật
                  khẩu sẽ được gửi vào hộp thư của bạn trong vài phút.
                </Notice>
              ) : (
                <form className="auth-form" onSubmit={handleResetRequest} noValidate>
                  <Input
                    label="Email nhận liên kết đặt lại mật khẩu"
                    name="resetEmail"
                    type="email"
                    placeholder="ten@email.com"
                    value={resetEmail}
                    onChange={(e) => {
                      setResetEmail(e.target.value);
                      setResetError('');
                    }}
                    error={resetError}
                  />
                  <Button type="submit" variant="secondary" fullWidth>
                    Gửi hướng dẫn đặt lại mật khẩu
                  </Button>
                </form>
              )}
            </div>
          )}

          <hr className="auth-divider" />

          <div className="auth-switch">
            <span>Chưa có tài khoản?</span>
            <Link to="/register" className="auth-switch__link">
              Tạo tài khoản
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
