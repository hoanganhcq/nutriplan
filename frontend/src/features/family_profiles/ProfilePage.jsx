import { useCallback, useEffect, useRef, useState } from 'react';
import { Button, Card, ChipGroup, Input, Notice } from '../../components';
import { ApiError } from '../../services/apiClient.js';
import { profileApi, USE_MOCK } from '../../services/profileApi.js';
import ConsentBlock from './ConsentBlock.jsx';
import {
  ALLERGEN_OPTIONS,
  ENABLE_ALLERGENS,
  GOAL_OPTIONS,
  PREFERENCE_OPTIONS,
  RESTRICTION_OPTIONS,
} from './profile.options.js';
import { CONSENT_PURPOSE, DISPLAY_NAME_MAX, POLICY_VERSION } from './profile.types.js';
import { mapServerDetails, validateProfileForm } from './profile.validation.js';
import './profile.css';

const EMPTY_FORM = { display_name: '', preferences: [], goals: [], restrictions: [], allergens: [] };
const FORM_FIELDS = Object.keys(EMPTY_FORM);
const NO_CONSENT = { granted: null, recordedAt: null };

const toForm = (p) => ({
  display_name: p.display_name ?? '',
  preferences: p.preferences ?? [],
  goals: p.goals ?? [],
  restrictions: p.restrictions ?? [],
  allergens: p.allergens ?? [],
});

const labelMap = (options) => new Map(options.map((o) => [o.value, o.label]));
const PREF_LABELS = labelMap(PREFERENCE_OPTIONS);
const GOAL_LABELS = labelMap(GOAL_OPTIONS);
const RESTRICTION_LABELS = labelMap(RESTRICTION_OPTIONS);
const ALLERGEN_LABELS = labelMap(ALLERGEN_OPTIONS);

/** Câu báo lỗi dễ hiểu, ngắn gọn cho người dùng. */
function friendlyMessage(e) {
  if (!(e instanceof ApiError)) return 'Có trục trặc nhỏ xảy ra. Bạn thử lại giúp nhé.';
  switch (e.code) {
    case 'NETWORK_ERROR':
      return 'Không kết nối được máy chủ. Bạn kiểm tra lại mạng rồi thử lại nhé.';
    case 'SERVICE_UNAVAILABLE':
      return 'Hệ thống đang bận một chút. Bạn đợi vài phút rồi thử lại.';
    case 'RATE_LIMITED':
      return 'Bạn bấm hơi nhanh. Đợi một lát rồi thử lại nhé.';
    case 'PROFILE_NOT_FOUND':
      return 'Không tìm thấy hồ sơ này.';
    case 'SESSION_REQUIRED':
    case 'SESSION_EXPIRED':
      return 'Phiên làm việc đã hết hạn. Bạn tải lại hoặc thử lưu lại nhé.';
    default:
      return e.message || 'Chưa lưu được lúc này. Bạn thử lại giúp nhé.';
  }
}

export default function ProfilePage() {
  const [status, setStatus] = useState('loading'); // loading | error | ready
  const [loadError, setLoadError] = useState('');
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [consent, setConsent] = useState(NO_CONSENT);
  const [consentBusy, setConsentBusy] = useState(false);
  const [consentError, setConsentError] = useState('');
  const [consentHighlight, setConsentHighlight] = useState(false);
  const formRef = useRef(null);

  const load = useCallback(async () => {
    setStatus('loading');
    setLoadError('');
    try {
      const { session } = await profileApi.ensureSession();
      const list = await profileApi.listProfiles();
      const current = list.find((p) => p.id === session.active_profile_id) ?? list[0] ?? null;
      let nextConsent = NO_CONSENT;
      if (current) {
        const records = await profileApi.listConsents(current.id);
        const rec = records.find((r) => r.purpose === CONSENT_PURPOSE.HEALTH_PROFILE);
        if (rec) nextConsent = { granted: rec.granted, recordedAt: rec.recorded_at };
      }
      setProfile(current);
      setForm(current ? toForm(current) : EMPTY_FORM);
      setConsent(nextConsent);
      setErrors({});
      setFormError('');
      setStatus('ready');
    } catch (e) {
      setLoadError(friendlyMessage(e));
      setStatus('error');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const setField = (field) => (value) => {
    setForm((f) => ({ ...f, [field]: value }));
    setErrors((er) => ({ ...er, [field]: undefined }));
    setSaved(false);
  };

  const healthGranted = consent.granted === true;

  // ---------- Consent ----------
  const changeConsent = async (granted) => {
    setConsentError('');
    setConsentHighlight(false);
    if (!profile) {
      setConsent({ granted, recordedAt: null });
      return;
    }
    setConsentBusy(true);
    try {
      const rec = await profileApi.putConsent(profile.id, CONSENT_PURPOSE.HEALTH_PROFILE, {
        granted,
        policy_version: POLICY_VERSION,
      });
      setConsent({ granted: rec.granted, recordedAt: rec.recorded_at });
    } catch (e) {
      setConsentError(`${friendlyMessage(e)} Lựa chọn của bạn chưa được ghi nhận.`);
    } finally {
      setConsentBusy(false);
    }
  };

  // ---------- Lưu ----------
  const handleSave = async (event) => {
    event.preventDefault();
    setSaved(false);
    setFormError('');

    const clientErrors = validateProfileForm(form);
    setErrors(clientErrors);
    if (Object.keys(clientErrors).length > 0) {
      requestAnimationFrame(() => {
        const invalidEl = formRef.current?.querySelector('[aria-invalid="true"]');
        invalidEl?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        invalidEl?.focus({ preventScroll: true });
      });
      return;
    }

    setSaving(true);
    let current = profile;
    try {
      const name = form.display_name.trim();

      if (!current) {
        current = await profileApi.createProfile({ display_name: name, preferences: form.preferences });
        setProfile(current);
        await profileApi.selectProfile(current.id).catch(() => {});
        if (consent.granted !== null) {
          const rec = await profileApi.putConsent(current.id, CONSENT_PURPOSE.HEALTH_PROFILE, {
            granted: consent.granted,
            policy_version: POLICY_VERSION,
          });
          setConsent({ granted: rec.granted, recordedAt: rec.recorded_at });
        }
      }

      const patch = { display_name: name, preferences: form.preferences };
      if (healthGranted) {
        patch.goals = form.goals;
        patch.restrictions = form.restrictions;
        if (ENABLE_ALLERGENS) patch.allergens = form.allergens;
      }
      const updated = await profileApi.updateProfile(current.id, patch);

      setProfile(updated);
      setForm(toForm(updated));
      setSaved(true);
    } catch (e) {
      if (e instanceof ApiError && e.code === 'VALIDATION_ERROR') {
        const mapped = mapServerDetails(e.details, FORM_FIELDS);
        setErrors(mapped);
        setFormError(mapped._form || 'Bạn kiểm tra lại các mục đang báo đỏ nhé.');
      } else if (e instanceof ApiError && e.code === 'CONSENT_REQUIRED') {
        setConsent({ granted: null, recordedAt: null });
        setConsentHighlight(true);
        setFormError('Cần bấm “Đồng ý lưu” ở phần thông tin sức khỏe trước. Các mục bạn đã chọn vẫn giữ nguyên.');
        document.getElementById('consent-block')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      } else if (e instanceof ApiError && e.code === 'PROFILE_ACCESS_DENIED') {
        setFormError('Hồ sơ này không thuộc phiên hiện tại. Đang tải lại hồ sơ của bạn…');
        load();
      } else {
        setFormError(friendlyMessage(e));
      }
    } finally {
      setSaving(false);
    }
  };

  const handleCancel = () => {
    setForm(profile ? toForm(profile) : EMPTY_FORM);
    setErrors({});
    setFormError('');
    setSaved(false);
  };

  // ---------- Hiển thị ----------
  if (status === 'loading') {
    return (
      <div className="profile-page">
        <ProfileBanner isNew={false} />
        <div className="profile-layout">
          <Card className="profile-card">
            <div className="profile__skeleton" role="status" aria-live="polite">
              <span className="sr-only">Đang tải hồ sơ…</span>
              <div className="skeleton skeleton--label" />
              <div className="skeleton skeleton--input" />
              <div className="skeleton skeleton--label" />
              <div className="skeleton skeleton--chips" />
              <div className="skeleton skeleton--label" />
              <div className="skeleton skeleton--chips" />
            </div>
          </Card>
        </div>
      </div>
    );
  }

  if (status === 'error') {
    return (
      <div className="profile-page">
        <ProfileBanner isNew={false} />
        <Notice
          tone="error"
          title="Chưa tải được hồ sơ"
          actions={
            <Button className="btn--pill" onClick={load}>
              Thử lại
            </Button>
          }
        >
          {loadError}
        </Notice>
      </div>
    );
  }

  const isNew = !profile;
  const trimmedName = form.display_name.trim();

  return (
    <div className="profile-page">
      <ProfileBanner isNew={isNew} />

      {USE_MOCK && (
        <p className="profile__mock" data-testid="mock-badge">
          Đang chạy chế độ xem thử: dữ liệu lưu ngay trên trình duyệt của bạn.
        </p>
      )}

      {isNew && (
        <Notice tone="info" title="Chưa có hồ sơ nào" data-testid="empty-state">
          Nhập tên gọi quen thuộc trong nhà (như Bà ngoại, Ông Thanh) để bắt đầu. Các mục chọn bên
          dưới đều không bắt buộc.
        </Notice>
      )}

      <div className="profile-layout">
        <Card className="profile-card">
          <form className="profile__form" onSubmit={handleSave} noValidate ref={formRef}>
            <section className="profile-group" aria-labelledby="profile-basic-title">
              <div className="profile-group__head">
                <h2 id="profile-basic-title" className="profile-group__title">
                  Thông tin cơ bản và sở thích
                </h2>
                <p className="profile-group__desc">
                  Giúp NutriPlan gọi đúng tên và ưu tiên những món quen miệng với người trong nhà.
                </p>
              </div>

              <div className="profile__name-field">
                <Input
                  label="Tên gọi trong nhà *"
                  placeholder="Ví dụ: Bà ngoại, Ông Thanh, Bố…"
                  value={form.display_name}
                  onChange={(e) => setField('display_name')(e.target.value)}
                  error={errors.display_name}
                  autoComplete="off"
                  required
                />
                <p className="field__hint profile__counter">
                  {[...form.display_name].length}/{DISPLAY_NAME_MAX} ký tự
                </p>
              </div>

              <ChipGroup
                label="Món thường thích"
                hint="Chọn vài kiểu món quen miệng, không bắt buộc."
                options={PREFERENCE_OPTIONS}
                value={form.preferences}
                onChange={setField('preferences')}
                error={errors.preferences}
              />
            </section>

            <hr className="profile-divider" />

            <fieldset className="profile__health">
              <legend className="profile-group__title">Mục tiêu, hạn chế và lưu ý sức khỏe</legend>

              <ConsentBlock
                consent={consent}
                busy={consentBusy}
                error={consentError}
                highlight={consentHighlight}
                onGrant={() => changeConsent(true)}
                onDecline={() => changeConsent(false)}
                onRevoke={() => changeConsent(false)}
              />

              {!healthGranted && (
                <p className="profile__locked-hint" data-testid="locked-hint">
                  Bấm “Đồng ý lưu” ở trên để mở chọn mục tiêu, hạn chế ăn uống và dị ứng.
                </p>
              )}

              <div className={`profile__health-fields${!healthGranted ? ' profile__health-fields--locked' : ''}`}>
                <ChipGroup
                  label="Mục tiêu ăn uống"
                  hint="Chọn điều gia đình đang muốn hướng tới, không bắt buộc."
                  options={GOAL_OPTIONS}
                  value={form.goals}
                  onChange={setField('goals')}
                  disabled={!healthGranted}
                  error={errors.goals}
                />

                <ChipGroup
                  label="Hạn chế cần nhớ"
                  hint="Chỉ ghi nhận theo nhu cầu gia đình chọn, ứng dụng không tự đặt chế độ kiêng."
                  options={RESTRICTION_OPTIONS}
                  value={form.restrictions}
                  onChange={setField('restrictions')}
                  disabled={!healthGranted}
                  error={errors.restrictions}
                />

                {ENABLE_ALLERGENS && (
                  <ChipGroup
                    label="Dị ứng hoặc món cần tránh"
                    hint="Chọn thực phẩm dễ gây dị ứng hoặc không ăn được."
                    options={ALLERGEN_OPTIONS}
                    value={form.allergens}
                    onChange={setField('allergens')}
                    disabled={!healthGranted}
                    error={errors.allergens}
                  />
                )}
              </div>
            </fieldset>

            <p className="profile__disclaimer">
              NutriPlan chỉ hỗ trợ tham khảo cho bữa cơm hằng ngày, không thay thế lời khuyên của bác sĩ.
            </p>

            {formError && (
              <Notice tone={consentHighlight ? 'warning' : 'error'} data-testid="form-error">
                {formError}
              </Notice>
            )}
            {saved && (
              <Notice tone="success" data-testid="saved-notice">
                Đã lưu thay đổi cho hồ sơ này.
              </Notice>
            )}

            <div className="profile__actions">
              <Button type="button" variant="secondary" className="btn--pill" onClick={handleCancel} disabled={saving}>
                Đặt lại
              </Button>
              <Button type="submit" size="lg" className="btn--pill profile__save-btn" disabled={saving}>
                {saving ? 'Đang lưu…' : 'Lưu hồ sơ'}
              </Button>
            </div>
          </form>
        </Card>

        {/* Tóm tắt trực tiếp bên phải giúp người nhà kiểm tra nhanh trước khi lưu */}
        <aside className="profile-summary" aria-label="Xem nhanh hồ sơ đang chọn">
          <div className="profile-summary__card">
            <div className="profile-summary__top">
              <span className="profile-summary__kicker">Xem nhanh hồ sơ</span>
              <h2 className="profile-summary__name">
                {trimmedName || 'Chưa nhập tên thành viên'}
              </h2>
              <p className="profile-summary__status">
                {healthGranted
                  ? 'Đã bật lưu mục tiêu và hạn chế ăn uống'
                  : 'Chưa bật lưu thông tin sức khỏe'}
              </p>
            </div>

            <div className="profile-summary__section">
              <h3 className="profile-summary__label">Sở thích</h3>
              <SummaryTags values={form.preferences} labels={PREF_LABELS} emptyText="Chưa chọn sở thích" />
            </div>

            <div className="profile-summary__section">
              <h3 className="profile-summary__label">Mục tiêu</h3>
              <SummaryTags
                values={healthGranted ? form.goals : []}
                labels={GOAL_LABELS}
                emptyText={healthGranted ? 'Chưa chọn mục tiêu' : 'Đang khóa cho tới khi đồng ý'}
              />
            </div>

            <div className="profile-summary__section">
              <h3 className="profile-summary__label">Hạn chế cần nhớ</h3>
              <SummaryTags
                values={healthGranted ? form.restrictions : []}
                labels={RESTRICTION_LABELS}
                emptyText={healthGranted ? 'Chưa chọn hạn chế' : 'Đang khóa cho tới khi đồng ý'}
              />
            </div>

            {ENABLE_ALLERGENS && (
              <div className="profile-summary__section">
                <h3 className="profile-summary__label">Dị ứng cần tránh</h3>
                <SummaryTags
                  values={healthGranted ? form.allergens : []}
                  labels={ALLERGEN_LABELS}
                  emptyText={healthGranted ? 'Không ghi nhận dị ứng' : 'Đang khóa cho tới khi đồng ý'}
                />
              </div>
            )}

            <div className="profile-summary__foot">
              <Button to="/chup-bua-an" variant="secondary" fullWidth className="btn--pill">
                Kiểm tra bữa cơm ngay
              </Button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}

function SummaryTags({ values, labels, emptyText }) {
  if (!values.length) {
    return <p className="profile-summary__empty">{emptyText}</p>;
  }
  return (
    <ul className="profile-summary__tags">
      {values.map((val) => (
        <li key={val} className="profile-summary__tag">
          {labels.get(val) ?? val}
        </li>
      ))}
    </ul>
  );
}

function ProfileBanner({ isNew }) {
  return (
    <header className="profile-banner">
      <div className="profile-banner__inner">
        <h1 className="profile-banner__title">
          {isNew ? 'Tạo hồ sơ thành viên' : 'Hồ sơ ăn uống gia đình'}
        </h1>
        <p className="profile-banner__subtitle">
          {isNew
            ? 'Điền vài thói quen ăn uống để NutriPlan gợi ý món hợp hơn cho từng người trong nhà.'
            : 'Cập nhật mục tiêu, hạn chế và sở thích bất cứ lúc nào, mọi nhận xét món ăn sẽ tự điều chỉnh theo.'}
        </p>
      </div>
    </header>
  );
}
