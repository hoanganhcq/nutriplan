import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Input, Notice } from '../../components';
import { ApiError } from '../../services/apiClient.js';
import { authApi } from '../../services/authApi.js';
import './auth.css';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validateRegister(form) {
  const next = {};
  if (!form.fullName.trim()) {
    next.fullName = 'Hãy nhập họ và tên.';
  } else if (form.fullName.trim().length < 2) {
    next.fullName = 'Họ và tên cần ít nhất 2 ký tự.';
  }

  if (!form.email.trim()) {
    next.email = 'Hãy nhập email.';
  } else if (!EMAIL_RE.test(form.email.trim())) {
    next.email = 'Email chưa đúng định dạng (ví dụ: ten@email.com).';
  }

  if (!form.password) {
    next.password = 'Hãy nhập mật khẩu.';
  } else if (form.password.length < 8) {
    next.password = 'Mật khẩu cần ít nhất 8 ký tự.';
  }

  if (!form.confirmPassword) {
    next.confirmPassword = 'Hãy nhập lại mật khẩu.';
  } else if (form.confirmPassword !== form.password) {
    next.confirmPassword = 'Hai lần nhập mật khẩu chưa giống nhau.';
  }

  if (!form.consentAccepted) {
    next.consentAccepted = 'Cần tích chọn đồng ý điều khoản và quyền riêng tư để tiếp tục.';
  }

  return next;
}

export default function RegisterPage() {
  const [form, setForm] = useState({
    fullName: '',
    email: '',
    password: '',
    confirmPassword: '',
    consentAccepted: false,
  });
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [registeredUser, setRegisteredUser] = useState(null);

  const updateField = (field) => (value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setErrors((prev) => ({ ...prev, [field]: undefined }));
    setSubmitError('');
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError('');
    setRegisteredUser(null);

    const validationErrors = validateRegister(form);
    setErrors(validationErrors);
    if (Object.keys(validationErrors).length > 0) return;

    setSubmitting(true);
    try {
      const result = await authApi.register({
        fullName: form.fullName,
        email: form.email,
        password: form.password,
        consentAccepted: form.consentAccepted,
      });
      setRegisteredUser(result.user);
    } catch (err) {
      if (err instanceof ApiError && err.details?.email?.[0]) {
        setErrors((prev) => ({ ...prev, email: err.details.email[0] }));
      }
      setSubmitError(
        err instanceof ApiError ? err.message : 'Chưa tạo được tài khoản. Hãy thử lại sau.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <section className="auth-shell" aria-labelledby="register-heading">
        <header className="auth-shell__header">
          <p className="auth-shell__title">Đăng ký</p>
        </header>

        <div className="auth-shell__body">
          <div className="auth-shell__intro">
            <h1 id="register-heading" className="auth-shell__heading">
              Tạo tài khoản NutriPlan
            </h1>
            <p className="auth-shell__subtitle">
              Lưu hồ sơ ăn uống của từng thành viên và xem gợi ý thực đơn 3 ngày.
            </p>
          </div>

          {registeredUser ? (
            <Notice
              tone="success"
              title="Đã tạo tài khoản"
              actions={
                <Button to="/gia-dinh" variant="primary">
                  Tạo hồ sơ gia đình
                </Button>
              }
            >
              Tài khoản của {registeredUser.full_name} ({registeredUser.email}) đã sẵn sàng.
            </Notice>
          ) : (
            <form className="auth-form" onSubmit={handleSubmit} noValidate>
              <Input
                label="Họ và tên"
                name="fullName"
                type="text"
                autoComplete="name"
                placeholder="Nguyễn Thị Hoa"
                value={form.fullName}
                onChange={(e) => updateField('fullName')(e.target.value)}
                error={errors.fullName}
                required
              />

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
                autoComplete="new-password"
                placeholder="Ít nhất 8 ký tự"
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

              <Input
                label="Nhập lại mật khẩu"
                name="confirmPassword"
                type={showConfirm ? 'text' : 'password'}
                autoComplete="new-password"
                placeholder="Nhập lại mật khẩu ở trên"
                value={form.confirmPassword}
                onChange={(e) => updateField('confirmPassword')(e.target.value)}
                error={errors.confirmPassword}
                required
                action={
                  <button
                    type="button"
                    className="input-action"
                    onClick={() => setShowConfirm((v) => !v)}
                    aria-label={showConfirm ? 'Ẩn mật khẩu nhập lại' : 'Hiện mật khẩu nhập lại'}
                    aria-pressed={showConfirm}
                  >
                    {showConfirm ? 'Ẩn' : 'Hiện'}
                  </button>
                }
              />

              <div className="field">
                <label
                  className={`auth-consent${errors.consentAccepted ? ' auth-consent--error' : ''}`}
                >
                  <input
                    type="checkbox"
                    className="auth-consent__checkbox"
                    checked={form.consentAccepted}
                    onChange={(e) => updateField('consentAccepted')(e.target.checked)}
                    aria-invalid={errors.consentAccepted ? 'true' : undefined}
                  />
                  <span className="auth-consent__text">
                    Tôi đồng ý với <strong>Điều khoản sử dụng</strong> và{' '}
                    <strong>Chính sách quyền riêng tư</strong>. Thông tin sức khỏe và ảnh bữa ăn
                    chỉ được lưu khi tôi đồng ý.
                  </span>
                </label>
                {errors.consentAccepted && (
                  <p className="field__error" role="alert">
                    {errors.consentAccepted}
                  </p>
                )}
              </div>

              {submitError && (
                <Notice tone="error" title="Không tạo được tài khoản">
                  {submitError}
                </Notice>
              )}

              <Button type="submit" variant="primary" size="lg" fullWidth disabled={submitting}>
                {submitting ? 'Đang xử lý…' : 'Tạo tài khoản'}
              </Button>
            </form>
          )}

          <hr className="auth-divider" />

          <div className="auth-switch">
            <span>Đã có tài khoản?</span>
            <Link to="/login" className="auth-switch__link">
              Đăng nhập
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
