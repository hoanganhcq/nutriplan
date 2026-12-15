import { Link } from 'react-router-dom';
import Icon from '../../components/Icon.jsx';
import { FoodPhoto, FoodShowcase } from '../../components/FoodPhotography.jsx';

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
          <Link className="button button--primary" to="/dang-ky"><Icon name="family" size={20} /> Đăng ký tài khoản</Link>
          <Link className="button button--outline" to="/dang-nhap">Đăng nhập</Link>
          <a className="button button--quiet" href="#how">Cách NutriPlan hoạt động</a>
        </div>
        <div className="landing__values"><span><Icon name="camera" size={18} /> Ghi lại dễ dàng</span><span><Icon name="menu" size={18} /> Linh hoạt mỗi ngày</span><span><Icon name="lock" size={18} /> Bạn làm chủ dữ liệu</span></div>
      </div>
      <div className="landing__photography"><FoodShowcase /><div className="landing__photo-note"><span><Icon name="leaf" size={22} /></span><div><b>Niềm vui từ những điều giản dị</b><small>Một bữa ăn ngon. Một khoảnh khắc bên nhau.</small></div></div></div>
    </main>
    <section id="how" className="landing__how">
      <div className="section-head"><div><span className="eyebrow">ĐƠN GIẢN ĐỂ BẮT ĐẦU</span><h2>Bữa ăn của nhà mình, trong một không gian.</h2></div></div>
      <div className="landing__feature-grid">
        <article><FoodPhoto variant="colorful" /><div><Icon name="camera" size={24} /><h3>Chụp và xác nhận</h3><p>Tải ảnh bữa ăn, chỉnh tên món và khẩu phần trước khi lưu.</p></div></article>
        <article><FoodPhoto variant="family" /><div><Icon name="diary" size={24} /><h3>Nhật ký gia đình</h3><p>Tra cứu các bữa ăn đã ghi lại theo ngày và thành viên.</p></div></article>
        <article><FoodPhoto variant="noodles" /><div><Icon name="menu" size={24} /><h3>Thực đơn linh hoạt</h3><p>Đổi món, khóa món yêu thích và tạo gợi ý mới.</p></div></article>
      </div>
    </section>
    <footer className="landing__footer"><span>NutriPlan · Chăm chút từng bữa ăn</span><Link to="/dang-ky">Đăng ký tài khoản</Link></footer>
  </div>;
}
