import { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Card } from '../../components';
import { useSession } from '../../hooks/sessionContext.js';
import { useResource } from '../../hooks/useResource.js';
import { service } from '../../services/nutriplan.js';
import { homeApi } from '../../services/homeApi.js';
import heroMealImg from '../../assets/hero-meal.jpg';
import baTrungMealImg from '../../assets/ba-trung-meal.jpg';
import ongThanhMealImg from '../../assets/ong-thanh-meal.jpg';
import './home.css';

const HERO_STACK_CARDS = [
  {
    id: 'family-tray',
    label: 'Bữa trưa gia đình',
    subheading: 'Mâm cơm Việt quen thuộc',
    image: heroMealImg,
    alt: 'Mâm cơm gia đình Việt gồm canh rau, cá kho, rau luộc và cơm trắng',
    floatTop: {
      eyebrow: 'Ước lượng năng lượng',
      value: '520',
      unit: 'kcal',
      meta: [
        { k: 'Đạm', v: '28g' },
        { k: 'Chất xơ', v: '9g' },
      ],
    },
    floatBottomLeft: {
      eyebrow: 'Kiểm soát natri',
      value: 'Trung bình',
      barPercent: 58,
      note: 'Nên ăn ít nước kho',
    },
    floatBottomRight: {
      eyebrow: 'Rau xanh',
      value: '42%',
      sub: 'Cân đối bữa trưa',
    },
  },
  {
    id: 'ba-trung-meal',
    label: 'Gợi ý ăn thanh đạm',
    subheading: 'Canh chua cá lóc & rau xanh',
    image: baTrungMealImg,
    alt: 'Bát canh chua thanh đạm ăn cùng cơm gia đình',
    floatTop: {
      eyebrow: 'Ước lượng năng lượng',
      value: '340',
      unit: 'kcal',
      meta: [
        { k: 'Đạm', v: '24g' },
        { k: 'Chất xơ', v: '8g' },
      ],
    },
    floatBottomLeft: {
      eyebrow: 'Lượng natri',
      value: 'Vừa phải',
      barPercent: 32,
      note: 'Phù hợp ăn nhạt',
    },
    floatBottomRight: {
      eyebrow: 'Kết cấu món',
      value: 'Mềm',
      sub: 'Dễ nhai, dễ tiêu',
    },
  },
  {
    id: 'ong-thanh-meal',
    label: 'Kiểm soát đường huyết',
    subheading: 'Cơm tấm & món ăn kèm',
    image: ongThanhMealImg,
    alt: 'Đĩa cơm tấm sườn nướng kèm rau củ trên bàn ăn',
    floatTop: {
      eyebrow: 'Ước lượng năng lượng',
      value: '610',
      unit: 'kcal',
      meta: [
        { k: 'Tinh bột', v: '68g' },
        { k: 'Đạm', v: '31g' },
      ],
    },
    floatBottomLeft: {
      eyebrow: 'Tải đường bột',
      value: 'Khá cao',
      barPercent: 78,
      note: 'Gợi ý bớt cơm, thêm rau',
    },
    floatBottomRight: {
      eyebrow: 'Khẩu phần rau',
      value: '18%',
      sub: 'Nên thêm rau luộc',
    },
  },
];

const STACK_INTERVAL_MS = 3500;
const STACK_TRANSITION_MS = 560;

function BenefitIcon({ type }) {
  if (type === 'camera') {
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M4 8.5A2.5 2.5 0 0 1 6.5 6h2l1.2-1.8A1.5 1.5 0 0 1 11 3.5h2a1.5 1.5 0 0 1 1.3.7L15.5 6h2A2.5 2.5 0 0 1 20 8.5v9a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 17.5v-9Z"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        <circle cx="12" cy="13" r="3.5" stroke="currentColor" strokeWidth="2" />
      </svg>
    );
  }
  if (type === 'family') {
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="9" cy="8.5" r="3.2" stroke="currentColor" strokeWidth="2" />
        <path
          d="M3.5 19c.6-3.1 2.7-4.8 5.5-4.8s4.9 1.7 5.5 4.8"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
        />
        <circle cx="16.8" cy="9.5" r="2.4" stroke="currentColor" strokeWidth="2" />
        <path
          d="M15.8 14.3c2.1.3 3.8 1.7 4.4 4.7"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </svg>
    );
  }
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" stroke="currentColor" strokeWidth="2" />
      <path d="M8 3v4M16 3v4M3.5 10h17" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
      <path d="M8.5 14.5h3M8.5 17.5h7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}

export default function HomePage() {
  const { session } = useSession();
  const family = useResource(service.getFamily);
  const diary = useResource(service.getDiary);
  const [overview, setOverview] = useState({ benefits: [], steps: [], faqs: [], safetyNotices: [] });
  const [openFaqId, setOpenFaqId] = useState('faq-doctor');
  const [activeCardIndex, setActiveCardIndex] = useState(0);
  const [exitingCardIndex, setExitingCardIndex] = useState(null);
  const [isStackPaused, setIsStackPaused] = useState(false);
  const transitionTimerRef = useRef(null);

  const advanceToCard = useCallback((nextIndex) => {
    setActiveCardIndex((current) => {
      const target =
        typeof nextIndex === 'number'
          ? nextIndex
          : (current + 1) % HERO_STACK_CARDS.length;
      if (target === current) return current;
      setExitingCardIndex(current);
      if (transitionTimerRef.current) window.clearTimeout(transitionTimerRef.current);
      transitionTimerRef.current = window.setTimeout(() => setExitingCardIndex(null), STACK_TRANSITION_MS);
      return target;
    });
  }, []);

  useEffect(() => {
    if (isStackPaused) return undefined;
    const intervalId = window.setInterval(() => advanceToCard(), STACK_INTERVAL_MS);
    return () => window.clearInterval(intervalId);
  }, [isStackPaused, advanceToCard]);

  useEffect(() => () => {
    if (transitionTimerRef.current) window.clearTimeout(transitionTimerRef.current);
  }, []);

  useEffect(() => {
    let active = true;
    homeApi.getHomeOverview().then((data) => {
      if (active) setOverview(data);
    });
    return () => {
      active = false;
    };
  }, []);

  const members = family.data ?? [];
  const entries = diary.data ?? [];

  return (
    <div className="home">
      <section className="home-hero" aria-labelledby="home-hero-title">
        <div className="home-hero__ambient" aria-hidden="true">
          <div className="home-hero__grid" />
          <div className="home-hero__glow" />
        </div>

        <div className="home-hero__inner">
          <div className="home-hero__content">
            <p className="home-hero__brand">
              <span className="home-hero__brand-nutri">Chào </span>
              <span className="home-hero__brand-plan">{session?.name || 'gia đình bạn'}</span>
            </p>
            <h1 id="home-hero-title" className="home-hero__title">
              Bữa cơm hợp thể trạng cho cả nhà.
            </h1>
            <p className="home-hero__subtitle">
              Chụp ảnh bữa ăn để nhận diện món Việt, tính dinh dưỡng, xem ý nghĩa & lời khuyên hoặc gợi ý món cho hôm nay.
            </p>
            <div className="home-hero__actions">
              <Button to="/chup-bua-an" variant="primary" size="lg" className="btn--pill home-hero__cta-primary">
                Chụp & nhận diện bữa ăn
              </Button>
              <Link to="/thuc-don/hom-nay" className="btn btn--secondary btn--lg btn--pill home-hero__cta-secondary">
                Hôm nay ăn gì?
              </Link>
            </div>
          </div>

          <div
            className="home-hero__stack-wrap"
            onMouseEnter={() => setIsStackPaused(true)}
            onMouseLeave={() => setIsStackPaused(false)}
          >
            <div
              className="home-hero__stack"
              role="region"
              aria-roledescription="carousel"
              aria-label="Ảnh minh họa phân tích bữa cơm gia đình"
            >
              {HERO_STACK_CARDS.map((card, index) => {
                const total = HERO_STACK_CARDS.length;
                const offset = (index - activeCardIndex + total) % total;
                const isFront = offset === 0;
                const isRising = isFront && exitingCardIndex !== null;
                const isExiting = index === exitingCardIndex;
                const cardClasses = [
                  'hero-stack-card',
                  `hero-stack-card--pos-${offset}`,
                  isRising ? 'hero-stack-card--rising' : '',
                  isExiting ? 'hero-stack-card--exiting' : '',
                ].filter(Boolean).join(' ');

                return (
                  <figure key={card.id} className={cardClasses} aria-hidden={!isFront} onClick={() => advanceToCard()}>
                    <div className="hero-stack-card__media">
                      <img src={card.image} alt={card.alt} className="hero-stack-card__img" />
                    </div>
                    <figcaption className="hero-stack-card__footer">
                      <span className="hero-stack-card__label">{card.label}</span>
                      <span className="hero-stack-card__title">{card.subheading}</span>
                    </figcaption>
                  </figure>
                );
              })}
              {(() => {
                const activeCard = HERO_STACK_CARDS[activeCardIndex];
                return (
                  <div key={activeCard.id} className="hero-float-layer" aria-hidden="true">
                    <div className="hero-float hero-float--tr">
                      <span className="hero-float__eyebrow">{activeCard.floatTop.eyebrow}</span>
                      <div className="hero-float__metric">
                        <strong>{activeCard.floatTop.value}</strong>
                        <span>{activeCard.floatTop.unit}</span>
                      </div>
                      <div className="hero-float__meta-row">
                        {activeCard.floatTop.meta.map((m) => (
                          <span key={m.k} className="hero-float__meta-item">{m.k} <b>{m.v}</b></span>
                        ))}
                      </div>
                    </div>
                    <div className="hero-float hero-float--bl">
                      <span className="hero-float__eyebrow">{activeCard.floatBottomLeft.eyebrow}</span>
                      <strong className="hero-float__val">{activeCard.floatBottomLeft.value}</strong>
                      <div className="hero-float__bar">
                        <span className="hero-float__bar-fill" style={{ width: `${activeCard.floatBottomLeft.barPercent}%` }} />
                      </div>
                      <span className="hero-float__note">{activeCard.floatBottomLeft.note}</span>
                    </div>
                    <div className="hero-float hero-float--br">
                      <span className="hero-float__eyebrow">{activeCard.floatBottomRight.eyebrow}</span>
                      <strong className="hero-float__val-lg">{activeCard.floatBottomRight.value}</strong>
                      <span className="hero-float__note">{activeCard.floatBottomRight.sub}</span>
                    </div>
                  </div>
                );
              })()}
            </div>
          </div>
        </div>
      </section>

      <section className="home-section" aria-labelledby="home-actions-title">
        <div className="home-section__header">
          <div>
            <h2 id="home-actions-title" className="home-section__title">Bắt đầu nhanh</h2>
            <p className="home-section__desc">Chọn một tính năng để theo dõi bữa ăn cho gia đình.</p>
          </div>
        </div>

        <div className="benefits-grid">
          <Card variant="featured" interactive className="action-card">
            <div className="action-card__top">
              <span className="action-card__icon action-card__icon--primary" aria-hidden="true">
                <BenefitIcon type="camera" />
              </span>
              <h3 className="action-card__title">Chụp & nhận diện bữa ăn</h3>
              <p className="action-card__desc">
                Tải ảnh món ăn để ước lượng khẩu phần, tính dinh dưỡng và nhận ý nghĩa bữa ăn kèm lời khuyên.
              </p>
            </div>
            <div className="action-card__footer">
              <Button to="/chup-bua-an" variant="primary" size="lg">Chọn ảnh bữa ăn</Button>
            </div>
          </Card>

          <Card interactive className="action-card">
            <div className="action-card__top">
              <span className="action-card__icon action-card__icon--neutral" aria-hidden="true">
                <BenefitIcon type="family" />
              </span>
              <h3 className="action-card__title">Hôm nay ăn gì?</h3>
              <p className="action-card__desc">
                Gợi ý nhanh món ăn cho người dùng dựa theo sở thích, bệnh lý, mục tiêu calo và dị ứng.
              </p>
            </div>
            <div className="action-card__footer">
              <Button to="/thuc-don/hom-nay" variant="secondary" size="lg">Hôm nay ăn gì?</Button>
            </div>
          </Card>

          <Card interactive className="action-card">
            <div className="action-card__top">
              <span className="action-card__icon action-card__icon--neutral" aria-hidden="true">
                <BenefitIcon type="calendar" />
              </span>
              <h3 className="action-card__title">Lập thực đơn theo ngày</h3>
              <p className="action-card__desc">
                Tạo thực đơn bữa sáng, trưa, tối theo hồ sơ thành viên và xuất bản PDF.
              </p>
            </div>
            <div className="action-card__footer">
              <Button to="/thuc-don" variant="secondary" size="lg">Mở thực đơn</Button>
            </div>
          </Card>
        </div>
      </section>

      <section className="home-section" aria-labelledby="home-family-title">
        <div className="home-section__header">
          <div>
            <h2 id="home-family-title" className="home-section__title">Gia đình & Nhật ký gần đây</h2>
            <p className="home-section__desc">
              Hiện có {members.length} thành viên và {entries.length} bữa ăn được ghi nhận trong hệ thống.
            </p>
          </div>
          <Button to="/gia-dinh" variant="secondary">Quản lý gia đình</Button>
        </div>

        <div className="section-grid">
          <Card as="section" className="panel">
            <div className="section-head">
              <h3>Thành viên trong nhà</h3>
              <Link className="text-link" to="/gia-dinh">Xem tất cả</Link>
            </div>
            {family.loading && <p className="helper">Đang tải danh sách thành viên…</p>}
            {!family.loading && members.length === 0 && (
              <p className="helper">Chưa có thành viên. <Link to="/gia-dinh">Thêm thành viên đầu tiên</Link>.</p>
            )}
            <div className="family-preview">
              {members.map((person) => (
                <Link to={`/gia-dinh/${person.id}`} className="person-mini" key={person.id}>
                  <span className="avatar" style={{ background: person.color }}>{person.avatar}</span>
                  <span><b>{person.name}</b><small>{person.relation}</small></span>
                </Link>
              ))}
            </div>
          </Card>

          <Card as="section" className="panel">
            <div className="section-head">
              <h3>Nhật ký bữa ăn gần đây</h3>
              <Link className="text-link" to="/nhat-ky">Mở nhật ký</Link>
            </div>
            {diary.loading && <p className="helper">Đang tải nhật ký…</p>}
            {!diary.loading && entries.length === 0 && (
              <p className="helper">Chưa có bữa ăn nào. <Link to="/chup-bua-an">Chụp bữa ăn đầu tiên</Link>.</p>
            )}
            <div className="recent-list">
              {entries.slice(0, 4).map((entry) => (
                <Link to={`/chup-bua-an?draft=${entry.id}`} className="recent-item" key={entry.id}>
                  <span><b>{entry.name}</b><small>{entry.meal} · {entry.date} · {entry.score}</small></span>
                </Link>
              ))}
            </div>
          </Card>
        </div>
      </section>

      <section id="cach-hoat-dong" className="steps-band" aria-labelledby="home-steps-title">
        <div>
          <h2 id="home-steps-title" className="home-section__title">3 bước sử dụng nhanh</h2>
          <p className="home-section__desc">Chữ rõ ràng, thao tác đơn giản trên cả máy tính và điện thoại.</p>
        </div>
        <ol className="steps-grid">
          {overview.steps.map((item) => (
            <li key={item.step} className="step-card">
              <span className="step-card__num">{item.step}</span>
              <h3 className="step-card__title">{item.title}</h3>
              <p className="step-card__desc">{item.description}</p>
            </li>
          ))}
        </ol>
      </section>

      <section id="cau-hoi-thuong-gap" className="faq-section" aria-labelledby="home-faq-title">
        <div>
          <h2 id="home-faq-title" className="home-section__title">Câu hỏi thường gặp</h2>
        </div>
        <div className="faq-list">
          {overview.faqs.map((faq) => {
            const isOpen = openFaqId === faq.id;
            return (
              <div key={faq.id} className="faq-item">
                <h3>
                  <button
                    type="button"
                    className="faq-item__trigger"
                    aria-expanded={isOpen}
                    onClick={() => setOpenFaqId((prev) => (prev === faq.id ? null : faq.id))}
                  >
                    <span>{faq.question}</span>
                  </button>
                </h3>
                {isOpen && (
                  <div className="faq-item__panel">
                    <p className="faq-item__answer">{faq.answer}</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      <section id="luu-y-an-toan" className="safety-band" aria-labelledby="home-safety-title">
        <div className="safety-band__head">
          <h2 id="home-safety-title" className="safety-band__title">Lưu ý khi sử dụng</h2>
        </div>
        <div className="safety-grid">
          {overview.safetyNotices.map((item) => (
            <div key={item.id} className="safety-item">
              <h3 className="safety-item__title">{item.title}</h3>
              <p className="safety-item__desc">{item.description}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
