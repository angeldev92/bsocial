import { useId } from 'react';

interface SwitchProps {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
  hint?: string;
  disabled?: boolean;
}

export function Switch({ checked, onChange, label, hint, disabled }: SwitchProps) {
  const id = useId();
  return (
    <div className="flex items-start justify-between gap-4 py-2">
      <div>
        <label htmlFor={id} className="text-sm font-medium">
          {label}
        </label>
        {hint ? <p className="mt-0.5 text-xs text-muted">{hint}</p> : null}
      </div>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative h-6 w-11 shrink-0 rounded-full border transition ${
          checked ? 'bg-[color:var(--primary)]' : 'bg-surface-2'
        } disabled:opacity-50`}
      >
        <span
          className={`absolute top-[3px] rounded-full bg-white shadow transition-all ${
            checked ? 'start-[22px]' : 'start-[3px]'
          }`}
          style={{ height: 16, width: 16 }}
        />
      </button>
    </div>
  );
}
