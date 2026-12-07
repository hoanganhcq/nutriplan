import { useId, useState } from 'react';
import { Link } from 'react-router-dom';
import { useApp } from '../state/context.js';

export function Icon({ name = 'leaf', size = 22, ...rest }) {
  const paths = {
    leaf: <><path d="M20 4C11 3 4 7 5 14c1 7 13 7 15-10Z" /><path d="m4 21 11-11M10 14v-4m0 4h4" /></>,
    plus: <path d="M12 5v14M5 12h14" />,
    family: <><circle cx="9" cy="8" r="3" /><path d="M3 21v-3a6 6 0 0 1 12 0v3m2-16a3 3 0 0 1 0 6m1 4a5 5 0 0 1 3 5" /></>,
    plate: <><circle cx="12" cy="12" r="8" /><circle cx="12" cy="12" r="4" /><path d="M1 3v7m22-7v18M1 14v7" /></>,
    calendar: <><rect x="3" y="5" width="18" height="16" rx="3" /><path d="M7 3v4m10-4v4M3 11h18m-14 4h2m4 0h2" /></>,
    camera: <><path d="m8 5 1-2h6l1 2h4a2 2 0 0 1 2 2v12H2V7a2 2 0 0 1 2-2Z" /><circle cx="12" cy="12" r="4" /></>,
    arrow: <path d="M4 12h16m-6-6 6 6-6 6" />,
    check: <path d="m5 12 4 4L19 6" />,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    shield: <><path d="m12 2 8 3v6c0 6-8 11-8 11S4 17 4 11V5Z" /><path d="m8 11 3 3 5-6" /></>,
    home: <><path d="m3 10 9-7 9 7v11H3Z" /><path d="M9 21v-8h6v8" /></>,
    undo: <><path d="M4 11h10a6 6 0 0 1 0 12M4 11l5-5m-5 5 5 5" /></>,
    lock: <><rect x="5" y="10" width="14" height="11" rx="2" /><path d="M8 10V6a4 4 0 0 1 8 0v4" /></>,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>{paths[name] || paths.leaf}</svg>;
}

export function PageHeading({ eyebrow, title, description, action }) {
  return <div className="page-heading"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{description && <p className="muted">{description}</p>}</div>{action}</div>;
}
export function Notice({ kind = 'info', children }) { return children ? <div className={`notice notice--${kind}`} role={kind === 'error' ? 'alert' : 'status'}>{children}</div> : null; }
export function EmptyState({ title, children, action, icon = 'leaf' }) { return <div className="empty-state"><span className="icon-tile"><Icon name={icon} size={28} /></span><h3>{title}</h3><p className="muted">{children}</p>{action}</div>; }
export function Button({ variant = 'primary', children, className = '', ...props }) { return <button className={`btn btn--${variant} ${className}`} {...props}>{children}</button>; }
export function LinkButton({ to, children, secondary = false }) { return <Link className={`btn btn--${secondary ? 'secondary' : 'primary'} button-link`} to={to}>{children}</Link>; }
export function Field({ label, as: Tag = 'input', children, className = '', ...props }) { const id = useId(); return <div className={`field ${className}`}><label htmlFor={id}>{label}</label><Tag id={id} className="input" {...props}>{children}</Tag></div>; }
export function Nutrition({ values = {} }) {
  const entries = [['Năng lượng', values.kcal ?? values.energyKcal, 'kcal'], ['Đạm', values.proteinG, 'g'], ['Tinh bột', values.carbG, 'g'], ['Chất béo', values.fatG, 'g']];
  return <div className="nutrition-grid">{entries.map(([label, value, unit]) => <div key={label}><span>{label}</span><strong>{value == null ? '—' : Math.round(value * 10) / 10}<small>{unit}</small></strong></div>)}</div>;
}
export function NeedHousehold() { return <EmptyState icon="family" title="Bắt đầu với gia đình của bạn" action={<LinkButton to="/gia-dinh">Tạo gia đình <Icon name="arrow" size={18} /></LinkButton>}>Tạo một gia đình và thêm thành viên để sử dụng chức năng này.</EmptyState>; }
export function useAction() {
  const app = useApp();
  const [busy, setBusy] = useState(false); const [error, setError] = useState(''); const [notice, setNotice] = useState('');
  async function run(work) { setBusy(true); setError(''); setNotice(''); try { return await work(); } catch (failure) { app?.track('error_shown'); setError(failure.message || 'Chưa thực hiện được yêu cầu.'); return undefined; } finally { setBusy(false); } }
  return { busy, error, notice, run, setError, setNotice };
}
