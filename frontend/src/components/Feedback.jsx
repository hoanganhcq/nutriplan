import { useEffect, useId, useRef } from 'react';
import { createPortal } from 'react-dom';

export function Notice({ message, onClose }) {
  const closeRef = useRef(onClose);
  closeRef.current = onClose;
  useEffect(() => {
    if (!message) return undefined;
    const timer = setTimeout(() => closeRef.current(), 2000);
    return () => clearTimeout(timer);
  }, [message]);
  return createPortal(<div className="toast-region" role="status" aria-atomic="true">
    {message && <div className="toast" key={message}>{message}</div>}
  </div>, document.body);
}

export function ResourceState({ loading, error, empty, onRetry }) {
  if (loading) return <div className="state" role="status">Đang tải dữ liệu…</div>;
  if (error) return <div className="state state--error" role="alert">{error} <button type="button" className="text-button" onClick={onRetry}>Thử lại</button></div>;
  if (empty) return <div className="state">Chưa có dữ liệu. Hãy thêm mục đầu tiên để bắt đầu.</div>;
  return null;
}

export function Modal({ title, children, onClose, className = '' }) {
  const modalRef = useRef(null);
  const closeRef = useRef(onClose);
  const titleId = useId();
  closeRef.current = onClose;
  useEffect(() => {
    const previousFocus = document.activeElement;
    (modalRef.current?.querySelector('input:not(:disabled), select:not(:disabled), textarea:not(:disabled)') || modalRef.current)?.focus({ preventScroll: true });
    const onKey = (event) => {
      if (event.key === 'Escape') closeRef.current();
      if (event.key !== 'Tab') return;
      const focusable = [...modalRef.current.querySelectorAll('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href]')];
      if (!focusable.length) { event.preventDefault(); modalRef.current.focus(); return; }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('keydown', onKey); if (previousFocus?.isConnected) previousFocus.focus({ preventScroll: true }); };
  }, []);
  return createPortal(<div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <section ref={modalRef} className={`modal ${className}`} role="dialog" aria-modal="true" aria-labelledby={titleId} tabIndex={-1}>
      <div className="modal__head"><h2 id={titleId}>{title}</h2><button type="button" className="icon-button" onClick={onClose} aria-label="Đóng">×</button></div>
      <div className="modal__body">{children}</div>
    </section>
  </div>, document.body);
}
