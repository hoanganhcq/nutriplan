import { useEffect, useId, useState } from 'react';
import familyPhoto from '../../../data/FE_images/an-gi-94-16715878747321412948503.jpg';
import ricePhoto from '../../../data/FE_images/db809eadd12d21eb61044e0f3bf7c9b7.jpeg';
import noodlesPhoto from '../../../data/FE_images/c73ecc27d2a9eaa735b1ee95304ba588.jpeg';
import homestylePhoto from '../../../data/FE_images/c9252e6c6cd289c588c3381bc77b1dfc.jpeg';
import colorfulPhoto from '../../../data/FE_images/fb86662148be855d931b37d6c1e5fcbe.jpeg';
import feastPhoto from '../../../data/FE_images/30be7d11a3ed6f6183354d1933fbb6c7.jpeg';
import '../styles/photography.css';

export const FOOD_PHOTOS = [
  { id: 'family', src: familyPhoto, alt: 'Mâm cơm có canh, bông cải xanh, cà rốt, thịt với dứa và đĩa kiwi, dâu tây.', title: 'Bữa cơm sum vầy', description: 'Một mâm cơm nhà với rau xanh, món mặn, canh và trái cây.', category: 'family', position: 'center 54%' },
  { id: 'rice', src: ricePhoto, alt: 'Các phần cơm với thịt gà, thịt thái lát, trứng luộc và rau củ trên bàn gỗ sáng.', title: 'Mỗi bát cơm, một hương vị', description: 'Những phần cơm kết hợp thịt, trứng và rau củ nhiều màu sắc.', category: 'rice', position: 'center 54%' },
  { id: 'noodles', src: noodlesPhoto, alt: 'Cơm chiên tôm trứng, đĩa đậu phụ, mì xào trứng và các bát canh trên bàn.', title: 'Đổi vị cho ngày mới', description: 'Cơm chiên, mì, đậu phụ và canh cho thêm ý tưởng vào bếp.', category: 'noodles', position: 'center 52%' },
  { id: 'homestyle', src: homestylePhoto, alt: 'Cơm, các bát mì với thịt, canh, măng và rau xanh bày trên bàn gỗ tối.', title: 'Thân quen vị cơm nhà', description: 'Những món cơm, mì và rau quen thuộc trên cùng một bàn ăn.', category: 'family', position: 'center 51%' },
  { id: 'colorful', src: colorfulPhoto, alt: 'Các bát cơm có thịt gà, thịt, đậu phụ, trứng và rau củ; bên cạnh là ngô, nấm, ớt chuông và cam.', title: 'Thêm sắc màu cho bữa ăn', description: 'Cảm hứng từ những bát cơm và nguyên liệu nhiều màu sắc.', category: 'rice', position: 'center 48%' },
  { id: 'feast', src: feastPhoto, alt: 'Mì hải sản, cơm với thịt và rau, cùng đĩa nguyên liệu bày trên bàn gỗ.', title: 'Khám phá thêm món mới', description: 'Một bàn ăn với mì, hải sản, cơm và nhiều loại rau củ.', category: 'noodles', position: 'center 50%' },
];

export function FoodPhoto({ variant = 'family', alt, className = '', loading = 'lazy', style, ...props }) {
  const photo = typeof variant === 'number'
    ? FOOD_PHOTOS[((variant % FOOD_PHOTOS.length) + FOOD_PHOTOS.length) % FOOD_PHOTOS.length]
    : FOOD_PHOTOS.find((item) => item.id === variant) || FOOD_PHOTOS[0];
  return <img {...props} src={photo.src} alt={alt ?? photo.alt} className={`np-food-photo ${className}`.trim()} loading={loading} decoding="async" style={{ objectPosition: photo.position, ...style }} />;
}

function PlaybackIcon({ paused }) {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">{paused ? <path d="m9 5 10 7-10 7V5Z" fill="currentColor" /> : <path d="M8 5v14M16 5v14" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />}</svg>;
}

export function FoodShowcase({ compact = false, className = '' }) {
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [hidden, setHidden] = useState(() => document.hidden);
  const [reducedMotion, setReducedMotion] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const carouselId = useId();
  const photo = FOOD_PHOTOS[active];
  const autoRunning = !paused && !hovered && !focused && !hidden && !reducedMotion;
  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const updatePreference = () => setReducedMotion(preference.matches);
    const updateVisibility = () => setHidden(document.hidden);
    preference.addEventListener('change', updatePreference);
    document.addEventListener('visibilitychange', updateVisibility);
    return () => {
      preference.removeEventListener('change', updatePreference);
      document.removeEventListener('visibilitychange', updateVisibility);
    };
  }, []);
  useEffect(() => {
    if (!autoRunning) return undefined;
    const timer = window.setInterval(() => setActive((current) => (current + 1) % FOOD_PHOTOS.length), 5500);
    return () => window.clearInterval(timer);
  }, [autoRunning, active]);
  const changePhoto = (nextIndex) => setActive((nextIndex + FOOD_PHOTOS.length) % FOOD_PHOTOS.length);
  return <section className={`np-photo-showcase${compact ? ' np-photo-showcase--compact' : ''} ${className}`.trim()} role="region" aria-roledescription="trình chiếu" aria-label="Cảm hứng bữa ăn NutriPlan" onMouseEnter={() => setHovered(true)} onMouseLeave={() => setHovered(false)} onFocusCapture={() => setFocused(true)} onBlurCapture={(event) => { if (!event.currentTarget.contains(event.relatedTarget)) setFocused(false); }}>
    <div className="np-photo-showcase__stage" id={carouselId} aria-live={autoRunning ? 'off' : 'polite'} aria-atomic="true">
      <figure className="np-photo-showcase__slide" key={photo.id}><FoodPhoto variant={photo.id} loading="eager" /><figcaption className="np-photo-showcase__caption"><span>CẢM HỨNG MỖI NGÀY</span><strong>{photo.title}</strong></figcaption></figure>
      <div className="np-photo-showcase__badge" aria-hidden="true">Góc bếp NutriPlan</div>
      <span className="np-photo-showcase__count" aria-hidden="true">{String(active + 1).padStart(2, '0')} / 06</span>
    </div>
    <div className="np-photo-showcase__toolbar">
      <div className="np-photo-showcase__dots" role="group" aria-label="Chọn ảnh bữa ăn">{FOOD_PHOTOS.map((item, index) => <button type="button" key={item.id} className={`np-photo-showcase__dot${index === active ? ' is-active' : ''}`} aria-label={`Xem ảnh ${index + 1}: ${item.title}`} aria-current={index === active ? 'true' : undefined} aria-controls={carouselId} onClick={() => changePhoto(index)}><span /></button>)}</div>
      <div className="np-photo-showcase__actions">
        <button type="button" className="np-photo-showcase__control np-photo-showcase__control--play" aria-label={reducedMotion ? 'Tự động chuyển ảnh đã tắt theo cài đặt giảm chuyển động' : paused ? 'Phát trình chiếu' : 'Tạm dừng trình chiếu'} title={reducedMotion ? 'Chế độ giảm chuyển động đang bật' : paused ? 'Phát trình chiếu' : 'Tạm dừng trình chiếu'} aria-controls={carouselId} disabled={reducedMotion} onClick={() => setPaused((value) => !value)}><PlaybackIcon paused={paused || reducedMotion} /></button>
        <button type="button" className="np-photo-showcase__control" aria-label="Ảnh bữa ăn trước" aria-controls={carouselId} onClick={() => changePhoto(active - 1)}>Trước</button>
        <button type="button" className="np-photo-showcase__control" aria-label="Ảnh bữa ăn tiếp theo" aria-controls={carouselId} onClick={() => changePhoto(active + 1)}>Tiếp</button>
      </div>
    </div>
  </section>;
}
