import { FoodShowcase } from './FoodPhotography.jsx';
import familyTable from '../../../data/FE_images/OIP (1).webp';
import familyPicnic from '../../../data/FE_images/OIP (2).webp';
import familyKitchen from '../../../data/FE_images/OIP (3).webp';
import familyLunch from '../../../data/FE_images/download (1).webp';
import familyDinner from '../../../data/FE_images/download.webp';

const photos = [
  { id: 'family-table', src: familyTable, alt: 'Gia đình nhiều thế hệ cùng dùng bữa và trò chuyện quanh bàn ăn.', title: 'Bữa cơm là nơi trở về' },
  { id: 'family-picnic', src: familyPicnic, alt: 'Bố mẹ và hai con cùng ăn trong buổi dã ngoại trên bãi cỏ.', title: 'Cùng nhau tạo thêm kỷ niệm' },
  { id: 'family-kitchen', src: familyKitchen, alt: 'Bố mẹ và hai con cùng nâng ly tại bàn ăn trong căn bếp.', title: 'Niềm vui từ những điều giản dị' },
  { id: 'family-lunch', src: familyLunch, alt: 'Gia đình bốn người trò chuyện trong bữa ăn với món ăn và nước cam.', title: 'Chăm chút cho người thương' },
  { id: 'family-dinner', src: familyDinner, alt: 'Bố mẹ và hai con cùng dùng bữa tối với rau, canh và món mặn.', title: 'Gắn kết qua từng bữa ăn' },
];

export default function FamilyShowcase() {
  return <FoodShowcase compact photos={photos} label="Khoảnh khắc gia đình NutriPlan"
    badge="Gia đình NutriPlan" kicker="CÙNG NHAU MỖI NGÀY" />;
}
