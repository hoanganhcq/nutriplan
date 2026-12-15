import HouseholdMealPage from './HouseholdMealPage.jsx';
import MenuPage from './MenuPage.jsx';

export default function TodayMealsPage() {
  return <div className="page menu-page">
    <header className="page-top">
      <div><h1>Gợi ý thực đơn</h1><p>Gợi ý 3 bữa 1 ngày cho cả nhà.</p></div>
    </header>
    <MenuPage />
    <hr className="menu-section-divider" />
    <HouseholdMealPage />
  </div>;
}
