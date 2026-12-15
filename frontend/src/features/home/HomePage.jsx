import { Link } from 'react-router-dom';
import { ResourceState } from '../../components/Feedback.jsx';
import Icon from '../../components/Icon.jsx';
import { FoodShowcase } from '../../components/FoodPhotography.jsx';
import FoodInspiration from '../../components/FoodInspiration.jsx';
import FamilyShowcase from '../../components/FamilyShowcase.jsx';
import { useResource } from '../../hooks/useResource.js';
import { service } from '../../services/nutriplan.js';
import { useSession } from '../../hooks/sessionContext.js';

export default function HomePage() {
  const { session } = useSession();
  const family = useResource(service.getFamily);
  const diary = useResource(service.getDiary);
  const dateLabel = new Intl.DateTimeFormat('vi-VN', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date());
  return <div className="page home-page">
    <div className="page-top"><div><span className="eyebrow">KHÔNG GIAN CỦA GIA ĐÌNH BẠN</span><h1>Chào {session?.name || 'bạn'}<span className="greeting-leaf" aria-hidden="true"><Icon name="leaf" size={30} /></span></h1><p>Cùng chăm sóc những bữa ăn hằng ngày, từng bước một.</p></div><span className="date-chip"><Icon name="sun" size={18} />{dateLabel}</span></div>
    <section className="home-feature">
      <div className="home-feature__copy">
        <span className="feature-kicker"><Icon name="leaf" size={16} /> CHUYỆN BỮA ĂN, CHUYỆN CẢ NHÀ</span>
        <h2>Thêm sắc màu.<br />Thêm gắn kết.</h2>
        <p>Một bữa cơm quen, một món mới yêu thích. Lưu lại những bữa ăn và cùng nhau tạo nên thói quen mỗi ngày.</p>
        <div className="home-feature__actions">
          <Link className="button button--light" to="/chup-bua-an"><Icon name="camera" size={18} /> Ghi lại bữa ăn</Link>
          <Link className="home-feature__link" to="/thuc-don">Gợi ý thực đơn</Link>
        </div>
        <span className="home-feature__note"><Icon name="family" size={18} /> Một không gian dành cho cả gia đình</span>
      </div>
      <FoodShowcase compact />
    </section>
    <section className="home-feature home-family-banner" aria-labelledby="family-banner-title">
      <div className="home-feature__copy">
        <span className="feature-kicker"><Icon name="family" size={18} /> CÙNG NHAU CHĂM SÓC</span>
        <h2 id="family-banner-title">Gia đình của bạn</h2>
        <p>Thêm thành viên và quản lý hồ sơ cả nhà. Chăm chút từng bữa ăn theo sức khỏe, dị ứng và sở thích của mỗi người.</p>
        <Link className="button button--primary home-family-entry" to="/gia-dinh"><Icon name="family" size={20} /> Quản lý gia đình</Link>
        <span className="home-feature__note"><Icon name="leaf" size={18} /> Quan tâm từ những điều nhỏ mỗi ngày</span>
      </div>
      <FamilyShowcase />
    </section>
    <div className="home-summary-grid">
    <section className="panel home-family-members" aria-labelledby="home-family-title">
      <div className="section-head">
        <div><h2 id="home-family-title">Thành viên gia đình</h2><p className="helper">{family.loading || family.error ? '—' : family.data?.length ?? 0} thành viên</p></div>
        <Link className="text-link" to="/gia-dinh">Quản lý</Link>
      </div>
      <ResourceState loading={family.loading} error={family.error} empty={family.data?.length === 0} onRetry={family.refresh} />
      <div className="family-preview home-summary-list" role="region" aria-label="Danh sách thành viên gia đình" tabIndex={0}>{family.data?.map((person) =>
        <Link to={`/gia-dinh/${person.id}`} className="person-mini" key={person.id}>
          <span className="avatar" style={{ background: person.color }}>{person.avatar}</span>
          <span><b>{person.name}</b><small>{person.relation}</small></span>
        </Link>,
      )}</div>
    </section>
    <section className="panel home-diary-panel" aria-labelledby="home-diary-title">
      <div className="section-head">
        <div><span className="eyebrow">NHỮNG GHI NHẬN GẦN ĐÂY</span><h2 id="home-diary-title">Nhật ký bữa ăn</h2><p className="helper">{diary.loading || diary.error ? '—' : diary.data?.length ?? 0} bữa ăn đã ghi nhận</p></div>
        <Link className="text-link" to="/nhat-ky">Xem tất cả</Link>
      </div>
      <ResourceState loading={diary.loading} error={diary.error} empty={diary.data?.length === 0} onRetry={diary.refresh} />
      <div className="recent-list home-summary-list" role="region" aria-label="Danh sách nhật ký bữa ăn" tabIndex={0}>{diary.data?.map((entry) =>
        <Link to={`/chup-bua-an?draft=${entry.id}`} className="recent-item" key={entry.id}>
          <span className="food-emoji"><Icon name={entry.icon} size={24} /></span>
          <span><b>{entry.name}</b><small>{entry.meal} · {entry.date}</small></span>
        </Link>,
      )}</div>
    </section>
    </div>
    <FoodInspiration />
  </div>;
}
