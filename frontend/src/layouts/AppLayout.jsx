import { useEffect } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { useSession } from '../hooks/sessionContext.js';
import { service } from '../services/nutriplan.js';
import Icon from '../components/Icon.jsx';
import BrandLink from '../components/BrandLogo.jsx';
import NavBar from './NavBar.jsx';

export default function AppLayout() {
  const { session, setSession } = useSession();
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo({ top: 0, behavior: 'instant' }); }, [pathname]);
  const initials = session?.name?.trim().split(/\s+/).slice(-2).map((part) => part[0]).join('').toUpperCase();
  async function logout() { await service.logout(); setSession(null); }

  return (
    <div className="layout fe03-shell">
      <a className="skip-link" href="#main-content">
        Chuyển đến nội dung chính
      </a>

      <header className="layout__header">
        <div className="layout__header-inner">
          <BrandLink to="/" />

          {pathname !== '/' && <NavBar />}

          <div className="layout__auth-actions header-user">
            <span className="layout__auth-divider" aria-hidden="true" />
            <span className="avatar avatar--small" aria-hidden="true">{initials}</span>
            <span className="header-user__name">{session?.name}</span>
            <button type="button" onClick={logout} className="text-button logout-button" aria-label="Đăng xuất"><Icon name="logout" /><span>Đăng xuất</span></button>
          </div>
        </div>
      </header>

      <main id="main-content" className="layout__main" tabIndex={-1}>
        <div className="route-surface" key={pathname}>
          {pathname !== '/' && <Link to="/" className="home-return"><Icon name="home" size={19} /> Về trang chủ</Link>}
          <Outlet />
        </div>
      </main>

      <footer className="layout__footer">
        <div className="layout__footer-columns">
          <div className="footer-col">
            <h2 className="footer-col__title">Tính năng</h2>
            <ul className="footer-col__list">
              <li>
                <Link to="/chup-bua-an" className="footer-col__link">
                  Tải ảnh bữa ăn
                </Link>
              </li>
              <li>
                <Link to="/thuc-don" className="footer-col__link">
                  Gợi ý thực đơn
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
                <Link to="/dieu-khoan" className="footer-col__link">Điều khoản sử dụng</Link>
              </li>
              <li>
                <Link to="/dieu-khoan" className="footer-col__link">Giới hạn tham khảo y khoa</Link>
              </li>
            </ul>
          </div>

          <div className="footer-col">
            <h2 className="footer-col__title">Tài khoản</h2>
            <ul className="footer-col__list">
              <li>
                <Link to="/gia-dinh" className="footer-col__link">
                  Quản lý thành viên
                </Link>
              </li>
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
            <Link to="/dieu-khoan" className="layout__legal-link">
              Chính sách quyền riêng tư
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
