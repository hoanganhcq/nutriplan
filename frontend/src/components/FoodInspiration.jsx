import { useEffect, useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { FOOD_PHOTOS, FoodPhoto } from './FoodPhotography.jsx';
import { Modal } from './Feedback.jsx';
import Icon from './Icon.jsx';

const storageKey = 'nutriplan:inspiration-favorites';
const filters = [
  { id: 'all', label: 'Tất cả' },
  { id: 'family', label: 'Mâm cơm gia đình' },
  { id: 'rice', label: 'Cơm & rau củ' },
  { id: 'noodles', label: 'Mì & món nước' },
  { id: 'saved', label: 'Đã lưu' },
];

function loadFavorites() {
  try {
    const stored = JSON.parse(localStorage.getItem(storageKey) || '[]');
    return Array.isArray(stored) ? stored.filter((id) => FOOD_PHOTOS.some((photo) => photo.id === id)) : [];
  } catch { return []; }
}

function Bookmark({ saved }) {
  return <svg width="20" height="20" viewBox="0 0 24 24" fill={saved ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" aria-hidden="true"><path d="M6 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17l-6-4-6 4V4Z" /></svg>;
}

export default function FoodInspiration({ compact = false }) {
  const titleId = useId();
  const [filter, setFilter] = useState('all');
  const [favorites, setFavorites] = useState(loadFavorites);
  const [selected, setSelected] = useState(null);
  const [expanded, setExpanded] = useState(false);
  const [announcement, setAnnouncement] = useState('');
  useEffect(() => {
    try { localStorage.setItem(storageKey, JSON.stringify(favorites)); } catch { /* Browsing remains available when local storage is disabled. */ }
  }, [favorites]);

  function toggleFavorite(photo) {
    const saved = favorites.includes(photo.id);
    setFavorites((previous) => saved ? previous.filter((id) => id !== photo.id) : [...previous, photo.id]);
    setAnnouncement(saved ? `Đã bỏ lưu ${photo.title}.` : `Đã lưu ${photo.title} vào bộ sưu tập trên trình duyệt này.`);
  }
  const matching = FOOD_PHOTOS.filter((photo) => filter === 'all' || (filter === 'saved' ? favorites.includes(photo.id) : photo.category === filter));
  const visible = compact && !expanded ? matching.slice(0, 3) : matching;

  return <section className="inspiration" aria-labelledby={titleId}>
    <div className="section-head inspiration__heading"><div><span className="eyebrow">CẢM HỨNG TỪ NHỮNG BỮA ĂN QUEN</span><h2 id={titleId}>Hôm nay, thêm một chút sắc màu.</h2><p>Xem ảnh lớn và lưu những ý tưởng bạn thích cho bữa ăn của cả nhà.</p></div><span className="inspiration__count"><Icon name="leaf" size={18} />{FOOD_PHOTOS.length} góc bếp, nhiều cảm hứng</span></div>
    <div className="inspiration__filters" role="group" aria-label="Lọc ảnh cảm hứng">{filters.map(({ id, label }) => <button key={id} type="button" className={filter === id ? 'is-active' : ''} aria-pressed={filter === id} onClick={() => { setFilter(id); setExpanded(false); }}>{id === 'saved' && <Bookmark saved={false} />}{label}{id === 'saved' && <span>{favorites.length}</span>}</button>)}</div>
    <div className="inspiration__grid" key={filter}>{visible.map((photo, index) => <article className="inspiration-card" key={photo.id} style={{ '--card-delay': `${index * 55}ms` }}>
      <button type="button" className="inspiration-card__open" onClick={() => setSelected(photo)} aria-label={`Xem ảnh ${photo.title}`}><FoodPhoto variant={photo.id} /><span className="inspiration-card__zoom"><Icon name="plus" size={16} /> Xem ảnh</span></button>
      <button type="button" className={`inspiration-card__save${favorites.includes(photo.id) ? ' is-saved' : ''}`} aria-label={`${favorites.includes(photo.id) ? 'Bỏ lưu' : 'Lưu ảnh'} ${photo.title}`} aria-pressed={favorites.includes(photo.id)} onClick={() => toggleFavorite(photo)}><Bookmark saved={favorites.includes(photo.id)} /></button>
      <div className="inspiration-card__body"><span className="inspiration-card__category">{filters.find(({ id }) => id === photo.category)?.label}</span><h3><button type="button" onClick={() => setSelected(photo)}>{photo.title}</button></h3><p>{photo.description}</p></div>
    </article>)}</div>
    {matching.length === 0 && <div className="inspiration__empty"><Bookmark saved={false} /><h3>Bộ sưu tập đang chờ bạn</h3><p>Nhấn biểu tượng lưu trên ảnh yêu thích để dễ tìm lại ở đây.</p><button className="button button--outline" type="button" onClick={() => setFilter('all')}>Khám phá các ảnh</button></div>}
    {compact && matching.length > 3 && <button className="button button--outline inspiration__more" type="button" onClick={() => setExpanded(!expanded)} aria-expanded={expanded}>{expanded ? 'Thu gọn bộ ảnh' : `Xem thêm ${matching.length - 3} ảnh`}</button>}
    <span className="sr-only" role="status">{announcement}</span>
    {selected && <Modal title={selected.title} onClose={() => setSelected(null)}><div className="inspiration-detail"><FoodPhoto variant={selected.id} loading="eager" /><p>{selected.description}</p><p className="helper">Ảnh gợi cảm hứng cho bữa ăn. Món ăn và khẩu phần trong thực đơn được chọn riêng theo thông tin bạn nhập.</p><div className="inspiration-detail__actions"><button className="button button--outline" type="button" aria-pressed={favorites.includes(selected.id)} onClick={() => toggleFavorite(selected)}><Bookmark saved={favorites.includes(selected.id)} />{favorites.includes(selected.id) ? 'Đã lưu ảnh' : 'Lưu vào bộ sưu tập'}</button><Link className="button button--primary" to="/thuc-don" onClick={() => setSelected(null)}><Icon name="menu" size={18} /> Hôm nay ăn gì?</Link></div><small>Ảnh đã lưu được giữ trên trình duyệt này.</small></div></Modal>}
  </section>;
}
