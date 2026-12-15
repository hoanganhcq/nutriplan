import { useEffect, useState } from 'react';
import { Button, Card, Notice, SuitabilityBadge } from '../../components';
import { profileApi } from '../../services/profileApi.js';
import heroMealImg from '../../assets/hero-meal.jpg';
import baTrungMealImg from '../../assets/ba-trung-meal.jpg';
import ongThanhMealImg from '../../assets/ong-thanh-meal.jpg';
import './diary.css';

const STORAGE_KEY = 'nutriplan.diary.entries.v1';

const PERIOD_FILTERS = [
  { id: 'all', label: 'Tất cả' },
  { id: 'breakfast', label: 'Bữa sáng' },
  { id: 'lunch', label: 'Bữa trưa' },
  { id: 'dinner', label: 'Bữa tối' },
];

const INITIAL_ENTRIES = [
  {
    id: 'meal-today-lunch',
    dateGroup: 'Hôm nay',
    timeLabel: '12:15',
    period: 'lunch',
    periodLabel: 'Bữa trưa',
    memberName: 'Bà Trung',
    image: heroMealImg,
    imageAlt: 'Mâm cơm gia đình gồm canh rau nấu tôm, rau củ luộc, cá kho tộ và cơm trắng',
    dishes: ['Canh rau nấu tôm', 'Rau cải và cà rốt luộc', 'Cá kho tộ', 'Cơm trắng'],
    suitability: 'warn',
    suitabilityLabel: 'Ăn vừa phải',
    nutrition: { kcal: 575, protein: 43, sodium: 1290 },
    note: 'Canh rau và rau luộc rất hợp, riêng cá kho nên ăn phần thịt và hạn chế chan nước kho.',
  },
  {
    id: 'meal-yesterday-dinner',
    dateGroup: 'Hôm qua',
    timeLabel: '18:30',
    period: 'dinner',
    periodLabel: 'Bữa tối',
    memberName: 'Bà Trung',
    image: baTrungMealImg,
    imageAlt: 'Bát canh chua tôm giá đỗ đậu bắp trên bàn gỗ sáng',
    dishes: ['Canh chua tôm giá đỗ', 'Đậu phụ luộc', 'Cơm trắng (nửa bát lưng)'],
    suitability: 'good',
    suitabilityLabel: 'Phù hợp',
    nutrition: { kcal: 390, protein: 25, sodium: 410 },
    note: 'Bữa tối vị thanh, nhiều rau mềm, lượng muối thấp và nhẹ bụng trước khi ngủ.',
  },
  {
    id: 'meal-yesterday-lunch',
    dateGroup: 'Hôm qua',
    timeLabel: '12:05',
    period: 'lunch',
    periodLabel: 'Bữa trưa',
    memberName: 'Ông Thanh',
    image: ongThanhMealImg,
    imageAlt: 'Đĩa cơm tấm sườn nướng kèm dưa leo và cà chua',
    dishes: ['Cơm tấm sườn bì', 'Dưa leo, cà chua', 'Nước mắm pha nhạt'],
    suitability: 'warn',
    suitabilityLabel: 'Ăn vừa phải',
    nutrition: { kcal: 610, protein: 31, sodium: 890 },
    note: 'Nên ăn nửa phần cơm tấm, tăng thêm rau luộc và ít chan nước mắm ngọt.',
  },
];

function formatViNumber(value) {
  return value.toLocaleString('vi-VN');
}

function loadEntries() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return INITIAL_ENTRIES;
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : INITIAL_ENTRIES;
  } catch {
    return INITIAL_ENTRIES;
  }
}

function saveEntries(entries) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
  } catch {
    /* bỏ qua nếu trình duyệt chặn storage */
  }
}

export default function DiaryPage() {
  const [entries, setEntries] = useState(loadEntries);
  const [periodFilter, setPeriodFilter] = useState('all');
  const [expandedId, setExpandedId] = useState(null);
  const [activeProfile, setActiveProfile] = useState(null);

  useEffect(() => {
    let active = true;
    profileApi
      .ensureSession()
      .then(() => profileApi.listProfiles())
      .then((list) => {
        if (!active || !list.length) return;
        const current = list.find((p) => p.active) ?? list[0];
        setActiveProfile(current);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const filteredEntries =
    periodFilter === 'all' ? entries : entries.filter((e) => e.period === periodFilter);

  // Nhóm các bữa ăn theo ngày (Hôm nay, Hôm qua...)
  const grouped = filteredEntries.reduce((acc, entry) => {
    const key = entry.dateGroup || 'Gần đây';
    if (!acc[key]) acc[key] = [];
    acc[key].push(entry);
    return acc;
  }, {});
  const groupKeys = Object.keys(grouped);

  const handleDelete = (id) => {
    const next = entries.filter((item) => item.id !== id);
    setEntries(next);
    saveEntries(next);
    if (expandedId === id) setExpandedId(null);
  };

  const handleRestoreSample = () => {
    setEntries(INITIAL_ENTRIES);
    saveEntries(INITIAL_ENTRIES);
    setPeriodFilter('all');
    setExpandedId(null);
  };

  const totalMeals = entries.length;
  const goodCount = entries.filter((e) => e.suitability === 'good').length;
  const avgKcal =
    totalMeals > 0
      ? Math.round(entries.reduce((sum, e) => sum + (e.nutrition?.kcal || 0), 0) / totalMeals)
      : 0;

  return (
    <div className="diary-page">
      <header className="diary-banner">
        <div className="diary-banner__inner">
          <h1 className="diary-banner__title">Lịch sử bữa ăn</h1>
          <p className="diary-banner__subtitle">
            Xem lại những bữa cơm gia đình đã kiểm tra gần đây, đối chiếu mức phù hợp và xóa bớt
            những bữa không cần lưu.
          </p>
        </div>
      </header>

      <div className="diary-layout">
        <div className="diary-main-col">
          {/* Bộ lọc đơn giản theo bữa ăn */}
          <div className="diary-toolbar">
            <div className="chips" role="tablist" aria-label="Lọc lịch sử theo bữa ăn">
              {PERIOD_FILTERS.map((f) => {
                const active = periodFilter === f.id;
                return (
                  <button
                    key={f.id}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    className={`chip${active ? ' chip--on' : ''}`}
                    onClick={() => setPeriodFilter(f.id)}
                    data-testid={`diary-filter-${f.id}`}
                  >
                    {f.label}
                  </button>
                );
              })}
            </div>
            <span className="diary-count" data-testid="diary-count">
              {filteredEntries.length} bữa ăn
            </span>
          </div>

          {filteredEntries.length === 0 ? (
            <Card className="diary-empty-card">
              <Notice
                tone="info"
                title={
                  entries.length === 0
                    ? 'Chưa có bữa ăn nào trong lịch sử'
                    : 'Chưa có bữa nào thuộc mục đang lọc'
                }
                actions={
                  entries.length === 0 ? (
                    <Button type="button" className="btn--pill" onClick={handleRestoreSample}>
                      Khôi phục dữ liệu mẫu
                    </Button>
                  ) : (
                    <Button
                      type="button"
                      variant="secondary"
                      className="btn--pill"
                      onClick={() => setPeriodFilter('all')}
                    >
                      Xem tất cả bữa ăn
                    </Button>
                  )
                }
              >
                {entries.length === 0
                  ? 'Bạn có thể tải ảnh bữa cơm mới để bắt đầu ghi lại nhật ký cho gia đình.'
                  : 'Hãy chuyển sang mục “Tất cả” hoặc tải thêm ảnh bữa ăn mới.'}
              </Notice>
            </Card>
          ) : (
            <div className="diary-groups" data-testid="diary-list">
              {groupKeys.map((dateLabel) => (
                <section key={dateLabel} className="diary-group" aria-label={`Bữa ăn ${dateLabel}`}>
                  <h2 className="diary-group__title">{dateLabel}</h2>
                  <ul className="diary-list">
                    {grouped[dateLabel].map((entry) => {
                      const isExpanded = expandedId === entry.id;
                      return (
                        <li key={entry.id}>
                          <Card as="article" className="diary-item" data-testid={`diary-item-${entry.id}`}>
                            <div className="diary-item__main">
                              <img
                                src={entry.image}
                                alt={entry.imageAlt}
                                className="diary-item__thumb"
                              />

                              <div className="diary-item__body">
                                <div className="diary-item__top">
                                  <div className="diary-item__meta">
                                    <span className="diary-item__period">{entry.periodLabel}</span>
                                    <span className="diary-sep" aria-hidden="true">/</span>
                                    <span>{entry.timeLabel}</span>
                                    <span className="diary-sep" aria-hidden="true">/</span>
                                    <strong>{entry.memberName}</strong>
                                  </div>
                                  <SuitabilityBadge
                                    level={entry.suitability}
                                    label={entry.suitabilityLabel}
                                  />
                                </div>

                                <h3 className="diary-item__dishes">{entry.dishes.join(', ')}</h3>

                                <p className="diary-item__stats">
                                  <span>{formatViNumber(entry.nutrition.kcal)} kcal</span>
                                  <span className="diary-sep" aria-hidden="true">/</span>
                                  <span>Đạm {entry.nutrition.protein} g</span>
                                  <span className="diary-sep" aria-hidden="true">/</span>
                                  <span>Natri {formatViNumber(entry.nutrition.sodium)} mg</span>
                                </p>

                                <div className="diary-item__actions">
                                  <button
                                    type="button"
                                    className="diary-link-btn"
                                    aria-expanded={isExpanded}
                                    onClick={() => setExpandedId(isExpanded ? null : entry.id)}
                                    data-testid={`diary-toggle-${entry.id}`}
                                  >
                                    {isExpanded ? 'Thu gọn ghi chú' : 'Xem ghi chú'}
                                  </button>
                                  <button
                                    type="button"
                                    className="diary-link-btn diary-link-btn--danger"
                                    onClick={() => handleDelete(entry.id)}
                                    data-testid={`diary-delete-${entry.id}`}
                                  >
                                    Xóa khỏi lịch sử
                                  </button>
                                </div>
                              </div>
                            </div>

                            {isExpanded && (
                              <div className="diary-item__detail" data-testid={`diary-detail-${entry.id}`}>
                                <p>{entry.note}</p>
                              </div>
                            )}
                          </Card>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </div>

        {/* Cột phải tóm tắt gọn nhẹ */}
        <aside className="diary-aside" aria-label="Tóm tắt lịch sử bữa ăn">
          <div className="diary-aside__card">
            <div className="diary-aside__block">
              <span className="diary-aside__kicker">Tóm tắt gần đây</span>
              <h2 className="diary-aside__name">
                {activeProfile?.display_name || 'Nhật ký gia đình'}
              </h2>
              <dl className="diary-summary-list">
                <div className="diary-summary-list__row">
                  <dt>Số bữa đã lưu</dt>
                  <dd data-testid="diary-total-meals">{totalMeals} bữa</dd>
                </div>
                <div className="diary-summary-list__row">
                  <dt>Bữa đạt mức phù hợp</dt>
                  <dd>{goodCount} bữa</dd>
                </div>
                <div className="diary-summary-list__row">
                  <dt>Trung bình mỗi bữa</dt>
                  <dd>{formatViNumber(avgKcal)} kcal</dd>
                </div>
              </dl>
            </div>

            <div className="diary-aside__block diary-aside__actions">
              <Button to="/chup-bua-an" size="lg" fullWidth className="btn--pill diary-btn-primary">
                Tải ảnh bữa mới
              </Button>
              <Button to="/thuc-don" variant="secondary" fullWidth className="btn--pill">
                Xem thực đơn 3 ngày
              </Button>
            </div>

            <div className="diary-aside__block diary-aside__block--soft">
              <p className="diary-aside__note">
                Lịch sử bữa ăn chỉ lưu trên thiết bị sau khi bạn xác nhận, có thể xóa từng bữa bất
                cứ lúc nào.
              </p>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
