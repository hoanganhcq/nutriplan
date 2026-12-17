import { useState } from 'react';
import { Link } from 'react-router-dom';
import { NutritionAdvice, NutritionFacts } from '../../components/NutritionFacts.jsx';
import { ResourceState } from '../../components/Feedback.jsx';
import { useAction } from '../../hooks/useAction.js';
import { useResource } from '../../hooks/useResource.js';
import { mealLabels, service } from '../../services/nutriplan.js';
import { allergyLabels, conditionLabels } from '../family_profiles/conditions.js';

const tastes = { sour: 'Chua', spicy: 'Cay', sweet: 'Ngọt', salty: 'Mặn', bitter: 'Đắng' };
const meals = ['breakfast', 'lunch', 'dinner', 'snack'];
const mealShares = { breakfast: 0.35, lunch: 0.4, dinner: 0.25, snack: 0.1 };
const textureLabels = { soft: 'Món mềm, dễ nhai', liquid: 'Món lỏng' };
const dateFormat = new Intl.DateTimeFormat('vi-VN', { dateStyle: 'long', timeZone: 'Asia/Ho_Chi_Minh' });
const resultLabels = {
  shared: 'Món chung, khẩu phần riêng',
  individual: 'Có món riêng theo hồ sơ',
  partial: 'Gợi ý cho những người có phương án',
  unavailable: 'Cần điều chỉnh lựa chọn',
};

function profileTastes(person) {
  const names = Object.fromEntries(Object.entries(tastes).map(([key, label]) => [label.toLowerCase(), key]));
  return [...new Set((person.preferences ?? person.food_preferences ?? []).filter((value) => typeof value === 'string')
    .map((value) => names[value.toLowerCase()] ?? value.toLowerCase()).filter((value) => value in tastes))];
}

function formatKcal(value) {
  return Math.round(Number(value) || 0).toLocaleString('vi-VN');
}

export default function HouseholdMealPage() {
  const family = useResource(service.getFamily);
  const action = useAction();
  const [mealType, setMealType] = useState('lunch');
  const [selected, setSelected] = useState({});
  const [kcalOverrides, setKcalOverrides] = useState({});
  const [result, setResult] = useState(null);
  const [seenDishes, setSeenDishes] = useState([]);
  const [logStatus, setLogStatus] = useState({});
  const people = family.data ?? [];
  const diners = people.filter((person) => Object.hasOwn(selected, person.id));

  function resetResult() {
    setResult(null);
    setSeenDishes([]);
    setLogStatus({});
  }

  function toggle(person) {
    resetResult();
    setSelected((previous) => {
      const next = { ...previous };
      if (Object.hasOwn(next, person.id)) delete next[person.id];
      else next[person.id] = profileTastes(person);
      return next;
    });
  }

  function changeTaste(id, taste) {
    resetResult();
    setSelected((previous) => ({
      ...previous,
      [id]: previous[id].includes(taste)
        ? previous[id].filter((value) => value !== taste)
        : [...previous[id], taste],
    }));
  }

  function changeKcal(id, value) {
    resetResult();
    setKcalOverrides((previous) => ({ ...previous, [id]: value }));
  }

  async function suggest(event) {
    event.preventDefault();
    const exclude = result ? seenDishes : [];
    const payload = diners.map((person) => {
      const raw = (kcalOverrides[person.id] ?? '').trim();
      const parsed = raw ? Number(raw) : null;
      return {
        memberId: Number(person.id),
        tastes: selected[person.id],
        ...(parsed && parsed >= 500 && parsed <= 6000 ? { energyGoalKcal: parsed } : {}),
      };
    });
    const response = await action.run(() => service.suggestMeal(mealType, payload, exclude));
    if (response) {
      setResult(response);
      setLogStatus({});
      const picked = response.members.flatMap((m) => m.items.map((i) => i.dishId));
      setSeenDishes((prev) => [...new Set([...(result ? prev : []), ...picked])].slice(-24));
    }
  }

  async function logDinerMeal(diner) {
    setLogStatus((prev) => ({ ...prev, [diner.memberId]: { state: 'saving' } }));
    try {
      await service.logSuggestedMeal(result.mealType, diner.memberId, diner.items);
      setLogStatus((prev) => ({ ...prev, [diner.memberId]: { state: 'saved' } }));
    } catch (error) {
      setLogStatus((prev) => ({
        ...prev,
        [diner.memberId]: { state: 'error', message: error.message || 'Không thể lưu vào nhật ký.' },
      }));
    }
  }

  return <div className="menu-page">
    <h2>Gợi ý một bữa</h2>
    <p>{dateFormat.format(new Date())}</p>
    <ResourceState loading={family.loading} error={family.error} onRetry={family.refresh} />
    {family.data?.length === 0 && <p>Thêm người ăn trong <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p>}
    {people.length > 0 && <form className="panel menu-panel household-menu-form" onSubmit={suggest}>
      <fieldset disabled={action.busy}>
        <label>Bữa muốn gợi ý<select value={mealType} onChange={(event) => {
          setMealType(event.target.value);
          resetResult();
        }}>{meals.map((meal) => <option key={meal} value={meal}>{mealLabels[meal]}</option>)}</select></label>
        <fieldset><legend>Ai sẽ ăn bữa này?</legend>
          {people.map((person) => {
            const checked = Object.hasOwn(selected, person.id);
            const rawOverride = (kcalOverrides[person.id] ?? '').trim();
            const activeDaily = rawOverride ? Number(rawOverride) : Number(person.energyGoalKcal || 0);
            const mealTarget = activeDaily > 0 ? Math.round(activeDaily * (mealShares[mealType] ?? 0)) : 0;
            const health = [
              ...(person.conditions ?? []).map((key) => conditionLabels[key]),
              ...(person.allergies ?? []).map((key) => allergyLabels[key] && `Dị ứng ${allergyLabels[key]}`),
              textureLabels[person.texture ?? person.texture_requirements],
              mealTarget ? `Mục tiêu ${mealLabels[mealType].toLowerCase()} ~${formatKcal(mealTarget)} kcal` : null,
            ].filter(Boolean);
            return <div className="household-diner" key={person.id}>
              <label><input type="checkbox" checked={checked} onChange={() => toggle(person)} /> {person.name}</label>
              {checked && <>
                {health.length > 0 && <small className="household-diner__meta">{health.join(' · ')}</small>}
                <div role="group" aria-label={`Khẩu vị của ${person.name}`} className="household-tastes">
                  {Object.entries(tastes).map(([code, name]) => <label key={code}>
                    <input type="checkbox" checked={selected[person.id].includes(code)}
                      onChange={() => changeTaste(person.id, code)} /> {name}
                  </label>)}
                </div>
                {selected[person.id].length === 0 && <small className="household-diner__meta">Chưa ưu tiên vị nào.</small>}
                <label className="household-kcal-override">
                  <span>Mục tiêu kcal/ngày hôm nay</span>
                  <input
                    type="number"
                    min="500"
                    max="6000"
                    step="50"
                    inputMode="numeric"
                    placeholder={person.energyGoalKcal ? String(person.energyGoalKcal) : 'VD: 1800'}
                    value={kcalOverrides[person.id] ?? ''}
                    onChange={(event) => changeKcal(person.id, event.target.value)}
                  />
                  <small>{person.energyGoalKcal ? `Hồ sơ: ${formatKcal(person.energyGoalKcal)} kcal/ngày` : 'Để trống sẽ dùng khẩu phần tham chiếu'}</small>
                </label>
              </>}
            </div>;
          })}
        </fieldset>
        <button className="button button--primary" disabled={!diners.length || action.busy}>
          {action.busy ? 'Đang chọn món…' : result ? 'Gợi ý lại bữa này' : 'Gợi ý bữa ăn'}
        </button>
      </fieldset>
    </form>}
    {action.error && <p className="form-error" role="alert">{action.error}</p>}
    {result && <section className="household-results" aria-labelledby="household-result-heading">
      <div className="section-head"><div>
        <h2 id="household-result-heading">{mealLabels[result.mealType]} · {
          result.members.length === 1 && result.status === 'shared' ? 'Gợi ý theo hồ sơ' : resultLabels[result.status]
        }</h2>
        <p>Ngày {result.date.split('-').reverse().join('/')}</p>
      </div></div>
      {result.generatedBy === 'template' && <p role="status">AI đang gián đoạn. Đây là phương án từ danh mục. Bạn có thể gợi ý lại.</p>}
      {result.members.some((diner) => diner.items.length > 0) && (
        <div className="menu-evidence" role="note" aria-label="Cảnh báo dị ứng">
          <strong>Lưu ý an toàn dị ứng</strong>
          <p>Thành phần hoặc nguyên liệu chế biến có thể chứa thành phần dị ứng. Vui lòng kiểm tra trước khi sử dụng</p>
        </div>
      )}
      {result.members.map((diner) => {
        const status = logStatus[diner.memberId];
        const target = diner.targetKcal;
        const pct = target && diner.totals ? Math.round((diner.totals.kcal / target) * 100) : null;
        return <article className="panel menu-panel" key={diner.memberId}>
          <div className="household-diner-head">
            <h3>{people.find((person) => person.id === String(diner.memberId))?.name}</h3>
            {diner.totals && target && <span className="household-kcal-badge">
              Đạt {formatKcal(diner.totals.kcal)} / {formatKcal(target)} kcal (~{pct}%)
            </span>}
          </div>
          {diner.unavailableReason && <p role="status">{diner.unavailableReason}</p>}
          {diner.reasons?.length > 0 && <div className="household-reasons">
            <strong>Vì sao gợi ý bữa này?</strong>
            <ul>{diner.reasons.map((line, index) => <li key={index}>{line}</li>)}</ul>
          </div>}
          {diner.items.length > 0 && <ul className="menu-list">
            {diner.items.map((item) => <li key={item.dishId}>
              <details>
                <summary>{item.name} · {item.grams} g · {item.nutrition.kcal} kcal
                  {item.matchedTastes?.length > 0 && ` · Hợp vị ${item.matchedTastes.map((code) => tastes[code] ?? code).join(', ')}`}
                  {result.members.length > 1 && (item.shared ? ' · Món chung' : ' · Món riêng')}</summary>
                <NutritionFacts nutrition={item.nutrition} />
                {item.source.url && <a href={item.source.url} target="_blank" rel="noreferrer">
                  {item.source.name || 'Nguồn dinh dưỡng'}{item.source.recordId && ` · ${item.source.recordId}`}
                </a>}
              </details>
            </li>)}
          </ul>}
          {diner.items.length > 0 && <div className="household-diner-actions">
            {status?.state === 'saved' ? (
              <span role="status">Đã lưu vào <Link to="/nhat-ky">Nhật ký</Link>.</span>
            ) : (
              <button
                type="button"
                className="button button--secondary"
                disabled={status?.state === 'saving'}
                onClick={() => logDinerMeal(diner)}
              >
                {status?.state === 'saving' ? 'Đang lưu…' : 'Ghi nhận bữa này vào nhật ký'}
              </button>
            )}
            {status?.state === 'error' && <span className="form-error" role="alert">{status.message}</span>}
          </div>}
          {diner.totals && <><h4>Tổng khẩu phần</h4><NutritionFacts nutrition={diner.totals} /></>}
          <NutritionAdvice advice={diner.advice} />
        </article>;
      })}
      {result.totals && <section className="panel menu-panel"><h3>Tổng các khẩu phần của bữa</h3>
        <NutritionFacts nutrition={result.totals} />
        <p className="helper">Số liệu tham chiếu theo khẩu phần. Chỉ số nguồn bỏ trống dùng giá trị 0.</p>
      </section>}
    </section>}
  </div>;
}
