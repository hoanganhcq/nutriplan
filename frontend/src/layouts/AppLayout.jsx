import { Link, Outlet } from 'react-router-dom';
import { Button } from '../components';
import { useSession } from '../hooks/sessionContext.js';
import NavBar from './NavBar.jsx';

function NutriPlanLogo() {
  return (
    <svg
      className="layout__brand-svg"
      width="46"
      height="46"
      viewBox="0 0 64 64"
      fill="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="np-apple-outer" x1="8" y1="16" x2="56" y2="54" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#654918" />
          <stop offset="48%" stopColor="#B84B14" />
          <stop offset="100%" stopColor="#E65C14" />
        </linearGradient>
        <linearGradient id="np-apple-inner" x1="14" y1="22" x2="52" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#F06A14" />
          <stop offset="55%" stopColor="#F99B32" />
          <stop offset="100%" stopColor="#FDE3A7" />
        </linearGradient>
        <linearGradient id="np-leaf-left" x1="18" y1="4" x2="32" y2="18" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#468B1E" />
          <stop offset="100%" stopColor="#74B72E" />
        </linearGradient>
        <linearGradient id="np-leaf-right" x1="32" y1="16" x2="46" y2="4" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#5CA226" />
          <stop offset="100%" stopColor="#8CC63F" />
        </linearGradient>
      </defs>

      <path
        d="M31.5 16.5C29.5 9.5 23.5 5 17 5.5C18.5 12 24 16.5 31.5 16.5Z"
        fill="url(#np-leaf-left)"
      />
      <path
        d="M32.5 16.5C34.5 9.5 40.5 4.5 47.5 5C46 11.8 40 16.5 32.5 16.5Z"
        fill="url(#np-leaf-right)"
      />
      <path
        d="M32 19.5V14"
        stroke="#4D7E21"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path
        d="M32 58C29.2 58 26.8 56.6 23.8 54C14.8 46.2 8 37.8 8 27.5C8 19.6 14 14.5 21 14.5C25.6 14.5 29.4 16.8 32 19.8C34.6 16.8 38.4 14.5 43 14.5C50 14.5 56 19.6 56 27.5C56 37.8 49.2 46.2 40.2 54C37.2 56.6 34.8 58 32 58Z"
        fill="url(#np-apple-outer)"
      />
      <path
        d="M32 53.2C29.8 53.2 27.9 52 25.5 49.9C17.9 43.3 12.6 36.4 12.6 27.8C12.6 22.3 16.7 18.8 21.5 18.8C25.5 18.8 29.1 21 32 24.4C34.9 21 38.5 18.8 42.5 18.8C47.3 18.8 51.4 22.3 51.4 27.8C51.4 36.4 46.1 43.3 38.5 49.9C36.1 52 34.2 53.2 32 53.2Z"
        fill="url(#np-apple-inner)"
      />
      <circle cx="32" cy="31" r="4.6" fill="#FFFFFF" />
      <path
        d="M22.2 47.6C22.8 41.2 26.6 37.4 32 37.4C37.4 37.4 41.2 41.2 41.8 47.6C38.7 50.6 35.4 53.2 32 53.2C28.6 53.2 25.3 50.6 22.2 47.6Z"
        fill="#FFFFFF"
      />
    </svg>
  );
}

export default function AppLayout() {
  const { session, logout } = useSession();

  return (
    <div className="layout">
      <a className="skip-link" href="#main-content">
        Chuyển đến nội dung chính
      </a>

      <header className="layout__header">
        <div className="layout__header-inner">
          <Link to="/" className="layout__brand" aria-label="NutriPlan — Ăn lành mạnh - Sống an vui">
            <NutriPlanLogo />
            <span className="layout__brand-text">
              <span className="layout__brand-name">
                <span className="layout__brand-nutri">Nutri</span>
                <span className="layout__brand-plan">Plan</span>
              </span>
              <span className="layout__brand-tagline">Ăn lành mạnh - Sống an vui</span>
            </span>
          </Link>

          <NavBar />

          <div className="layout__auth-actions">
            <span className="layout__auth-divider" aria-hidden="true" />
            {session ? (
              <>
                <span className="layout__user-chip" title={session.name || 'Gia đình'}>
                  {session.name || 'Gia đình'}
                </span>
                <Button to="/cai-dat" variant="tertiary" className="layout__btn-login">
                  Cài đặt
                </Button>
                <Button type="button" variant="secondary" className="btn--pill layout__btn-login" onClick={logout}>
                  Đăng xuất
                </Button>
              </>
            ) : (
              <>
                <Button to="/dang-nhap" variant="tertiary" className="layout__btn-login">
                  Đăng nhập
                </Button>
                <Button to="/dang-ky" variant="primary" className="btn--pill layout__btn-register">
                  Đăng ký
                </Button>
              </>
            )}
          </div>
        </div>
      </header>

      <main id="main-content" className="layout__main" tabIndex={-1}>
        <Outlet />
      </main>

      <footer className="layout__footer">
        <div className="layout__footer-columns">
          <div className="footer-col">
            <h2 className="footer-col__title">Tính năng</h2>
            <ul className="footer-col__list">
              <li>
                <Link to="/chup-bua-an" className="footer-col__link">
                  Chụp bữa ăn
                </Link>
              </li>
              <li>
                <Link to="/thuc-don" className="footer-col__link">
                  Thực đơn theo ngày
                </Link>
              </li>
              <li>
                <Link to="/thuc-don/hom-nay" className="footer-col__link">
                  Hôm nay ăn gì?
                </Link>
              </li>
              <li>
                <Link to="/nhat-ky" className="footer-col__link">
                  Nhật ký bữa ăn
                </Link>
              </li>
              <li>
                <Link to="/gia-dinh" className="footer-col__link">
                  Hồ sơ gia đình
                </Link>
              </li>
            </ul>
          </div>

          <div className="footer-col">
            <h2 className="footer-col__title">Hỗ trợ & An toàn</h2>
            <ul className="footer-col__list">
              <li>
                <a href="/#cach-hoat-dong" className="footer-col__link">
                  Hướng dẫn 3 bước
                </a>
              </li>
              <li>
                <a href="/#cau-hoi-thuong-gap" className="footer-col__link">
                  Câu hỏi thường gặp
                </a>
              </li>
              <li>
                <a href="/#luu-y-an-toan" className="footer-col__link">
                  Giới hạn tham khảo y khoa
                </a>
              </li>
              <li>
                <Link to="/dieu-khoan" className="footer-col__link">
                  Điều khoản & Quyền riêng tư
                </Link>
              </li>
            </ul>
          </div>

          <div className="footer-col">
            <h2 className="footer-col__title">Tài khoản</h2>
            <ul className="footer-col__list">
              <li>
                <Link to="/cai-dat" className="footer-col__link">
                  Cài đặt quyền riêng tư
                </Link>
              </li>
              <li>
                <Link to="/gia-dinh" className="footer-col__link">
                  Quản lý thành viên
                </Link>
              </li>
              {!session && (
                <>
                  <li>
                    <Link to="/dang-ky" className="footer-col__link">
                      Tạo tài khoản mới
                    </Link>
                  </li>
                  <li>
                    <Link to="/dang-nhap" className="footer-col__link">
                      Đăng nhập
                    </Link>
                  </li>
                </>
              )}
            </ul>
          </div>
        </div>

        <div className="layout__legal-band">
          <p>© 2026 NutriPlan. Công cụ tham khảo dinh dưỡng gia đình, không thay thế bác sĩ.</p>
          <div className="layout__legal-links">
            <span>Tiếng Việt (VN)</span>
            <Link to="/dieu-khoan" className="layout__legal-link">
              Điều khoản sử dụng
            </Link>
            <Link to="/cai-dat" className="layout__legal-link">
              Chính sách quyền riêng tư
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
