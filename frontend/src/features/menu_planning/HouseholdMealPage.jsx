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

export default function HouseholdMealPage() {
  const family = useResource(service.getFamily);
  const action = useAction();
  const [mealType, setMealType] = useState('lunch');
  const [selected, setSelected] = useState({});
  const [result, setResult] = useState(null);
  const [seenDishes, setSeenDishes] = useState([]);
  const people = family.data ?? [];
  const diners = people.filter((person) => Object.hasOwn(selected, person.id));

  function toggle(person) {
    setResult(null);
    setSeenDishes([]);
    setSelected((previous) => {
      const next = { ...previous };
      if (Object.hasOwn(next, person.id)) delete next[person.id];
      else next[person.id] = profileTastes(person);
      return next;
    });
  }

  function changeTaste(id, taste) {
    setResult(null);
    setSeenDishes([]);
    setSelected((previous) => ({
      ...previous,
      [id]: previous[id].includes(taste)
        ? previous[id].filter((value) => value !== taste)
        : [...previous[id], taste],
    }));
  }

  async function suggest(event) {
    event.preventDefault();
    const exclude = result ? seenDishes : [];
    const response = await action.run(() => service.suggestMeal(mealType,
      diners.map((person) => ({ memberId: Number(person.id), tastes: selected[person.id] })),
      exclude));
    if (response) {
      setResult(response);
      const picked = response.members.flatMap((m) => m.items.map((i) => i.dishId));
      setSeenDishes((prev) => [...new Set([...(result ? prev : []), ...picked])].slice(-24));
    }
  }

  return <div className="page menu-page">
    <header className="page-top">
      <div><h1>Hôm nay ăn gì?</h1><p>{dateFormat.format(new Date())}</p></div>
      <Link className="text-link" to="/thuc-don">Thực đơn cả ngày</Link>
    </header>
    <ResourceState loading={family.loading} error={family.error} onRetry={family.refresh} />
    {family.data?.length === 0 && <p>Thêm người ăn trong <Link to="/gia-dinh">Gia đình</Link> để bắt đầu.</p>}
    {people.length > 0 && <form className="panel menu-panel household-menu-form" onSubmit={suggest}>
      <fieldset disabled={action.busy}>
        <label>Bữa muốn gợi ý<select value={mealType} onChange={(event) => {
          setMealType(event.target.value);
          setResult(null);
          setSeenDishes([]);
        }}>{meals.map((meal) => <option key={meal} value={meal}>{mealLabels[meal]}</option>)}</select></label>
        <fieldset><legend>Ai sẽ ăn bữa này?</legend>
          {people.map((person) => {
            const checked = Object.hasOwn(selected, person.id);
            const health = [...(person.conditions ?? []).map((key) => conditionLabels[key]),
              ...(person.allergies ?? []).map((key) => allergyLabels[key] && `Dị ứng ${allergyLabels[key]}`)].filter(Boolean);
            return <div className="household-diner" key={person.id}>
              <label><input type="checkbox" checked={checked} onChange={() => toggle(person)} /> {person.name}</label>
              {checked && <>
                {health.length > 0 && <small>{health.join(' · ')}</small>}
                <div role="group" aria-label={`Khẩu vị của ${person.name}`} className="household-tastes">
                  {Object.entries(tastes).map(([code, name]) => <label key={code}>
                    <input type="checkbox" checked={selected[person.id].includes(code)}
                      onChange={() => changeTaste(person.id, code)} /> {name}
                  </label>)}
                </div>
                {selected[person.id].length === 0 && <small>Chưa ưu tiên vị nào.</small>}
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
      {result.members.map((diner) => <article className="panel menu-panel" key={diner.memberId}>
        <h3>{people.find((person) => person.id === String(diner.memberId))?.name}</h3>
        {diner.unavailableReason && <p role="status">{diner.unavailableReason}</p>}
        {diner.items.length > 0 && <ul className="menu-list">
          {diner.items.map((item) => <li key={item.dishId}>
            <details>
              <summary>{item.name} · {item.grams} g · {item.nutrition.kcal} kcal
                {result.members.length > 1 && (item.shared ? ' · Món chung' : ' · Món riêng')}</summary>
              <NutritionFacts nutrition={item.nutrition} />
              {item.source.url && <a href={item.source.url} target="_blank" rel="noreferrer">
                {item.source.name || 'Nguồn dinh dưỡng'}{item.source.recordId && ` · ${item.source.recordId}`}
              </a>}
            </details>
          </li>)}
        </ul>}
        {diner.totals && <><h4>Tổng khẩu phần</h4><NutritionFacts nutrition={diner.totals} /></>}
        <NutritionAdvice advice={diner.advice} />
      </article>)}
      {result.totals && <section className="panel menu-panel"><h3>Tổng các khẩu phần của bữa</h3>
        <NutritionFacts nutrition={result.totals} />
        <p className="helper">Số liệu tham chiếu theo khẩu phần. Chỉ số nguồn bỏ trống dùng giá trị 0.</p>
      </section>}
    </section>}
  </div>;
}
