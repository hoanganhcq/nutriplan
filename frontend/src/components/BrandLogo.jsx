import { useId } from 'react';
import { Link } from 'react-router-dom';

export function NutriPlanLogo({ size = 46, className = 'layout__brand-svg' }) {
  const uid = useId().replace(/:/g, '');
  const appleOuterId = `${uid}-apple-outer`;
  const appleInnerId = `${uid}-apple-inner`;
  const leafLeftId = `${uid}-leaf-left`;
  const leafRightId = `${uid}-leaf-right`;

  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={appleOuterId} x1="8" y1="16" x2="56" y2="54" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#654918" />
          <stop offset="48%" stopColor="#B84B14" />
          <stop offset="100%" stopColor="#E65C14" />
        </linearGradient>
        <linearGradient id={appleInnerId} x1="14" y1="22" x2="52" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#F06A14" />
          <stop offset="55%" stopColor="#F99B32" />
          <stop offset="100%" stopColor="#FDE3A7" />
        </linearGradient>
        <linearGradient id={leafLeftId} x1="18" y1="4" x2="32" y2="18" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#468B1E" />
          <stop offset="100%" stopColor="#74B72E" />
        </linearGradient>
        <linearGradient id={leafRightId} x1="32" y1="16" x2="46" y2="4" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#5CA226" />
          <stop offset="100%" stopColor="#8CC63F" />
        </linearGradient>
      </defs>

      <path
        d="M31.5 16.5C29.5 9.5 23.5 5 17 5.5C18.5 12 24 16.5 31.5 16.5Z"
        fill={`url(#${leafLeftId})`}
      />
      <path
        d="M32.5 16.5C34.5 9.5 40.5 4.5 47.5 5C46 11.8 40 16.5 32.5 16.5Z"
        fill={`url(#${leafRightId})`}
      />
      <path
        d="M32 19.5V14"
        stroke="#4D7E21"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path
        d="M32 58C29.2 58 26.8 56.6 23.8 54C14.8 46.2 8 37.8 8 27.5C8 19.6 14 14.5 21 14.5C25.6 14.5 29.4 16.8 32 19.8C34.6 16.8 38.4 14.5 43 14.5C50 14.5 56 19.6 56 27.5C56 37.8 49.2 46.2 40.2 54C37.2 56.6 34.8 58 32 58Z"
        fill={`url(#${appleOuterId})`}
      />
      <path
        d="M32 53.2C29.8 53.2 27.9 52 25.5 49.9C17.9 43.3 12.6 36.4 12.6 27.8C12.6 22.3 16.7 18.8 21.5 18.8C25.5 18.8 29.1 21 32 24.4C34.9 21 38.5 18.8 42.5 18.8C47.3 18.8 51.4 22.3 51.4 27.8C51.4 36.4 46.1 43.3 38.5 49.9C36.1 52 34.2 53.2 32 53.2Z"
        fill={`url(#${appleInnerId})`}
      />
      <circle cx="32" cy="31" r="4.6" fill="#FFFFFF" />
      <path
        d="M22.2 47.6C22.8 41.2 26.6 37.4 32 37.4C37.4 37.4 41.2 41.2 41.8 47.6C38.7 50.6 35.4 53.2 32 53.2C28.6 53.2 25.3 50.6 22.2 47.6Z"
        fill="#FFFFFF"
      />
    </svg>
  );
}

export default function BrandLink({ to = '/', className = '' }) {
  const classes = ['layout__brand', className].filter(Boolean).join(' ');
  return (
    <Link to={to} className={classes} aria-label="NutriPlan — Ăn lành mạnh - Sống an vui">
      <NutriPlanLogo />
      <span className="layout__brand-text">
        <span className="layout__brand-name">
          <span className="layout__brand-nutri">Nutri</span>
          <span className="layout__brand-plan">Plan</span>
        </span>
        <span className="layout__brand-tagline">Ăn lành mạnh - Sống an vui</span>
      </span>
    </Link>
  );
}

