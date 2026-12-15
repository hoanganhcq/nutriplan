import { useState } from 'react';
import HouseholdMealPage from './HouseholdMealPage.jsx';
import MenuPage from './MenuPage.jsx';

export default function TodayMealsPage() {
  const [mode, setMode] = useState('meal');
  const [openedDay, setOpenedDay] = useState(false);

  function chooseMode(next) {
    setMode(next);
    if (next === 'day') setOpenedDay(true);
  }

  return <div className="page menu-page">
    <header className="page-top">
      <div><h1>Gợi ý thực đơn</h1><p>Gợi ý một bữa cho cả nhà hoặc lên thực đơn trọn ngày.</p></div>
    </header>
    <div className="meal-planning-modes" role="group" aria-label="Chọn cách lên món">
      <button type="button" className={`button button--${mode === 'meal' ? 'primary' : 'outline'}`}
        aria-pressed={mode === 'meal'} aria-controls="meal-suggestions" onClick={() => chooseMode('meal')}>Gợi ý một bữa</button>
      <button type="button" className={`button button--${mode === 'day' ? 'primary' : 'outline'}`}
        aria-pressed={mode === 'day'} aria-controls="day-planning" onClick={() => chooseMode('day')}>Thực đơn cả ngày</button>
    </div>
    <div id="meal-suggestions" hidden={mode !== 'meal'}><HouseholdMealPage /></div>
    <div id="day-planning" hidden={mode !== 'day'}>{openedDay && <MenuPage />}</div>
  </div>;
}
