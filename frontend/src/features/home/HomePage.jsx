import { Link } from 'react-router-dom';
import { ResourceState } from '../../components/Feedback.jsx';
import Icon from '../../components/Icon.jsx';
import { FoodPhoto, FoodShowcase } from '../../components/FoodPhotography.jsx';
import FoodInspiration from '../../components/FoodInspiration.jsx';
import { useResource } from '../../hooks/useResource.js';
import { service } from '../../services/nutriplan.js';
import { useSession } from '../../hooks/sessionContext.js';

const features = [
  { to: '/chup-bua-an', icon: 'camera', title: 'Chụp bữa ăn', description: 'Lưu lại bữa ăn bằng ảnh, kiểm tra món và khẩu phần.', featured: true },
  { to: '/thuc-don', icon: 'menu', title: 'Thực đơn', description: 'Chọn món và chuẩn bị cho bữa ăn tiếp theo.' },
  { to: '/nhat-ky', icon: 'diary', title: 'Nhật ký bữa ăn', description: 'Xem lại những bữa ăn của gia đình.' },
  { to: '/gia-dinh', icon: 'family', title: 'Gia đình', description: 'Thêm và chăm sóc hồ sơ từng thành viên.' },
  { to: '/cai-dat', icon: 'settings', title: 'Cài đặt & quyền riêng tư', description: 'Quản lý sự đồng ý và dữ liệu của gia đình.' },
];

export default function HomePage() {
  const { session } = useSession();
  const family = useResource(service.getFamily);
  const diary = useResource(service.getDiary);
  const dateLabel = new Intl.DateTimeFormat('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date());
  return <div className="page home-page">
    <div className="page-top"><div><span className="eyebrow">KHÔNG GIAN CỦA GIA ĐÌNH BẠN</span><h1>Chào {session?.name || 'bạn'}<span className="greeting-leaf" aria-hidden="true"><Icon name="leaf" size={30} /></span></h1><p>Cùng chăm sóc những bữa ăn hằng ngày, từng bước một.</p></div><span className="date-chip"><Icon name="sun" size={18} />{dateLabel}</span></div>
    <section className="home-hub" aria-labelledby="home-hub-title">
      <div className="section-head"><div><h2 id="home-hub-title">Bạn muốn làm gì hôm nay?</h2><p>Chọn một tiện ích để bắt đầu.</p></div></div>
      <div className="home-hub__grid">{features.map(({ to, icon, title, description, featured }) =>
        <Link key={to} to={to} aria-label={title} className={`home-tool${featured ? ' home-tool--featured' : ''}`}>
          {featured && <FoodPhoto variant="colorful" alt="" loading="eager" />}
          <span className="home-tool__icon"><Icon name={icon} size={24} /></span>
          <div className="home-tool__copy"><h3>{title}</h3><p>{description}</p></div>
          {featured && <span className="home-tool__start">Ghi lại bữa ăn của bạn</span>}
        </Link>,
      )}</div>
    </section>
    <section className="home-feature">
      <div className="home-feature__copy"><span className="feature-kicker"><Icon name="leaf" size={16} /> CHUYỆN BỮA ĂN, CHUYỆN CẢ NHÀ</span><h2>Thêm sắc màu.<br />Thêm gắn kết.</h2><p>Một bữa cơm quen, một món mới yêu thích. Lưu lại những bữa ăn và cùng nhau tạo nên thói quen mỗi ngày.</p><div className="home-feature__actions"><Link className="button button--light" to="/chup-bua-an"><Icon name="camera" size={18} /> Ghi lại bữa ăn</Link><Link className="home-feature__link" to="/thuc-don">Khám phá thực đơn</Link></div><span className="home-feature__note"><Icon name="family" size={18} /> Một không gian dành cho cả gia đình</span></div>
      <FoodShowcase compact />
    </section>
    <div className="home-overview" aria-label="Tổng quan gia đình">
      <Link to="/gia-dinh"><span className="overview-icon"><Icon name="family" size={23} /></span><span><b>{family.loading || family.error ? '—' : family.data?.length ?? 0}</b><small>Thành viên trong gia đình</small></span><Icon name="plus" size={18} /></Link>
      <Link to="/nhat-ky"><span className="overview-icon overview-icon--warm"><Icon name="diary" size={23} /></span><span><b>{diary.loading || diary.error ? '—' : diary.data?.length ?? 0}</b><small>Bữa ăn đã ghi nhận</small></span><Icon name="menu" size={18} /></Link>
      <Link to="/thuc-don/hom-nay"><span className="overview-icon"><Icon name="plate" size={23} /></span><span><b>Hôm nay ăn gì?</b><small>Gợi ý một bữa cho người ăn cùng</small></span><Icon name="sparkles" size={18} /></Link>
    </div>
    <div className="section-grid"><section className="panel"><div className="section-head"><div><span className="eyebrow">CÙNG NHAU CHĂM SÓC</span><h2>Gia đình của bạn</h2></div><Link className="text-link" to="/gia-dinh">Quản lý</Link></div><ResourceState loading={family.loading} error={family.error} empty={family.data?.length === 0} onRetry={family.refresh} /><div className="family-preview">{family.data?.map((person) => <Link to={`/gia-dinh/${person.id}`} className="person-mini" key={person.id}><span className="avatar" style={{ background: person.color }}>{person.avatar}</span><span><b>{person.name}</b><small>{person.relation}</small></span></Link>)}</div></section>
    <section className="panel"><div className="section-head"><div><span className="eyebrow">NHỮNG GHI NHẬN GẦN ĐÂY</span><h2>Nhật ký bữa ăn</h2></div><Link className="text-link" to="/nhat-ky">Xem tất cả</Link></div><ResourceState loading={diary.loading} error={diary.error} empty={diary.data?.length === 0} onRetry={diary.refresh} /><div className="recent-list">{diary.data?.slice(0, 3).map((entry) => <Link to={`/chup-bua-an?draft=${entry.id}`} className="recent-item" key={entry.id}><span className="food-emoji"><Icon name={entry.icon} size={24} /></span><span><b>{entry.name}</b><small>{entry.meal} · {entry.date}</small></span></Link>)}</div></section></div>
    <FoodInspiration />
  </div>;
}
