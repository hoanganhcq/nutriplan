import { useCallback, useEffect, useRef, useState } from 'react';
import { Button, Card, SuitabilityBadge } from '../../components';
import { homeApi } from '../../services/homeApi.js';
import heroMealImg from '../../assets/hero-meal.jpg';
import baTrungMealImg from '../../assets/ba-trung-meal.jpg';
import ongThanhMealImg from '../../assets/ong-thanh-meal.jpg';
import './home.css';

const HERO_STACK_CARDS = [
  {
    id: 'family-tray',
    label: 'Bữa trưa gia đình',
    subheading: 'Mâm cơm 4 món quen thuộc',
    image: heroMealImg,
    alt: 'Mâm cơm gia đình Việt gồm canh rau nấu tôm, cá kho tộ, rau củ luộc và cơm trắng',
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
      eyebrow: 'Mức độ mặn',
      value: 'Trung bình',
      barPercent: 58,
      note: 'Nên ăn ít nước kho',
    },
    floatBottomRight: {
      eyebrow: 'Tỉ lệ rau xanh',
      value: '42%',
      sub: 'Cân đối bữa trưa',
    },
  },
  {
    id: 'ba-trung-meal',
    label: 'Hồ sơ Bà Trung, 66 tuổi',
    subheading: 'Canh chua tôm giá đỗ',
    image: baTrungMealImg,
    alt: 'Bát canh chua tôm nấu cùng giá đỗ, đậu bắp và rau thơm trên bàn gỗ sáng',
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
      value: 'Thấp (0,9g)',
      barPercent: 28,
      note: 'Hợp chế độ ăn nhạt',
    },
    floatBottomRight: {
      eyebrow: 'Kết cấu món',
      value: 'Mềm',
      sub: 'Dễ nhai, dễ tiêu',
    },
  },
  {
    id: 'ong-thanh-meal',
    label: 'Hồ sơ Ông Thanh, 70 tuổi',
    subheading: 'Cơm tấm sườn nướng',
    image: ongThanhMealImg,
    alt: 'Đĩa cơm tấm sườn nướng kèm dưa leo, cà chua và đồ chua trên bàn gỗ sáng',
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
      note: 'Gợi ý bớt nửa phần cơm',
    },
    floatBottomRight: {
      eyebrow: 'Khẩu phần rau',
      value: '18%',
      sub: 'Nên thêm 1 đĩa rau luộc',
    },
  },
];

const STACK_INTERVAL_MS = 2000;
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
  const [overview, setOverview] = useState({
    benefits: [],
    familyMembers: [],
    steps: [],
    faqs: [],
    safetyNotices: [],
  });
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
      if (transitionTimerRef.current) {
        window.clearTimeout(transitionTimerRef.current);
      }
      transitionTimerRef.current = window.setTimeout(() => {
        setExitingCardIndex(null);
      }, STACK_TRANSITION_MS);
      return target;
    });
  }, []);

  useEffect(() => {
    if (isStackPaused) return undefined;
    const intervalId = window.setInterval(() => {
      advanceToCard();
    }, STACK_INTERVAL_MS);
    return () => {
      window.clearInterval(intervalId);
    };
  }, [isStackPaused, advanceToCard]);

  useEffect(() => {
    return () => {
      if (transitionTimerRef.current) {
        window.clearTimeout(transitionTimerRef.current);
      }
    };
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

  const toggleFaq = (id) => {
    setOpenFaqId((prev) => (prev === id ? null : id));
  };

  return (
    <div className="home">
      {/* 1. Hero nền sáng tối giản, chuyên nghiệp + bộ ảnh xếp chồng */}
      <section className="home-hero" aria-labelledby="home-hero-title">
        <div className="home-hero__ambient" aria-hidden="true">
          <div className="home-hero__grid" />
          <div className="home-hero__glow" />
        </div>

        <div className="home-hero__inner">
          <div className="home-hero__content">
            <p className="home-hero__brand" aria-hidden="true">
              <span className="home-hero__brand-nutri">Nutri</span>
              <span className="home-hero__brand-plan">Plan</span>
            </p>
            <h1 id="home-hero-title" className="home-hero__title">
              Bữa cơm hợp thể trạng cho cả nhà.
            </h1>
            <p className="home-hero__subtitle">
              Chụp mâm cơm để xem đánh giá từng món và gợi ý thực đơn 3 ngày.
            </p>
            <div className="home-hero__actions">
              <Button
                to="/register"
                variant="primary"
                size="lg"
                className="btn--pill home-hero__cta-primary"
              >
                Tạo tài khoản miễn phí
              </Button>
              <a
                href="#cach-hoat-dong"
                className="btn btn--secondary btn--lg btn--pill home-hero__cta-secondary"
              >
                Xem cách dùng
              </a>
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
                ]
                  .filter(Boolean)
                  .join(' ');

                return (
                  <figure
                    key={card.id}
                    className={cardClasses}
                    aria-hidden={!isFront}
                    onClick={() => advanceToCard()}
                  >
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

              {/* Các thẻ phân tích dinh dưỡng nhấp nhô bên ngoài khung ảnh (không icon, không cảnh báo) */}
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
                          <span key={m.k} className="hero-float__meta-item">
                            {m.k} <b>{m.v}</b>
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="hero-float hero-float--bl">
                      <span className="hero-float__eyebrow">{activeCard.floatBottomLeft.eyebrow}</span>
                      <strong className="hero-float__val">{activeCard.floatBottomLeft.value}</strong>
                      <div className="hero-float__bar">
                        <span
                          className="hero-float__bar-fill"
                          style={{ width: `${activeCard.floatBottomLeft.barPercent}%` }}
                        />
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

            <div className="home-hero__stack-dots" role="tablist" aria-label="Chọn thẻ bữa ăn minh họa">
              {HERO_STACK_CARDS.map((card, index) => {
                const isActive = index === activeCardIndex;
                return (
                  <button
                    key={card.id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    aria-label={`Xem thẻ ${index + 1}: ${card.subheading}`}
                    className={`home-hero__dot${isActive ? ' home-hero__dot--active' : ''}`}
                    onClick={() => advanceToCard(index)}
                  />
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* 2. Hai thẻ hành động chính */}
      <section className="home-section" aria-labelledby="home-actions-title">
        <div className="home-section__header">
          <div>
            <h2 id="home-actions-title" className="home-section__title">
              Bắt đầu nhanh
            </h2>
            <p className="home-section__desc">
              Kiểm tra ngay một bữa cơm hoặc lập gợi ý thực đơn cho 3 ngày tới.
            </p>
          </div>
        </div>

        <div className="home-actions-grid">
          <Card variant="featured" interactive className="action-card">
            <div className="action-card__top">
              <span className="action-card__icon action-card__icon--primary" aria-hidden="true">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none">
                  <path
                    d="M4 8.5A2.5 2.5 0 0 1 6.5 6h2l1.2-1.8A1.5 1.5 0 0 1 11 3.5h2a1.5 1.5 0 0 1 1.3.7L15.5 6h2A2.5 2.5 0 0 1 20 8.5v9a2.5 2.5 0 0 1-2.5 2.5h-11A2.5 2.5 0 0 1 4 17.5v-9Z"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinejoin="round"
                  />
                  <circle cx="12" cy="13" r="3.5" stroke="currentColor" strokeWidth="2" />
                </svg>
              </span>
              <h3 className="action-card__title">Tải ảnh bữa ăn</h3>
              <p className="action-card__desc">
                Chọn ảnh mâm cơm có sẵn trên máy để xem mức phù hợp của từng món theo hồ sơ mỗi
                người.
              </p>
            </div>
            <div className="action-card__footer">
              <Button to="/chup-bua-an" variant="primary" size="lg">
                Chọn ảnh từ máy
              </Button>
            </div>
          </Card>

          <Card interactive className="action-card">
            <div className="action-card__top">
              <span className="action-card__icon action-card__icon--neutral" aria-hidden="true">
                <svg width="28" height="28" viewBox="0 0 24 24" fill="none">
                  <rect x="3.5" y="5" width="17" height="15.5" rx="2.5" stroke="currentColor" strokeWidth="2" />
                  <path d="M8 3v4M16 3v4M3.5 10h17" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                  <path d="M8.5 14.5h3M8.5 17.5h7" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                </svg>
              </span>
              <h3 className="action-card__title">Gợi ý thực đơn 3 ngày</h3>
              <p className="action-card__desc">
                Gợi ý sẵn bữa sáng, trưa, tối cho 3 ngày với món Việt quen thuộc, hợp chế độ ăn của
                ông bà.
              </p>
            </div>
            <div className="action-card__footer">
              <Button to="/thuc-don" variant="secondary" size="lg">
                Lập thực đơn 3 ngày
              </Button>
            </div>
          </Card>
        </div>
      </section>

      {/* 3. Khối Lợi ích */}
      <section className="home-section" aria-labelledby="home-benefits-title">
        <div>
          <h2 id="home-benefits-title" className="home-section__title">
            Thiết kế cho bữa cơm gia đình Việt
          </h2>
          <p className="home-section__desc">
            Gọn nhẹ cho người chăm sóc, chữ to dễ đọc cho người lớn tuổi.
          </p>
        </div>

        <div className="benefits-grid">
          {overview.benefits.map((item) => (
            <div key={item.id} className="benefit-item">
              <span className="benefit-item__icon">
                <BenefitIcon type={item.icon} />
              </span>
              <h3 className="benefit-item__title">{item.title}</h3>
              <p className="benefit-item__desc">{item.description}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 4. Thẻ thành viên gia đình (Bà Trung 66 tuổi, Ông Thanh 70 tuổi) */}
      <section className="home-section" aria-labelledby="home-family-title">
        <div className="home-section__header">
          <div>
            <h2 id="home-family-title" className="home-section__title">
              Đánh giá riêng cho từng người trong nhà
            </h2>
            <p className="home-section__desc">
              Cùng một mâm cơm nhưng mỗi người có thể ăn khác nhau tùy thể trạng.
            </p>
          </div>
          <Button to="/gia-dinh" variant="secondary">
            Quản lý hồ sơ
          </Button>
        </div>

        <div className="family-grid">
          {overview.familyMembers.map((member) => (
            <Card key={member.id} interactive as="article" className="member-card">
              <div className="member-card__photo-wrap">
                <img
                  src={member.sampleDish.image}
                  alt={member.sampleDish.imageAlt}
                  className="member-card__photo"
                />
                <div className="member-card__badge-overlay">
                  <SuitabilityBadge
                    level={member.sampleDish.suitability}
                    label={member.sampleDish.suitabilityLabel}
                    floating
                  />
                </div>
                <span className="member-card__dish-tag">{member.sampleDish.name}</span>
              </div>

              <div className="member-card__body">
                <div className="action-card__top">
                  <div className="member-card__head">
                    <h3 className="member-card__name">
                      {member.name}, {member.age} tuổi
                    </h3>
                    <span className="member-card__relation">{member.relation}</span>
                  </div>

                  <p className="member-card__summary">{member.careSummary}</p>

                  <p className="member-card__dish-note">{member.sampleDish.note}</p>

                  <ul className="member-card__tags" aria-label={`Lưu ý ăn uống của ${member.name}`}>
                    {member.eatingNotes.map((note) => (
                      <li key={note} className="member-card__tag">
                        {note}
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="member-card__actions">
                  <Button to="/chup-bua-an" variant="primary">
                    Kiểm tra bữa cho {member.name}
                  </Button>
                  <Button to="/gia-dinh" variant="subtle">
                    Hồ sơ
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      </section>

      {/* 5. Ba bước cách hoạt động */}
      <section id="cach-hoat-dong" className="steps-band" aria-labelledby="home-steps-title">
        <div>
          <h2 id="home-steps-title" className="home-section__title">
            3 bước kiểm tra bữa ăn
          </h2>
          <p className="home-section__desc">
            Dễ dùng trên máy tính, chữ rõ ràng, chỉ cần bấm chọn.
          </p>
        </div>

        <ol className="steps-grid">
          {overview.steps.map((item) => (
            <li key={item.step} className="step-card">
              <span className="step-card__num" aria-label={`Bước ${item.step}`}>
                {item.step}
              </span>
              <h3 className="step-card__title">{item.title}</h3>
              <p className="step-card__desc">{item.description}</p>
            </li>
          ))}
        </ol>

        <div className="steps-legend" aria-label="Quy ước mức phù hợp của món ăn">
          <span className="steps-legend__label">Mức phù hợp:</span>
          <SuitabilityBadge level="good" label="Phù hợp" />
          <SuitabilityBadge level="warn" label="Ăn vừa phải" />
          <SuitabilityBadge level="avoid" label="Nên tránh" />
        </div>
      </section>

      {/* 6. Câu hỏi thường gặp (FAQ) */}
      <section id="cau-hoi-thuong-gap" className="faq-section" aria-labelledby="home-faq-title">
        <div>
          <h2 id="home-faq-title" className="home-section__title">
            Câu hỏi thường gặp
          </h2>
          <p className="home-section__desc">
            Những thắc mắc phổ biến trước khi dùng NutriPlan cho gia đình.
          </p>
        </div>

        <div className="faq-list">
          {overview.faqs.map((faq) => {
            const isOpen = openFaqId === faq.id;
            const panelId = `${faq.id}-panel`;
            return (
              <div key={faq.id} className="faq-item">
                <h3>
                  <button
                    type="button"
                    className="faq-item__trigger"
                    aria-expanded={isOpen}
                    aria-controls={panelId}
                    onClick={() => toggleFaq(faq.id)}
                  >
                    <span>{faq.question}</span>
                    <span className="faq-item__chevron" aria-hidden="true">
                      <svg width="18" height="18" viewBox="0 0 24 24" fill="none">
                        <path
                          d="m6 9 6 6 6-6"
                          stroke="currentColor"
                          strokeWidth="2.2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                      </svg>
                    </span>
                  </button>
                </h3>
                {isOpen && (
                  <div id={panelId} className="faq-item__panel">
                    <p className="faq-item__answer">{faq.answer}</p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* 7. Khối kêu gọi đăng ký */}
      <section className="cta-band" aria-labelledby="home-cta-title">
        <div className="cta-band__text">
          <h2 id="home-cta-title" className="cta-band__title">
            Lưu hồ sơ ăn uống cho cả nhà
          </h2>
          <p className="cta-band__desc">
            Tạo tài khoản miễn phí để lưu lưu ý ăn uống của ông bà và xem lại nhật ký bữa ăn bất cứ
            lúc nào.
          </p>
        </div>
        <div className="cta-band__actions">
          <Button to="/register" variant="primary" size="lg">
            Tạo tài khoản
          </Button>
          <Button to="/login" variant="secondary" size="lg">
            Đăng nhập
          </Button>
        </div>
      </section>

      {/* 8. Khối lưu ý: hỗ trợ không thay bác sĩ, ước lượng, chỉ lưu khi đồng ý */}
      <section id="luu-y-an-toan" className="safety-band" aria-labelledby="home-safety-title">
        <div className="safety-band__head">
          <span className="safety-band__icon" aria-hidden="true">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
              <path
                d="M12 3 5 6v6c0 4.5 3 7.8 7 9 4-1.2 7-4.5 7-9V6l-7-3Z"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinejoin="round"
              />
              <path d="M12 8.5v4.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
              <circle cx="12" cy="16" r="1" fill="currentColor" />
            </svg>
          </span>
          <h2 id="home-safety-title" className="safety-band__title">
            Lưu ý khi sử dụng
          </h2>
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
