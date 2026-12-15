import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Button, Card, Notice, SuitabilityBadge } from '../../components';
import { profileApi } from '../../services/profileApi.js';
import heroMealImg from '../../assets/hero-meal.jpg';
import './mealReview.css';

const STORAGE_KEY = 'nutriplan.review.dishes.v2';

const QUICK_MULTIPLIERS = [0.5, 1, 1.5, 2];
const MIN_MULTIPLIER = 0.5;
const MAX_MULTIPLIER = 3;

const COOKING_OPTIONS = [
  'Luộc / Hấp',
  'Nấu canh',
  'Xào ít dầu',
  'Kho / Rim',
  'Chiên / Rán',
  'Nấu cơm',
];

const PRESET_DISH_NUTRITION = {
  'Cá hấp gừng': {
    servingUnit: 'khứa',
    servingGrams: 120,
    baseNutrition: { kcal: 155, carb: 2, protein: 24, fat: 5.5, fiber: 0.4, sugar: 0.8, sodium: 260 },
  },
  'Đậu phụ sốt cà chua': {
    servingUnit: 'đĩa nhỏ',
    servingGrams: 140,
    baseNutrition: { kcal: 145, carb: 8, protein: 11, fat: 7.5, fiber: 2.1, sugar: 3.5, sodium: 340 },
  },
  'Thịt luộc': {
    servingUnit: 'đĩa nhỏ',
    servingGrams: 100,
    baseNutrition: { kcal: 190, carb: 0, protein: 23, fat: 10.5, fiber: 0, sugar: 0, sodium: 95 },
  },
  'Canh bí đao nấu tôm': {
    servingUnit: 'bát',
    servingGrams: 220,
    baseNutrition: { kcal: 95, carb: 7, protein: 11, fat: 2.2, fiber: 2.8, sugar: 2.5, sodium: 380 },
  },
  'Trứng hấp': {
    servingUnit: 'chén',
    servingGrams: 110,
    baseNutrition: { kcal: 130, carb: 1.5, protein: 11, fat: 8.5, fiber: 0, sugar: 0.6, sodium: 290 },
  },
  'Nước mắm pha loãng': {
    servingUnit: 'chén nhỏ',
    servingGrams: 25,
    baseNutrition: { kcal: 18, carb: 2.5, protein: 1.8, fat: 0, fiber: 0, sugar: 2.2, sodium: 620 },
  },
};

const QUICK_DISH_SUGGESTIONS = Object.keys(PRESET_DISH_NUTRITION);

const INITIAL_DETECTED_DISHES = [
  {
    id: 'dish-canh-rau',
    name: 'Canh rau nấu tôm',
    servingUnit: 'bát',
    servingGrams: 220,
    multiplier: 1,
    cooking: 'Nấu canh',
    confidence: 95,
    note: 'Ít dầu, vị thanh',
    baseNutrition: { kcal: 115, carb: 6, protein: 14, fat: 3, fiber: 3.5, sugar: 2, sodium: 420 },
    edited: false,
    addedByUser: false,
  },
  {
    id: 'dish-rau-luoc',
    name: 'Rau cải và cà rốt luộc',
    servingUnit: 'đĩa nhỏ',
    servingGrams: 150,
    multiplier: 1,
    cooking: 'Luộc / Hấp',
    confidence: 92,
    note: '',
    baseNutrition: { kcal: 55, carb: 9, protein: 3, fat: 0.5, fiber: 4.5, sugar: 3.5, sodium: 85 },
    edited: false,
    addedByUser: false,
  },
  {
    id: 'dish-ca-kho',
    name: 'Cá kho tộ',
    servingUnit: 'khứa',
    servingGrams: 110,
    multiplier: 1,
    cooking: 'Kho / Rim',
    confidence: 86,
    note: 'Nước kho đậm vị',
    baseNutrition: { kcal: 210, carb: 5, protein: 22, fat: 11, fiber: 0.5, sugar: 3, sodium: 780 },
    edited: false,
    addedByUser: false,
  },
  {
    id: 'dish-com-trang',
    name: 'Cơm trắng',
    servingUnit: 'bát lưng',
    servingGrams: 150,
    multiplier: 1,
    cooking: 'Nấu cơm',
    confidence: 74,
    note: 'Ước lượng 1 bát lưng vừa',
    baseNutrition: { kcal: 195, carb: 43, protein: 4, fat: 0.5, fiber: 0.6, sugar: 0.2, sodium: 5 },
    edited: false,
    addedByUser: false,
  },
];

function inferNutritionForNewDish(name, cooking) {
  if (PRESET_DISH_NUTRITION[name]) {
    return {
      servingUnit: PRESET_DISH_NUTRITION[name].servingUnit,
      servingGrams: PRESET_DISH_NUTRITION[name].servingGrams,
      baseNutrition: { ...PRESET_DISH_NUTRITION[name].baseNutrition },
    };
  }
  const byCooking = {
    'Luộc / Hấp': { kcal: 110, carb: 6, protein: 12, fat: 3.5, fiber: 2.5, sugar: 1.5, sodium: 180 },
    'Nấu canh': { kcal: 105, carb: 7, protein: 10, fat: 3, fiber: 3, sugar: 2, sodium: 390 },
    'Xào ít dầu': { kcal: 165, carb: 10, protein: 11, fat: 8.5, fiber: 3, sugar: 2, sodium: 420 },
    'Kho / Rim': { kcal: 225, carb: 7, protein: 21, fat: 12, fiber: 0.5, sugar: 4, sodium: 760 },
    'Chiên / Rán': { kcal: 270, carb: 12, protein: 16, fat: 17, fiber: 0.8, sugar: 1.5, sodium: 460 },
    'Nấu cơm': { kcal: 195, carb: 43, protein: 4, fat: 0.5, fiber: 0.6, sugar: 0.2, sodium: 5 },
  };
  return {
    servingUnit: 'phần',
    servingGrams: 130,
    baseNutrition: { ...(byCooking[cooking] ?? byCooking['Luộc / Hấp']) },
  };
}

function scaleNutrition(base, multiplier) {
  const m = Number(multiplier) || 1;
  return {
    kcal: Math.round(base.kcal * m),
    carb: Math.round(base.carb * m * 10) / 10,
    protein: Math.round(base.protein * m * 10) / 10,
    fat: Math.round(base.fat * m * 10) / 10,
    fiber: Math.round(base.fiber * m * 10) / 10,
    sugar: Math.round(base.sugar * m * 10) / 10,
    sodium: Math.round(base.sodium * m),
  };
}

function formatViNumber(value, decimals = 0) {
  return value.toLocaleString('vi-VN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function formatMultiplier(m) {
  return m % 1 === 0 ? String(m) : String(m).replace('.', ',');
}

function formatPortionSummary(dish) {
  const grams = Math.round((dish.servingGrams || 130) * dish.multiplier);
  return `${formatMultiplier(dish.multiplier)} ${dish.servingUnit || 'phần'} (~${grams} g)`;
}

function evaluateDish(dish) {
  const lowerName = dish.name.toLowerCase();
  const scaled = scaleNutrition(dish.baseNutrition, dish.multiplier);
  if (dish.cooking === 'Chiên / Rán' || lowerName.includes('chiên') || lowerName.includes('rán')) {
    return {
      level: 'avoid',
      label: 'Nên hạn chế',
      advice: `Món nhiều dầu mỡ (${formatViNumber(scaled.fat, 1)} g béo), người lớn tuổi nên ăn rất ít hoặc đổi sang món hấp/luộc.`,
    };
  }
  if (
    scaled.sodium >= 600 ||
    dish.cooking === 'Kho / Rim' ||
    lowerName.includes('kho') ||
    lowerName.includes('mắm') ||
    (lowerName.includes('cơm') && scaled.carb >= 35)
  ) {
    return {
      level: 'warn',
      label: 'Ăn vừa phải',
      advice: lowerName.includes('cơm')
        ? `Khẩu phần hiện tại khoảng ${formatViNumber(scaled.carb, 1)} g tinh bột, nên giảm xuống 0,5 bát lưng nếu cần giữ đường huyết ổn định.`
        : `Lượng natri ước tính ${formatViNumber(scaled.sodium)} mg, nên ăn phần cái và hạn chế chan nước kho.`,
    };
  }
  return {
    level: 'good',
    label: 'Phù hợp',
    advice: `Món nhẹ bụng (${formatViNumber(scaled.kcal)} kcal, ${formatViNumber(scaled.sodium)} mg natri), dễ ăn cho bữa cơm gia đình.`,
  };
}

function loadSavedDishes() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed) || parsed.length === 0) return null;
    return parsed.map((d) => ({
      ...d,
      multiplier: typeof d.multiplier === 'number' ? d.multiplier : 1,
      servingUnit: d.servingUnit || 'phần',
      servingGrams: d.servingGrams || 130,
      baseNutrition: d.baseNutrition || inferNutritionForNewDish(d.name, d.cooking).baseNutrition,
    }));
  } catch {
    return null;
  }
}

function saveDishesToStorage(dishes) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(dishes));
  } catch {
    /* bỏ qua nếu trình duyệt chặn storage */
  }
}

export default function MealReviewPage() {
  const location = useLocation();
  const routeState = location.state || {};

  const [dishes, setDishes] = useState(() => {
    if (routeState.fromCapture) return INITIAL_DETECTED_DISHES.map((d) => ({ ...d, baseNutrition: { ...d.baseNutrition } }));
    return (
      loadSavedDishes() ??
      INITIAL_DETECTED_DISHES.map((d) => ({ ...d, baseNutrition: { ...d.baseNutrition } }))
    );
  });
  const [editingId, setEditingId] = useState(null);
  const [editDraft, setEditDraft] = useState({ name: '', multiplier: 1, cooking: '', note: '' });
  const [editError, setEditError] = useState('');

  const [showAddForm, setShowAddForm] = useState(false);
  const [newDish, setNewDish] = useState({
    name: '',
    multiplier: 1,
    cooking: 'Luộc / Hấp',
    note: '',
  });
  const [addError, setAddError] = useState('');

  const [confirmed, setConfirmed] = useState(false);
  const [activeProfile, setActiveProfile] = useState(null);

  const mealPhotoUrl = routeState.previewUrl || heroMealImg;
  const mealPhotoName = routeState.fileName || 'mam-com-gia-dinh-mau.jpg';
  const mealPeriodLabel = routeState.periodLabel || 'Bữa trưa';
  const mealCookingNote = routeState.cookingNote || '';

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

  // ---------- Điều chỉnh khẩu phần trực tiếp trên từng món ----------
  const updateMultiplier = (id, nextValue) => {
    const clamped = Math.min(MAX_MULTIPLIER, Math.max(MIN_MULTIPLIER, Math.round(nextValue * 2) / 2));
    const next = dishes.map((item) =>
      item.id === id ? { ...item, multiplier: clamped, edited: true } : item,
    );
    setDishes(next);
    saveDishesToStorage(next);
    setConfirmed(false);
  };

  // ---------- Sửa một món ----------
  const startEdit = (dish) => {
    setShowAddForm(false);
    setAddError('');
    setEditingId(dish.id);
    setEditDraft({
      name: dish.name,
      multiplier: dish.multiplier,
      cooking: dish.cooking,
      note: dish.note || '',
    });
    setEditError('');
    setConfirmed(false);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditError('');
  };

  const saveEdit = (id) => {
    const cleanName = editDraft.name.trim();
    if (!cleanName) {
      setEditError('Bạn nhập tên món ăn trước khi lưu nhé.');
      return;
    }
    const next = dishes.map((item) =>
      item.id === id
        ? {
            ...item,
            name: cleanName,
            multiplier: editDraft.multiplier,
            cooking: editDraft.cooking,
            note: editDraft.note.trim(),
            edited: true,
          }
        : item,
    );
    setDishes(next);
    saveDishesToStorage(next);
    setEditingId(null);
    setEditError('');
    setConfirmed(false);
  };

  // ---------- Xóa một món ----------
  const removeDish = (id) => {
    const next = dishes.filter((item) => item.id !== id);
    setDishes(next);
    saveDishesToStorage(next);
    if (editingId === id) {
      setEditingId(null);
      setEditError('');
    }
    setConfirmed(false);
  };

  // ---------- Thêm món còn thiếu ----------
  const handleAddDish = (event) => {
    event.preventDefault();
    const cleanName = newDish.name.trim();
    if (!cleanName) {
      setAddError('Hãy nhập tên món bạn muốn thêm vào bữa cơm.');
      return;
    }
    const inferred = inferNutritionForNewDish(cleanName, newDish.cooking);
    const created = {
      id: `dish-user-${Date.now()}`,
      name: cleanName,
      servingUnit: inferred.servingUnit,
      servingGrams: inferred.servingGrams,
      multiplier: newDish.multiplier,
      cooking: newDish.cooking,
      confidence: null,
      note: newDish.note.trim(),
      baseNutrition: inferred.baseNutrition,
      edited: false,
      addedByUser: true,
    };
    const next = [...dishes, created];
    setDishes(next);
    saveDishesToStorage(next);
    setNewDish({ name: '', multiplier: 1, cooking: 'Luộc / Hấp', note: '' });
    setAddError('');
    setShowAddForm(false);
    setConfirmed(false);
  };

  // ---------- Khôi phục & Xác nhận ----------
  const handleResetOriginal = () => {
    const fresh = INITIAL_DETECTED_DISHES.map((d) => ({
      ...d,
      baseNutrition: { ...d.baseNutrition },
    }));
    setDishes(fresh);
    saveDishesToStorage(fresh);
    setEditingId(null);
    setEditError('');
    setShowAddForm(false);
    setAddError('');
    setConfirmed(false);
  };

  const handleConfirm = () => {
    if (dishes.length === 0) return;
    saveDishesToStorage(dishes);
    setConfirmed(true);
  };

  // ---------- Tính toán bảng dinh dưỡng tổng theo thời gian thực ----------
  const dishNutritions = dishes.map((dish) => ({
    dish,
    scaled: scaleNutrition(dish.baseNutrition, dish.multiplier),
  }));

  const totals = dishNutritions.reduce(
    (acc, { scaled }) => ({
      kcal: acc.kcal + scaled.kcal,
      carb: Math.round((acc.carb + scaled.carb) * 10) / 10,
      protein: Math.round((acc.protein + scaled.protein) * 10) / 10,
      fat: Math.round((acc.fat + scaled.fat) * 10) / 10,
      fiber: Math.round((acc.fiber + scaled.fiber) * 10) / 10,
      sugar: Math.round((acc.sugar + scaled.sugar) * 10) / 10,
      sodium: acc.sodium + scaled.sodium,
    }),
    { kcal: 0, carb: 0, protein: 0, fat: 0, fiber: 0, sugar: 0, sodium: 0 },
  );

  const editedCount = dishes.filter((d) => d.edited || d.addedByUser).length;
  const lowConfidenceCount = dishes.filter(
    (d) => typeof d.confidence === 'number' && d.confidence < 80 && !d.edited,
  ).length;

  return (
    <div className="review-page">
      <header className="review-banner">
        <div className="review-banner__inner">
          <h1 className="review-banner__title">Nhận diện món ăn và khẩu phần</h1>
          <p className="review-banner__subtitle">
            Kiểm tra lại các món vừa nhận diện, tăng giảm khẩu phần thực tế của từng món và xem ngay
            bảng dinh dưỡng có đơn vị tự tính lại theo thời gian thực.
          </p>
        </div>
      </header>

      <div className="review-layout">
        <Card className="review-card">
            <div className="review-card__head">
              <div>
                <h2 className="review-card__title">
                  Danh sách món trong bữa ({dishes.length} món)
                </h2>
                <p className="review-card__desc">
                  {lowConfidenceCount > 0
                    ? `Có ${lowConfidenceCount} món độ rõ chưa cao, bạn xem lại và điều chỉnh khẩu phần cho sát thực tế nhé.`
                    : 'Bạn có thể chỉnh khẩu phần trực tiếp trên từng món bằng nút − / + hoặc chọn mức sẵn.'}
                </p>
              </div>

              <Button
                type="button"
                variant="secondary"
                className="btn--pill"
                onClick={() => {
                  setEditingId(null);
                  setShowAddForm((prev) => !prev);
                  setAddError('');
                }}
                data-testid="toggle-add-dish"
              >
                {showAddForm ? 'Đóng khung thêm món' : 'Thêm món còn thiếu'}
              </Button>
            </div>

            {showAddForm && (
              <form className="review-editor review-editor--add" onSubmit={handleAddDish} noValidate>
                <h3 className="review-editor__title">Thêm món ăn vào danh sách</h3>

                <div className="field">
                  <label htmlFor="new-dish-name" className="field__label">
                    Tên món ăn *
                  </label>
                  <input
                    id="new-dish-name"
                    type="text"
                    className="input"
                    placeholder="Ví dụ: Đậu phụ sốt cà chua, Canh bí đao, Trứng hấp…"
                    value={newDish.name}
                    onChange={(e) => {
                      setNewDish((prev) => ({ ...prev, name: e.target.value }));
                      setAddError('');
                    }}
                    aria-invalid={addError ? 'true' : undefined}
                  />
                  {addError && (
                    <p className="field__error" role="alert">
                      {addError}
                    </p>
                  )}
                </div>

                <div className="review-suggestions">
                  <span className="review-suggestions__label">Chọn nhanh:</span>
                  <div className="review-suggestions__list">
                    {QUICK_DISH_SUGGESTIONS.map((name) => (
                      <button
                        key={name}
                        type="button"
                        className="review-suggestion-chip"
                        onClick={() => {
                          setNewDish((prev) => ({ ...prev, name }));
                          setAddError('');
                        }}
                      >
                        {name}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="review-editor__grid">
                  <div className="field">
                    <label htmlFor="new-dish-mult" className="field__label">
                      Khẩu phần ban đầu
                    </label>
                    <select
                      id="new-dish-mult"
                      className="input"
                      value={newDish.multiplier}
                      onChange={(e) =>
                        setNewDish((prev) => ({ ...prev, multiplier: Number(e.target.value) }))
                      }
                    >
                      {QUICK_MULTIPLIERS.map((m) => (
                        <option key={m} value={m}>
                          {formatMultiplier(m)} phần
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="field">
                    <label htmlFor="new-dish-cooking" className="field__label">
                      Cách chế biến
                    </label>
                    <select
                      id="new-dish-cooking"
                      className="input"
                      value={newDish.cooking}
                      onChange={(e) => setNewDish((prev) => ({ ...prev, cooking: e.target.value }))}
                    >
                      {COOKING_OPTIONS.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="field">
                  <label htmlFor="new-dish-note" className="field__label">
                    Ghi chú thêm (không bắt buộc)
                  </label>
                  <input
                    id="new-dish-note"
                    type="text"
                    className="input"
                    placeholder="Ví dụ: Nêm nhạt, ít dầu mỡ…"
                    value={newDish.note}
                    onChange={(e) => setNewDish((prev) => ({ ...prev, note: e.target.value }))}
                    maxLength={120}
                  />
                </div>

                <div className="review-editor__actions">
                  <Button
                    type="button"
                    variant="secondary"
                    className="btn--pill"
                    onClick={() => {
                      setShowAddForm(false);
                      setAddError('');
                    }}
                  >
                    Hủy
                  </Button>
                  <Button type="submit" className="btn--pill">
                    Thêm vào bữa cơm
                  </Button>
                </div>
              </form>
            )}

            {dishes.length === 0 ? (
              <Notice
                tone="info"
                title="Danh sách món đang trống"
                actions={
                  <Button type="button" className="btn--pill" onClick={handleResetOriginal}>
                    Khôi phục danh sách gợi ý
                  </Button>
                }
              >
                Bạn có thể bấm “Thêm món còn thiếu” ở trên để tự nhập món ăn trong bữa cơm.
              </Notice>
            ) : (
              <ul className="review-list" data-testid="dish-list">
                {dishNutritions.map(({ dish, scaled }) => {
                  const isEditing = editingId === dish.id;
                  const needsCheck =
                    typeof dish.confidence === 'number' && dish.confidence < 80 && !dish.edited;

                  return (
                    <li
                      key={dish.id}
                      className={`review-item${isEditing ? ' review-item--editing' : ''}`}
                      data-testid="dish-item"
                    >
                      {isEditing ? (
                        <div className="review-editor" data-testid="dish-edit-form">
                          <div className="field">
                            <label htmlFor={`edit-name-${dish.id}`} className="field__label">
                              Tên món ăn *
                            </label>
                            <input
                              id={`edit-name-${dish.id}`}
                              type="text"
                              className="input"
                              value={editDraft.name}
                              onChange={(e) => {
                                setEditDraft((prev) => ({ ...prev, name: e.target.value }));
                                setEditError('');
                              }}
                              aria-invalid={editError ? 'true' : undefined}
                            />
                            {editError && (
                              <p className="field__error" role="alert">
                                {editError}
                              </p>
                            )}
                          </div>

                          <div className="review-editor__grid">
                            <div className="field">
                              <label htmlFor={`edit-mult-${dish.id}`} className="field__label">
                                Khẩu phần ({dish.servingUnit})
                              </label>
                              <select
                                id={`edit-mult-${dish.id}`}
                                className="input"
                                value={editDraft.multiplier}
                                onChange={(e) =>
                                  setEditDraft((prev) => ({
                                    ...prev,
                                    multiplier: Number(e.target.value),
                                  }))
                                }
                              >
                                {QUICK_MULTIPLIERS.map((m) => (
                                  <option key={m} value={m}>
                                    {formatMultiplier(m)} {dish.servingUnit} (~
                                    {Math.round(dish.servingGrams * m)} g)
                                  </option>
                                ))}
                              </select>
                            </div>

                            <div className="field">
                              <label htmlFor={`edit-cooking-${dish.id}`} className="field__label">
                                Cách chế biến
                              </label>
                              <select
                                id={`edit-cooking-${dish.id}`}
                                className="input"
                                value={editDraft.cooking}
                                onChange={(e) =>
                                  setEditDraft((prev) => ({ ...prev, cooking: e.target.value }))
                                }
                              >
                                {COOKING_OPTIONS.map((opt) => (
                                  <option key={opt} value={opt}>
                                    {opt}
                                  </option>
                                ))}
                              </select>
                            </div>
                          </div>

                          <div className="field">
                            <label htmlFor={`edit-note-${dish.id}`} className="field__label">
                              Ghi chú cách nấu (không bắt buộc)
                            </label>
                            <input
                              id={`edit-note-${dish.id}`}
                              type="text"
                              className="input"
                              placeholder="Ví dụ: Kho nhạt, ít đường…"
                              value={editDraft.note}
                              onChange={(e) =>
                                setEditDraft((prev) => ({ ...prev, note: e.target.value }))
                              }
                              maxLength={120}
                            />
                          </div>

                          <div className="review-editor__actions">
                            <Button
                              type="button"
                              variant="secondary"
                              className="btn--pill"
                              onClick={cancelEdit}
                            >
                              Hủy sửa
                            </Button>
                            <Button
                              type="button"
                              className="btn--pill"
                              onClick={() => saveEdit(dish.id)}
                              data-testid="save-dish-edit"
                            >
                              Lưu chỉnh sửa
                            </Button>
                          </div>
                        </div>
                      ) : (
                        <div className="review-item__content">
                          <div className="review-item__row">
                            <div className="review-item__info">
                              <div className="review-item__title-line">
                                <h3 className="review-item__name">{dish.name}</h3>
                                {dish.edited && (
                                  <span className="review-pill review-pill--edited">Đã chỉnh sửa</span>
                                )}
                                {dish.addedByUser && (
                                  <span className="review-pill review-pill--edited">Bạn vừa thêm</span>
                                )}
                                {needsCheck && (
                                  <span className="review-pill review-pill--check">
                                    Nên xem lại ({dish.confidence}%)
                                  </span>
                                )}
                                {!dish.edited &&
                                  !dish.addedByUser &&
                                  !needsCheck &&
                                  dish.confidence && (
                                    <span className="review-pill review-pill--clear">
                                      Độ rõ {dish.confidence}%
                                    </span>
                                  )}
                              </div>

                              <p className="review-item__meta">
                                <span>{dish.cooking}</span>
                                <span className="review-meta-sep" aria-hidden="true">/</span>
                                <span>{formatViNumber(scaled.kcal)} kcal</span>
                                <span className="review-meta-sep" aria-hidden="true">/</span>
                                <span>{formatViNumber(scaled.sodium)} mg natri</span>
                                {dish.note && (
                                  <>
                                    <span className="review-meta-sep" aria-hidden="true">/</span>
                                    <span>{dish.note}</span>
                                  </>
                                )}
                              </p>
                            </div>

                            <div className="review-item__actions">
                              <Button
                                type="button"
                                variant="secondary"
                                className="btn--pill review-btn-sm"
                                onClick={() => startEdit(dish)}
                              >
                                Sửa món
                              </Button>
                              <Button
                                type="button"
                                variant="secondary"
                                className="btn--pill review-btn-sm review-btn-delete"
                                onClick={() => removeDish(dish.id)}
                              >
                                Xóa
                              </Button>
                            </div>
                          </div>

                          {/* Bộ điều chỉnh khẩu phần trực tiếp cho từng món */}
                          <div className="portion-bar" aria-label={`Điều chỉnh khẩu phần cho ${dish.name}`}>
                            <div className="portion-stepper">
                              <button
                                type="button"
                                className="portion-stepper__btn"
                                onClick={() => updateMultiplier(dish.id, dish.multiplier - 0.5)}
                                disabled={dish.multiplier <= MIN_MULTIPLIER}
                                aria-label={`Giảm khẩu phần ${dish.name}`}
                                data-testid={`portion-dec-${dish.id}`}
                              >
                                −
                              </button>
                              <span className="portion-stepper__val" data-testid={`portion-val-${dish.id}`}>
                                {formatPortionSummary(dish)}
                              </span>
                              <button
                                type="button"
                                className="portion-stepper__btn"
                                onClick={() => updateMultiplier(dish.id, dish.multiplier + 0.5)}
                                disabled={dish.multiplier >= MAX_MULTIPLIER}
                                aria-label={`Tăng khẩu phần ${dish.name}`}
                                data-testid={`portion-inc-${dish.id}`}
                              >
                                +
                              </button>
                            </div>

                            <div className="portion-presets" role="group" aria-label="Chọn nhanh khẩu phần">
                              {QUICK_MULTIPLIERS.map((m) => {
                                const isActive = dish.multiplier === m;
                                return (
                                  <button
                                    key={m}
                                    type="button"
                                    className={`portion-preset${isActive ? ' portion-preset--on' : ''}`}
                                    aria-pressed={isActive}
                                    onClick={() => updateMultiplier(dish.id, m)}
                                  >
                                    {formatMultiplier(m)}x
                                  </button>
                                );
                              })}
                            </div>
                          </div>
                        </div>
                      )}
                    </li>
                  );
                })}
              </ul>
            )}

            <div className="review-card__footer">
              <Button
                type="button"
                variant="secondary"
                className="btn--pill"
                onClick={handleResetOriginal}
              >
                Khôi phục bản gốc
              </Button>
              <Button
                type="button"
                size="lg"
                className="btn--pill review-confirm-btn"
                onClick={handleConfirm}
                disabled={dishes.length === 0 || editingId !== null}
                data-testid="confirm-dishes-btn"
              >
                Xác nhận danh sách món
              </Button>
            </div>

            {confirmed && (
              <section className="review-summary" aria-live="polite" data-testid="confirmed-assessment">
                <Notice tone="success" title="Đã xác nhận danh sách món và khẩu phần">
                  Đánh giá dưới đây đã cập nhật theo đúng khẩu phần bạn vừa chỉnh cho{' '}
                  <strong>{activeProfile?.display_name || 'cả gia đình'}</strong> ({mealPeriodLabel.toLowerCase()}).
                </Notice>

                <ul className="review-assessment-list">
                  {dishes.map((dish) => {
                    const ev = evaluateDish(dish);
                    return (
                      <li key={dish.id} className="review-assessment-item">
                        <div className="review-assessment-item__top">
                          <div>
                            <strong className="review-assessment-item__name">{dish.name}</strong>
                            <span className="review-assessment-item__sub">
                              {' '}({formatPortionSummary(dish)})
                            </span>
                          </div>
                          <SuitabilityBadge level={ev.level} label={ev.label} />
                        </div>
                        <p className="review-assessment-item__advice">{ev.advice}</p>
                      </li>
                    );
                  })}
                </ul>
              </section>
            )}
          </Card>

        <aside className="review-aside" aria-label="Ảnh bữa ăn đối chiếu">
          <div className="review-aside__card">
            <div className="review-aside__block">
              <div className="review-aside__head">
                <span className="review-aside__kicker">Ảnh đang đối chiếu</span>
                <span className="review-aside__period">{mealPeriodLabel}</span>
              </div>

              <figure className="review-aside__photo-wrap">
                <img
                  src={mealPhotoUrl}
                  alt={`Ảnh mâm cơm đối chiếu: ${mealPhotoName}`}
                  className="review-aside__photo"
                />
              </figure>

              <p className="review-aside__filename">{mealPhotoName}</p>
              {mealCookingNote && (
                <p className="review-aside__note">Ghi chú: {mealCookingNote}</p>
              )}

              <Link to="/chup-bua-an" className="review-aside__link">
                Chọn lại ảnh khác
              </Link>
            </div>

            <div className="review-aside__block">
              <h3 className="review-aside__title">Tóm tắt nhanh</h3>
              <dl className="review-stats">
                <div className="review-stats__row">
                  <dt>Hồ sơ đang xem</dt>
                  <dd>{activeProfile?.display_name || 'Chưa chọn hồ sơ'}</dd>
                </div>
                <div className="review-stats__row">
                  <dt>Tổng số món</dt>
                  <dd>{dishes.length} món</dd>
                </div>
                <div className="review-stats__row">
                  <dt>Tổng năng lượng</dt>
                  <dd>{formatViNumber(totals.kcal)} kcal</dd>
                </div>
                <div className="review-stats__row">
                  <dt>Tổng natri</dt>
                  <dd>{formatViNumber(totals.sodium)} mg</dd>
                </div>
                <div className="review-stats__row">
                  <dt>Món đã chỉnh / thêm</dt>
                  <dd>{editedCount} món</dd>
                </div>
              </dl>
            </div>

            <div className="review-aside__block review-aside__block--soft">
              <p className="review-aside__disclaimer">
                Kết quả nhận diện từ ảnh chỉ là ước lượng ban đầu. Bạn sửa lại tên món và khẩu phần
                cho sát với cách nấu thực tế của gia đình nhé.
              </p>
            </div>
          </div>
        </aside>
      </div>

      {/* Bảng dinh dưỡng toàn chiều rộng để hiển thị đủ 8 cột có đơn vị rõ ràng, không bị cắt ngang */}
      <Card className="review-card nutrition-card" data-testid="nutrition-section">
        <div className="nutrition-card__head">
          <h2 className="review-card__title">Bảng dinh dưỡng ước lượng của bữa ăn</h2>
          <p className="review-card__desc">
            Mọi chỉ số đều ghi rõ đơn vị chuẩn (kcal, g, mg) và tự động tính lại ngay khi bạn thay
            đổi khẩu phần ở trên.
          </p>
        </div>

        <div className="nutrition-highlights" aria-label="Tổng hợp 4 chỉ số chính của bữa ăn">
          <div className="nutrition-tile">
            <span className="nutrition-tile__label">Tổng năng lượng</span>
            <strong className="nutrition-tile__value" data-testid="total-kcal">
              {formatViNumber(totals.kcal)} <span className="nutrition-tile__unit">kcal</span>
            </strong>
          </div>
          <div className="nutrition-tile">
            <span className="nutrition-tile__label">Tinh bột</span>
            <strong className="nutrition-tile__value" data-testid="total-carb">
              {formatViNumber(totals.carb, 1)} <span className="nutrition-tile__unit">g</span>
            </strong>
          </div>
          <div className="nutrition-tile">
            <span className="nutrition-tile__label">Chất đạm</span>
            <strong className="nutrition-tile__value" data-testid="total-protein">
              {formatViNumber(totals.protein, 1)} <span className="nutrition-tile__unit">g</span>
            </strong>
          </div>
          <div className="nutrition-tile">
            <span className="nutrition-tile__label">Natri (muối)</span>
            <strong className="nutrition-tile__value" data-testid="total-sodium">
              {formatViNumber(totals.sodium)} <span className="nutrition-tile__unit">mg</span>
            </strong>
          </div>
        </div>

        <div className="nutrition-table-wrap">
          <table className="nutrition-table" data-testid="nutrition-table">
            <thead>
              <tr>
                <th scope="col">Món ăn và khẩu phần</th>
                <th scope="col" className="num">Năng lượng (kcal)</th>
                <th scope="col" className="num">Tinh bột (g)</th>
                <th scope="col" className="num">Đạm (g)</th>
                <th scope="col" className="num">Chất béo (g)</th>
                <th scope="col" className="num">Chất xơ (g)</th>
                <th scope="col" className="num">Đường (g)</th>
                <th scope="col" className="num">Natri (mg)</th>
              </tr>
            </thead>
            <tbody>
              {dishNutritions.map(({ dish, scaled }) => (
                <tr key={dish.id}>
                  <td>
                    <div className="nutrition-table__dish">{dish.name}</div>
                    <div className="nutrition-table__portion">{formatPortionSummary(dish)}</div>
                  </td>
                  <td className="num">{formatViNumber(scaled.kcal)} kcal</td>
                  <td className="num">{formatViNumber(scaled.carb, 1)} g</td>
                  <td className="num">{formatViNumber(scaled.protein, 1)} g</td>
                  <td className="num">{formatViNumber(scaled.fat, 1)} g</td>
                  <td className="num">{formatViNumber(scaled.fiber, 1)} g</td>
                  <td className="num">{formatViNumber(scaled.sugar, 1)} g</td>
                  <td className="num">{formatViNumber(scaled.sodium)} mg</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <th scope="row">Tổng cả bữa ({dishes.length} món)</th>
                <td className="num">{formatViNumber(totals.kcal)} kcal</td>
                <td className="num">{formatViNumber(totals.carb, 1)} g</td>
                <td className="num">{formatViNumber(totals.protein, 1)} g</td>
                <td className="num">{formatViNumber(totals.fat, 1)} g</td>
                <td className="num">{formatViNumber(totals.fiber, 1)} g</td>
                <td className="num">{formatViNumber(totals.sugar, 1)} g</td>
                <td className="num">{formatViNumber(totals.sodium)} mg</td>
              </tr>
            </tfoot>
          </table>
        </div>

        <p className="nutrition-footnote">
          Số liệu là mức ước lượng theo khẩu phần phổ biến của món Việt, dùng để tham khảo khi nấu
          ăn hằng ngày và không thay thế đo lường y khoa.
        </p>
      </Card>
    </div>
  );
}
