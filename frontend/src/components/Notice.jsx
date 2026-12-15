import './components.css';

/** Khối thông báo. tone: info | success | warning | error */
export default function Notice({ tone = 'info', title, children, actions, ...rest }) {
  const role = tone === 'error' ? 'alert' : 'status';
  return (
    <div className={`notice notice--${tone}`} role={role} {...rest}>
      <div className="notice__body">
        {title && <p className="notice__title">{title}</p>}
        {children && <div className="notice__text">{children}</div>}
      </div>
      {actions && <div className="notice__actions">{actions}</div>}
    </div>
  );
}
