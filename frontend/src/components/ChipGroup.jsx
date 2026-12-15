import { useId } from 'react';
import './components.css';

/**
 * Nhóm lựa chọn nhiều giá trị dạng "chip" (bấm để chọn/bỏ chọn).
 * options: [{ value, label }]   value: string[]   onChange(nextValues)
 */
export default function ChipGroup({ label, hint, options, value = [], onChange, disabled = false, error }) {
  const id = useId();

  const toggle = (v) => {
    onChange(value.includes(v) ? value.filter((x) => x !== v) : [...value, v]);
  };

  return (
    <div className="field" role="group" aria-labelledby={`${id}-label`}>
      <span id={`${id}-label`} className="field__label">
        {label}
      </span>
      {hint && <p className="field__hint">{hint}</p>}
      <div className="chips">
        {options.map((o) => {
          const on = value.includes(o.value);
          return (
            <button
              key={o.value}
              type="button"
              className={`chip${on ? ' chip--on' : ''}`}
              aria-pressed={on}
              disabled={disabled}
              onClick={() => toggle(o.value)}
            >
              {o.label}
            </button>
          );
        })}
      </div>
      {error && <p className="field__error">{error}</p>}
    </div>
  );
}
