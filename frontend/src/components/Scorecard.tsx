// Compliance scorecard: score dial, Legal vs Advice split, pass/warn/fail
// counts and the findings list. Clicking a finding highlights its rooms on
// the 2D canvas (and in 3D).
import { useMemo, useState } from 'react';
import { Gavel, Lightbulb, ShieldCheck, ShieldAlert } from 'lucide-react';
import { useStore } from '@/state/store';
import type { Finding } from '@/types/api';
import { grade, Row, type Grade } from './ComplianceList';

function count(fs: Finding[]) {
  const c: Record<Grade, number> = { pass: 0, warn: 0, fail: 0, na: 0 };
  fs.forEach((f) => c[grade(f)]++);
  return c;
}

export function ScoreDial({ score, size = 132 }: { score: number | null; size?: number }) {
  const r = 52;
  const C = 2 * Math.PI * r;
  const v = score == null ? 0 : Math.max(0, Math.min(100, score));
  const color = v >= 85 ? '#0d9488' : v >= 70 ? '#d97706' : '#dc2626';
  const label = v >= 85 ? 'Strong' : v >= 70 ? 'Fair' : 'Needs work';
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg viewBox="0 0 120 120" className="h-full w-full -rotate-90">
        <circle cx="60" cy="60" r={r} fill="none" stroke="#e7e5e4" strokeWidth="10" />
        <circle
          cx="60"
          cy="60"
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={C}
          strokeDashoffset={C * (1 - v / 100)}
          style={{ transition: 'stroke-dashoffset 900ms cubic-bezier(.2,.8,.2,1), stroke 300ms' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-3xl font-semibold tabular-nums tracking-tight text-ink" data-testid="score">
          {score == null ? '—' : Math.round(v)}
        </span>
        <span className="text-[10px] font-medium uppercase tracking-wider text-ink-muted">
          {score == null ? 'score' : label}
        </span>
      </div>
    </div>
  );
}

function Pill({ n, g }: { n: number; g: 'pass' | 'warn' | 'fail' }) {
  const cls =
    g === 'pass'
      ? 'bg-emerald-50 text-emerald-700'
      : g === 'warn'
        ? 'bg-amber-50 text-amber-700'
        : 'bg-red-50 text-red-700';
  return (
    <span className={`flex-1 rounded-md px-1.5 py-1 text-center ${cls}`}>
      <span className="block text-base font-semibold tabular-nums leading-none">{n}</span>
      <span className="text-[10px] uppercase tracking-wide">{g}</span>
    </span>
  );
}

export function Scorecard() {
  const report = useStore((s) => s.report);
  const liveScore = useStore((s) => s.ui.liveScore);
  const genScore = useStore((s) => s.gen.final?.score ?? null);
  const highlight = useStore((s) => s.highlight);
  const [filter, setFilter] = useState<'issues' | 'all'>('issues');

  const data = useMemo(() => {
    if (!report) return null;
    const legal = count(report.legal);
    const advice = count(report.recommendations);
    const order: Record<Grade, number> = { fail: 0, warn: 1, pass: 2, na: 3 };
    const sort = (fs: Finding[]) =>
      [...fs]
        .filter((f) => filter === 'all' || grade(f) === 'fail' || grade(f) === 'warn')
        .sort((a, b) => order[grade(a)] - order[grade(b)]);
    return { legal, advice, legalList: sort(report.legal), adviceList: sort(report.recommendations) };
  }, [report, filter]);

  if (!report || !data) {
    return <div className="p-4 text-sm text-ink-muted">The scorecard appears once a plan loads.</div>;
  }
  const score = (liveScore ?? genScore)?.total ?? null;
  const verdictOk = report.is_legally_compliant;

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-4">
        <ScoreDial score={score} />
        <div className="min-w-0 flex-1 space-y-1.5">
          <div
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ${
              verdictOk ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
            }`}
          >
            {verdictOk ? <ShieldCheck className="h-3.5 w-3.5" /> : <ShieldAlert className="h-3.5 w-3.5" />}
            {verdictOk ? 'Passes verified LDA rules' : 'Fails a verified LDA rule'}
          </div>
          {!report.is_legally_compliant_including_provisional && (
            <p className="text-[11px] leading-snug text-ink-soft">
              Some <span className="font-medium text-provisional">Provisional</span> bylaws are
              flagged — their clause values are not yet confirmed from LDA BZR 2019.
            </p>
          )}
          <p className="text-[11px] text-ink-muted">Score is computed by code, not the AI.</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        {(
          [
            ['Legal · LDA', Gavel, data.legal],
            ['Advice', Lightbulb, data.advice],
          ] as const
        ).map(([title, Icon, c]) => (
          <div key={title} className="rounded-xl border border-line bg-white p-2.5">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-ink">
              <Icon className="h-3.5 w-3.5 text-brand" /> {title}
            </div>
            <div className="flex gap-1">
              <Pill n={c.pass} g="pass" />
              <Pill n={c.warn} g="warn" />
              <Pill n={c.fail} g="fail" />
            </div>
          </div>
        ))}
      </div>

      <div className="flex items-center justify-between">
        <div className="flex rounded-lg bg-surface-hover p-0.5 text-xs">
          {(['issues', 'all'] as const).map((k) => (
            <button
              key={k}
              onClick={() => setFilter(k)}
              className={`rounded-md px-2.5 py-1 capitalize ${filter === k ? 'bg-white font-medium shadow-sm' : 'text-ink-soft'}`}
            >
              {k === 'issues' ? 'Issues only' : 'All checks'}
            </button>
          ))}
        </div>
        <button className="text-[11px] text-ink-muted hover:text-ink" onClick={() => highlight(null)}>
          Clear highlight
        </button>
      </div>

      {(
        [
          ['Legal requirements (LDA)', data.legalList],
          ['Recommendations', data.adviceList],
        ] as const
      ).map(([title, list]) => (
        <section key={title}>
          <div className="label mb-1">{title}</div>
          {list.length === 0 ? (
            <div className="rounded-md bg-emerald-50/60 px-2 py-1.5 text-xs text-emerald-700">
              No issues here.
            </div>
          ) : (
            <ul className="space-y-0.5">
              {list.map((f) => (
                <Row key={f.rule_id} f={f} />
              ))}
            </ul>
          )}
        </section>
      ))}
      <p className="text-[10px] text-ink-muted">
        Warn = provisional rule or minor issue · Fail = verified rule at error level. Tip: click a
        finding to highlight the rooms involved.
      </p>
    </div>
  );
}
