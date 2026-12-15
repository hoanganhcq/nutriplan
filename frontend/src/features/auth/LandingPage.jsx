import { Link } from 'react-router-dom';
import Icon from '../../components/Icon.jsx';
import { FoodShowcase } from '../../components/FoodPhotography.jsx';
import SystemIntroduction from './SystemIntroduction.jsx';

export default function LandingPage() {
  return <div className="landing landing--photographic">
    <header className="landing__header">
      <Link className="brand" to="/welcome"><span className="brand__mark"><Icon name="logo" size={22} /></span> NutriPlan</Link>
      <nav className="auth-entry-actions" aria-label="Tài khoản"><Link className="button button--quiet" to="/dang-nhap">Đăng nhập</Link><Link className="button button--primary" to="/dang-ky">Đăng ký</Link></nav>
    </header>
    <main className="landing__main">
      <div className="landing__copy">
        <span className="feature-kicker"><Icon name="leaf" size={18} /> MỖI NGÀY, MỘT CHÚT QUAN TÂM</span>
        <h1>Chăm sóc bữa ăn,<br /><em>gắn kết cả nhà.</em></h1>
        <p>Ghi lại bữa ăn, xem gợi ý thực đơn và theo dõi thói quen ăn uống của từng thành viên trong một không gian dễ dùng.</p>
        <div className="landing__actions">
          <a className="button button--quiet" href="#how">Cách NutriPlan hoạt động</a>
        </div>
        <div className="landing__values"><span><Icon name="camera" size={18} /> Ghi lại dễ dàng</span><span><Icon name="menu" size={18} /> Linh hoạt mỗi ngày</span><span><Icon name="lock" size={18} /> Bạn làm chủ dữ liệu</span></div>
      </div>
      <div className="landing__photography"><FoodShowcase /><div className="landing__photo-note"><span><Icon name="leaf" size={22} /></span><div><b>Niềm vui từ những điều giản dị</b><small>Một bữa ăn ngon. Một khoảnh khắc bên nhau.</small></div></div></div>
    </main>
    <SystemIntroduction />
    <footer className="landing__footer"><span>NutriPlan · Chăm chút từng bữa ăn</span></footer>
  </div>;
}
