import { Button, Notice } from '../../components';

/**
 * Khối xin đồng ý lưu thông tin sức khỏe (HEALTH_PROFILE).
 * consent.granted: null = chưa trả lời | true = đã đồng ý | false = đã từ chối
 * Không bao giờ tick/đồng ý sẵn.
 */
export default function ConsentBlock({ consent, busy, error, highlight, onGrant, onDecline, onRevoke }) {
  const { granted } = consent;

  return (
    <section
      className={`consent${highlight ? ' consent--highlight' : ''}`}
      aria-labelledby="consent-title"
      id="consent-block"
    >
      <div className="consent__head">
        <h3 id="consent-title" className="consent__title">
          Cho phép lưu mục tiêu và hạn chế ăn uống?
        </h3>
        {granted === true && (
          <span className="consent__pill consent__pill--on">Đang cho phép</span>
        )}
        {granted === false && (
          <span className="consent__pill consent__pill--off">Chưa cho phép</span>
        )}
      </div>

      <p className="consent__text">
        Mục tiêu, hạn chế ăn uống và dị ứng giúp NutriPlan nhận xét bữa cơm sát với thể trạng từng
        người hơn. Phần này do gia đình tự chọn, chỉ tài khoản của bạn xem được và có thể tắt bất cứ
        lúc nào.
      </p>

      {granted === null && (
        <div className="consent__actions">
          <Button type="button" className="btn--pill" onClick={onGrant} disabled={busy}>
            Đồng ý lưu
          </Button>
          <Button type="button" variant="secondary" className="btn--pill" onClick={onDecline} disabled={busy}>
            Để sau
          </Button>
        </div>
      )}

      {granted === true && (
        <div className="consent__actions">
          <span className="consent__state consent__state--on">
            Đã bật quyền lưu thông tin sức khỏe cho hồ sơ này.
          </span>
          <Button type="button" variant="secondary" className="btn--pill" onClick={onRevoke} disabled={busy}>
            Tắt quyền lưu
          </Button>
        </div>
      )}

      {granted === false && (
        <>
          <Notice tone="warning" title="Chưa bật lưu thông tin sức khỏe">
            Các mục tiêu, hạn chế và dị ứng sẽ tạm khóa. Bạn vẫn có thể lưu tên gọi và món thường
            thích để dùng bình thường.
          </Notice>
          <div className="consent__actions">
            <Button type="button" className="btn--pill" onClick={onGrant} disabled={busy}>
              Đồng ý lưu
            </Button>
          </div>
        </>
      )}

      {busy && (
        <p className="field__hint" role="status">
          Đang cập nhật lựa chọn…
        </p>
      )}
      {error && (
        <p className="field__error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
