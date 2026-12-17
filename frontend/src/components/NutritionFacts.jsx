import { nutrients } from '../services/api.js';

const labels = {
  ...nutrients,
  satFatG: 'Chất béo bão hòa',
  sugarG: 'Đường tổng',
  addedSugarG: 'Đường bổ sung',
  fiberG: 'Chất xơ',
  sodiumMg: 'Natri',
  potassiumMg: 'Kali',
  phosphorusMg: 'Phospho',
};
const numberFormat = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 4 });
const alertLabels = { avoid: 'Tránh', caution: 'Cần lưu ý', info: 'Tham khảo' };

export function NutritionFacts({ nutrition, expanded = true }) {
  if (!nutrition) return null;
  const extra = Object.entries(nutrition.extraNutrients || {});
  return <>
    <dl className="meal-totals">{Object.entries(labels).map(([key, label]) => {
      const value = nutrition[key];
      const resolved = value == null ? 0 : value;
      const unit = key === 'kcal' ? 'kcal' : key.endsWith('Mg') ? 'mg' : 'g';
      return <div key={key}><dt>{label}</dt><dd>{`${numberFormat.format(resolved)} ${unit}`}</dd></div>;
    })}</dl>
    {expanded && extra.length > 0 && <details className="nutrition-extra">
      <summary>Vitamin, khoáng chất và các chỉ số khác</summary>
      <dl className="meal-totals">{extra.map(([id, { label, unit, value }]) =>
        <div key={id}><dt>{label}</dt><dd>{numberFormat.format(value)} {unit}</dd></div>,
      )}</dl>
    </details>}
  </>;
}

export function NutritionAdvice({ advice, names = {} }) {
  if (!advice?.length) return null;
  return <ul className="nutrition-advice" aria-label="Lời khuyên và nguồn">
    {advice.map(({ adviceId, text, severity, source, dishId, dishNames }) => {
      const label = dishNames?.length ? dishNames.join(', ') : (dishId && names[dishId]);
      return <li key={`${adviceId}-${dishId ?? ''}`}>
        <span className={`nutrition-advice__tag nutrition-advice__tag--${severity}`}>{alertLabels[severity]}</span>
        {label && <strong> {label}</strong>}
        <p>{text}</p>
        <small><code>{adviceId}</code> · <a href={source.url} target="_blank" rel="noreferrer">{source.title}</a>
          {source.locator && <> · {source.locator}</>}</small>
      </li>;
    })}
  </ul>;
}
