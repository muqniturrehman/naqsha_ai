import { useEffect, useRef, useState } from 'react';
import { ApiCallError, api } from '@/api/client';
import { useStore } from '@/state/store';

const EXAMPLES = [
  '5 marla, south facing, 3 bedrooms with attached master, drawing room near gate, car porch',
  '5 marla north facing, 3 kamray, sehan bich mein, TV lounge, car porch',
  '5 marla east, 2 bedrooms, open kitchen with dining, drawing room, car porch',
  '5 marla west, 3 bedrooms (1 master attached), servant quarter at rear, car porch',
];

export function BriefText() {
  const briefText = useStore((s) => s.briefText);
  const setBriefText = useStore((s) => s.setBriefText);
  const setBrief = useStore((s) => s.setBrief);
  const setMissing = useStore((s) => s.setMissingFields);
  const parsing = useStore((s) => s.parsing);
  const setParsing = useStore((s) => s.setParsing);
  const [error, setError] = useState<string | null>(null);
  const debounceRef = useRef<number | null>(null);

  // Debounce parse: 600ms idle after typing.
  useEffect(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    if (!briefText.trim()) {
      setMissing([]);
      return;
    }
    debounceRef.current = window.setTimeout(async () => {
      setParsing(true);
      setError(null);
      try {
        const res = await api.parseBrief(briefText);
        const { raw_text: _ignore, ...toMerge } = res.brief;
        setBrief(toMerge);
        setMissing(res.missing_fields);
      } catch (e) {
        const msg = e instanceof ApiCallError ? e.message : String(e);
        setError(msg);
      } finally {
        setParsing(false);
      }
    }, 600);
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [briefText, setBrief, setMissing, setParsing]);

  return (
    <div className="space-y-2">
      <label className="label block">Describe your house</label>
      <textarea
        className="input min-h-[96px]"
        placeholder="e.g. 5 marla, south facing, 3 bedrooms with attached master, drawing room near gate, car porch"
        value={briefText}
        onChange={(e) => setBriefText(e.target.value)}
      />
      <div className="flex flex-wrap gap-1">
        {EXAMPLES.map((ex) => (
          <button key={ex} className="chip" onClick={() => setBriefText(ex)}>
            {ex.slice(0, 48)}
            {ex.length > 48 ? '…' : ''}
          </button>
        ))}
      </div>
      <div className="h-4 text-xs text-ink-muted">
        {parsing && 'Parsing…'}
        {error && <span className="text-fail">{error}</span>}
      </div>
    </div>
  );
}
