import { useEffect } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { useSession } from '../hooks/sessionContext.js';
import { service } from '../services/nutriplan.js';
import Icon from '../components/Icon.jsx';

export default function AppLayout() {
  const { session, setSession } = useSession();
  const { pathname } = useLocation();
  const atHome = pathname === '/';
  useEffect(() => { window.scrollTo({ top: 0, behavior: 'instant' }); }, [pathname]);
  const initials = session?.name.trim().split(/\s+/).slice(-2).map((part) => part[0]).join('').toUpperCase();
  async function logout() { await service.logout(); setSession(null); }
  return <div className="app-shell app-shell--home-hub">
    <a className="skip-link" href="#main-content">Đến nội dung chính</a>
    <header className="app-header">
      <div className="app-header__inner">
        <Link className="brand" to="/" aria-label="NutriPlan · Trang chủ"><span className="brand__mark"><Icon name="logo" size={22} /></span> NutriPlan</Link>
        <div className="header-user">
          <span className="avatar avatar--small" aria-hidden="true">{initials}</span>
          <span>{session?.name}</span>
          <button type="button" onClick={logout} className="text-button logout-button" aria-label="Đăng xuất"><Icon name="logout" /><span>Đăng xuất</span></button>
        </div>
      </div>
    </header>
    <main id="main-content" className="layout__main">
      <div className="route-surface" key={pathname}>
        {!atHome && <Link to="/" className="home-return"><Icon name="home" size={19} /> Về trang chủ</Link>}
        <Outlet />
      </div>
      <footer className="app-footer"><span><Icon name="leaf" size={17} /> NutriPlan · Chăm chút từng bữa ăn</span></footer>
    </main>
  </div>;
}
