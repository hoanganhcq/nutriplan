import './components.css';

const CONFIG = {
  good: {
    defaultLabel: 'Phù hợp',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeWidth="2" />
        <path
          d="M8.5 12.2 11 14.7 15.8 9.8"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    ),
  },
  warn: {
    defaultLabel: 'Ăn vừa phải',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M12 3.8 21 19.2H3L12 3.8Z"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
        />
        <path d="M12 9.5v4.2" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="12" cy="16.4" r="1.1" fill="currentColor" />
      </svg>
    ),
  },
  avoid: {
    defaultLabel: 'Nên tránh',
    icon: (
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <circle cx="12" cy="12" r="9.5" stroke="currentColor" strokeWidth="2" />
        <path
          d="m9.2 9.2 5.6 5.6m0-5.6-5.6 5.6"
          stroke="currentColor"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      </svg>
    ),
  },
};

/**
 * Nhãn mức phù hợp của món ăn — luôn hiển thị đồng thời màu trạng thái + biểu tượng + chữ.
 * level: 'good' | 'warn' | 'avoid'
 */
export default function SuitabilityBadge({ level = 'good', label, floating = false, className = '' }) {
  const item = CONFIG[level] ?? CONFIG.good;
  const classes = [
    'suitability-badge',
    `suitability-badge--${level}`,
    floating ? 'suitability-badge--floating' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <span className={classes}>
      {item.icon}
      <span>{label ?? item.defaultLabel}</span>
    </span>
  );
}
