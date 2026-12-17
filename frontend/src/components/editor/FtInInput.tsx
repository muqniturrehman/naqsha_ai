import { useEffect, useState } from 'react';
import { parseFtIn } from '@/lib/ftin';
import { ftToFtIn } from '@/lib/format';

export function FtInInput({
  value,
  onChange,
  min,
  max,
  disabled,
  ariaLabel,
}: {
  value: number;
  onChange: (next: number) => void;
  min?: number;
  max?: number;
  disabled?: boolean;
  ariaLabel?: string;
}) {
  const [text, setText] = useState(() => ftToFtIn(value));
  const [err, setErr] = useState(false);

  useEffect(() => {
    setText(ftToFtIn(value));
    setErr(false);
  }, [value]);

  function commit() {
    const parsed = parseFtIn(text);
    if (parsed == null) {
      setErr(true);
      return;
    }
    let next = parsed;
    if (min != null) next = Math.max(min, next);
    if (max != null) next = Math.min(max, next);
    setErr(false);
    setText(ftToFtIn(next));
    if (Math.abs(next - value) > 1e-9) onChange(next);
  }

  return (
    <input
      aria-label={ariaLabel}
      disabled={disabled}
      className={`input ${err ? 'ring-2 ring-fail/40' : ''}`}
      value={text}
      onChange={(e) => setText(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
      }}
    />
  );
}
