import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Card, Notice } from '../../components';
import { profileApi } from '../../services/profileApi.js';
import { DIET_MODES, getMenuForMode, inferModeFromProfile } from './menu.data.js';
import './menu.css';

const STORAGE_KEY = 'nutriplan.menu.saved.v1';

const MEAL_SLOTS = [
  { key: 'breakfast', label: 'Bữa sáng' },
  { key: 'lunch', label: 'Bữa trưa' },
  { key: 'dinner', label: 'Bữa tối' },
];

function formatViNumber(value, decimals = 0) {
  return value.toLocaleString('vi-VN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function loadSavedState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export default function MenuPage() {
  const [activeProfile, setActiveProfile] = useState(null);
  const [modeId, setModeId] = useState(() => loadSavedState()?.modeId ?? 'low-salt');
  const [selectedDay, setSelectedDay] = useState(1);
  // variants lưu chỉ số phương án đang chọn theo key `${modeId}-${day}-${slotKey}`
  const [variants, setVariants] = useState(() => loadSavedState()?.variants ?? {});
  const [checkedGroceries, setCheckedGroceries] = useState(() => loadSavedState()?.checkedGroceries ?? {});
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    let active = true;
    profileApi
      .ensureSession()
      .then(() => profileApi.listProfiles())
      .then((list) => {
        if (!active || !list.length) return;
        const current = list.find((p) => p.active) ?? list[0];
        setActiveProfile(current);
        if (!loadSavedState()?.modeId) {
          setModeId(inferModeFromProfile(current));
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const currentMode = DIET_MODES.find((m) => m.id === modeId) ?? DIET_MODES[0];
  const menu = getMenuForMode(modeId);
  const dayData = menu.days.find((d) => d.day === selectedDay) ?? menu.days[0];

  const getSlotMeal = (slotKey) => {
    const options = dayData.meals[slotKey] ?? [];
    const varKey = `${modeId}-${dayData.day}-${slotKey}`;
    const idx = variants[varKey] ?? 0;
    return {
      meal: options[idx % options.length],
      optionIndex: idx % options.length,
      optionCount: options.length,
      varKey,
    };
  };

  const handleSwapMeal = (slotKey) => {
    const options = dayData.meals[slotKey] ?? [];
    if (options.length <= 1) return;
    const varKey = `${modeId}-${dayData.day}-${slotKey}`;
    setVariants((prev) => ({
      ...prev,
      [varKey]: ((prev[varKey] ?? 0) + 1) % options.length,
    }));
    setSavedNotice(false);
  };

  const handleSelectMode = (nextModeId) => {
    setModeId(nextModeId);
    setSavedNotice(false);
  };

  const handleToggleGrocery = (itemKey) => {
    setCheckedGroceries((prev) => ({
      ...prev,
      [itemKey]: !prev[itemKey],
    }));
  };

  const handleSaveMenu = () => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ modeId, variants, checkedGroceries, savedAt: new Date().toISOString() }),
      );
    } catch {
      /* bỏ qua nếu trình duyệt chặn storage */
    }
    setSavedNotice(true);
  };

  const handleResetMenu = () => {
    setVariants({});
    setCheckedGroceries({});
    setSavedNotice(false);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      /* bỏ qua */
    }
  };

  // Tổng hợp dinh dưỡng & danh sách đi chợ cho ngày đang xem
  const activeMeals = MEAL_SLOTS.map((slot) => ({
    ...slot,
    ...getSlotMeal(slot.key),
  }));

  const dayTotals = activeMeals.reduce(
    (acc, { meal }) => ({
      kcal: acc.kcal + meal.nutrition.kcal,
      carb: Math.round((acc.carb + meal.nutrition.carb) * 10) / 10,
      protein: Math.round((acc.protein + meal.nutrition.protein) * 10) / 10,
      fiber: Math.round((acc.fiber + meal.nutrition.fiber) * 10) / 10,
      sodium: acc.sodium + meal.nutrition.sodium,
    }),
    { kcal: 0, carb: 0, protein: 0, fiber: 0, sodium: 0 },
  );

  const dayGroceries = Array.from(
    new Set(activeMeals.flatMap(({ meal }) => meal.groceries ?? [])),
  );
  const checkedCount = dayGroceries.filter(
    (item) => checkedGroceries[`${modeId}-d${dayData.day}-${item}`],
  ).length;

  return (
    <div className="menu-page">
      <header className="menu-banner">
        <div className="menu-banner__inner">
          <h1 className="menu-banner__title">Đề xuất thực đơn 3 ngày</h1>
          <p className="menu-banner__subtitle">
            Gợi ý sẵn bữa sáng, trưa, tối với các món Việt dễ mua ở chợ gần nhà, kèm giải thích đơn
            giản vì sao bữa đó phù hợp để cả nhà yên tâm nấu theo.
          </p>
        </div>
      </header>

      <div className="menu-layout">
        <div className="menu-main-col">
          {/* Bộ chọn chế độ ưu tiên & tab 3 ngày */}
          <Card className="menu-controls-card">
            <div className="menu-mode-block">
              <div className="menu-mode-block__head">
                <h2 className="menu-section-title">Chọn hướng ăn uống ưu tiên</h2>
                <p className="menu-section-desc">{currentMode.shortDesc}</p>
              </div>
              <div className="chips" role="radiogroup" aria-label="Chọn hướng ăn uống ưu tiên">
                {DIET_MODES.map((mode) => {
                  const active = mode.id === modeId;
                  return (
                    <button
                      key={mode.id}
                      type="button"
                      role="radio"
                      aria-checked={active}
                      className={`chip${active ? ' chip--on' : ''}`}
                      onClick={() => handleSelectMode(mode.id)}
                      data-testid={`mode-${mode.id}`}
                    >
                      {mode.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="menu-days" role="tablist" aria-label="Chọn ngày trong thực đơn 3 ngày">
              {menu.days.map((d) => {
                const isSelected = d.day === selectedDay;
                return (
                  <button
                    key={d.day}
                    type="button"
                    role="tab"
                    aria-selected={isSelected}
                    className={`menu-day-tab${isSelected ? ' menu-day-tab--active' : ''}`}
                    onClick={() => setSelectedDay(d.day)}
                    data-testid={`day-tab-${d.day}`}
                  >
                    <span className="menu-day-tab__num">{d.title}</span>
                    <span className="menu-day-tab__theme">{d.theme}</span>
                  </button>
                );
              })}
            </div>
          </Card>

          {/* 3 bữa ăn trong ngày đang chọn */}
          <div className="menu-meals" data-testid="menu-meals-list">
            {activeMeals.map(({ key, label, meal, optionIndex, optionCount }) => (
              <Card key={`${dayData.day}-${key}`} as="article" className="meal-plan-card" data-testid={`meal-card-${key}`}>
                <div className="meal-plan-card__head">
                  <div>
                    <span className="meal-plan-card__slot">{label}</span>
                    <h3 className="meal-plan-card__title" data-testid={`meal-title-${key}`}>
                      {meal.title}
                    </h3>
                  </div>

                  {optionCount > 1 && (
                    <Button
                      type="button"
                      variant="secondary"
                      className="btn--pill meal-plan-card__swap"
                      onClick={() => handleSwapMeal(key)}
                      data-testid={`swap-meal-${key}`}
                    >
                      Đổi bữa khác ({optionIndex + 1}/{optionCount})
                    </Button>
                  )}
                </div>

                <ul className="meal-plan-card__dishes">
                  {meal.dishes.map((dish) => (
                    <li key={dish}>{dish}</li>
                  ))}
                </ul>

                <div className="meal-plan-card__metrics" aria-label={`Dinh dưỡng ước lượng ${label}`}>
                  <span>{formatViNumber(meal.nutrition.kcal)} kcal</span>
                  <span className="menu-sep" aria-hidden="true">/</span>
                  <span>Tinh bột {formatViNumber(meal.nutrition.carb, 1)} g</span>
                  <span className="menu-sep" aria-hidden="true">/</span>
                  <span>Đạm {formatViNumber(meal.nutrition.protein, 1)} g</span>
                  <span className="menu-sep" aria-hidden="true">/</span>
                  <span>Chất xơ {formatViNumber(meal.nutrition.fiber, 1)} g</span>
                  <span className="menu-sep" aria-hidden="true">/</span>
                  <span>Natri {formatViNumber(meal.nutrition.sodium)} mg</span>
                </div>

                {/* Khối giải thích đơn giản, dễ hiểu cho người chăm sóc và ông bà */}
                <div className="meal-explain">
                  <p className="meal-explain__why">
                    <strong>Vì sao gợi ý bữa này:</strong> {meal.why}
                  </p>
                  <p className="meal-explain__tip">
                    <strong>Mẹo khi nấu:</strong> {meal.cookTip}
                  </p>
                </div>
              </Card>
            ))}
          </div>

          {/* Tổng hợp dinh dưỡng trong ngày & Lưu thực đơn */}
          <Card className="menu-day-summary" data-testid="day-summary">
            <div className="menu-day-summary__head">
              <h2 className="menu-section-title">Tổng dinh dưỡng ước lượng {dayData.title}</h2>
              <p className="menu-section-desc">
                Số liệu cộng gộp 3 bữa chính của {dayData.title.toLowerCase()}, tự cập nhật ngay khi
                bạn đổi bữa khác.
              </p>
            </div>

            <div className="menu-day-totals">
              <div className="menu-total-tile">
                <span className="menu-total-tile__label">Năng lượng</span>
                <strong className="menu-total-tile__val" data-testid="day-total-kcal">
                  {formatViNumber(dayTotals.kcal)} <span>kcal</span>
                </strong>
              </div>
              <div className="menu-total-tile">
                <span className="menu-total-tile__label">Tinh bột</span>
                <strong className="menu-total-tile__val">
                  {formatViNumber(dayTotals.carb, 1)} <span>g</span>
                </strong>
              </div>
              <div className="menu-total-tile">
                <span className="menu-total-tile__label">Chất đạm</span>
                <strong className="menu-total-tile__val">
                  {formatViNumber(dayTotals.protein, 1)} <span>g</span>
                </strong>
              </div>
              <div className="menu-total-tile">
                <span className="menu-total-tile__label">Chất xơ</span>
                <strong className="menu-total-tile__val">
                  {formatViNumber(dayTotals.fiber, 1)} <span>g</span>
                </strong>
              </div>
              <div className="menu-total-tile">
                <span className="menu-total-tile__label">Natri (muối)</span>
                <strong className="menu-total-tile__val">
                  {formatViNumber(dayTotals.sodium)} <span>mg</span>
                </strong>
              </div>
            </div>

            {savedNotice && (
              <Notice tone="success" title="Đã lưu thực đơn 3 ngày" data-testid="menu-saved-notice">
                Lựa chọn chế độ <strong>{currentMode.label}</strong> và các bữa bạn đã chọn được
                lưu lại trên trình duyệt để mở xem bất cứ lúc nào.
              </Notice>
            )}

            <div className="menu-day-summary__actions">
              <Button type="button" variant="secondary" className="btn--pill" onClick={handleResetMenu}>
                Đặt lại gợi ý ban đầu
              </Button>
              <Button
                type="button"
                size="lg"
                className="btn--pill menu-save-btn"
                onClick={handleSaveMenu}
                data-testid="save-menu-btn"
              >
                Lưu thực đơn 3 ngày
              </Button>
            </div>
          </Card>
        </div>

        {/* Cột bên phải: Hồ sơ áp dụng + Danh sách đi chợ nhanh + Nguyên tắc đơn giản */}
        <aside className="menu-aside" aria-label="Thông tin hồ sơ và danh sách đi chợ">
          <div className="menu-aside__card">
            <div className="menu-aside__block">
              <span className="menu-aside__kicker">Gợi ý đang áp dụng cho</span>
              <h2 className="menu-aside__name">
                {activeProfile?.display_name || 'Cả gia đình'}
              </h2>
              <p className="menu-aside__text">
                Hướng ưu tiên hiện tại: <strong>{currentMode.label}</strong>.
              </p>
              <Link to="/gia-dinh" className="menu-aside__link">
                {activeProfile ? 'Chỉnh sửa hồ sơ gia đình' : 'Tạo hồ sơ gia đình'}
              </Link>
            </div>

            <div className="menu-aside__block">
              <div className="menu-aside__row">
                <h3 className="menu-aside__title">Đi chợ cho {dayData.title}</h3>
                <span className="menu-aside__count">
                  {checkedCount}/{dayGroceries.length}
                </span>
              </div>
              <p className="menu-aside__text">Tích vào những nguyên liệu đã có sẵn ở nhà:</p>

              <ul className="menu-grocery-list" data-testid="grocery-list">
                {dayGroceries.map((item) => {
                  const itemKey = `${modeId}-d${dayData.day}-${item}`;
                  const isChecked = Boolean(checkedGroceries[itemKey]);
                  return (
                    <li key={itemKey}>
                      <label className={`menu-grocery-item${isChecked ? ' menu-grocery-item--done' : ''}`}>
                        <input
                          type="checkbox"
                          className="menu-grocery-checkbox"
                          checked={isChecked}
                          onChange={() => handleToggleGrocery(itemKey)}
                        />
                        <span>{item}</span>
                      </label>
                    </li>
                  );
                })}
              </ul>
            </div>

            <div className="menu-aside__block menu-aside__block--soft">
              <p className="menu-aside__disclaimer">
                Thực đơn 3 ngày là gợi ý tham khảo giúp gia đình đỡ mất công nghĩ món hằng ngày,
                không thay thế chỉ định điều trị của bác sĩ.
              </p>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
