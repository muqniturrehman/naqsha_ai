// Compliance panel. Each failing finding has two LLM-backed actions:
//   * Explain — plain-English explanation grounded in the rule's YAML.
//   * Suggest fixes — up to 3 pre-verified edit proposals; each proposal
//     becomes a pending-edit (goes through the normal Accept/Reject UI).
import { useMemo, useState } from 'react';
import { ApiCallError, api } from '@/api/client';
import { useStore } from '@/state/store';
import type { Finding, FixSuggestion } from '@/types/api';
import { AlertTriangle, CheckCircle2, CircleSlash, Crosshair, XCircle } from 'lucide-react';

export type Grade = 'pass' | 'warn' | 'fail' | 'na';

/** fail = verified rule at error severity; warn = provisional or minor. */
export function grade(f: Finding): Grade {
  if (f.status === 'pass') return 'pass';
  if (f.status !== 'fail') return 'na';
  return f.severity === 'error' && !f.provisional ? 'fail' : 'warn';
}

function statusIcon(f: Finding) {
  const g = grade(f);
  if (g === 'pass') return <CheckCircle2 className="mt-px h-4 w-4 shrink-0 text-pass" />;
  if (g === 'na') return <CircleSlash className="mt-px h-4 w-4 shrink-0 text-ink-muted" />;
  if (g === 'warn') return <AlertTriangle className="mt-px h-4 w-4 shrink-0 text-warn" />;
  return <XCircle className="mt-px h-4 w-4 shrink-0 text-fail" />;
}

export function Row({ f }: { f: Finding }) {
  const plan = useStore((s) => s.plan);
  const highlight = useStore((s) => s.highlight);
  const affected = useStore((s) => s.highlightedAffected);
  const nlSetPending = useStore((s) => s.nlSetPending);
  const readOnly = useStore((s) => s.ui.readOnly);
  const nAffected = f.affected?.room_ids?.length ?? 0;
  const isActive =
    affected && Object.keys(f.affected).length > 0 && affected === f.affected;

  const [open, setOpen] = useState(false);
  const [lang, setLang] = useState<'en' | 'ur' | 'roman-ur'>('en');
  const [explanation, setExplanation] = useState<string | null>(null);
  const [explainBusy, setExplainBusy] = useState(false);
  const [suggestBusy, setSuggestBusy] = useState(false);
  const [suggestions, setSuggestions] = useState<FixSuggestion[] | null>(null);
  const [rawCount, setRawCount] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function doExplain() {
    setExplainBusy(true);
    setError(null);
    try {
      const r = await api.explainFinding(f, lang);
      setExplanation(r.text);
    } catch (e) {
      setError(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setExplainBusy(false);
    }
  }

  async function doSuggest() {
    if (!plan) return;
    setSuggestBusy(true);
    setError(null);
    try {
      const r = await api.suggestFixes(plan, f);
      setSuggestions(r.suggestions);
      setRawCount(r.raw_proposals);
    } catch (e) {
      setError(e instanceof ApiCallError ? e.message : String(e));
    } finally {
      setSuggestBusy(false);
    }
  }

  function preview(sug: FixSuggestion) {
    if (!plan) return;
    nlSetPending({
      instruction: `Apply fix: ${sug.label}`,
      beforePlan: plan,
      afterPlan: sug.plan,
      diff: sug.diff,
      report: sug.report,
      tokens: { prompt: 0, completion: 0 },
      createdAt: Date.now(),
    });
  }

  const canAct = f.status === 'fail' && !readOnly;

  return (
    <li
      className={`space-y-1 rounded-md px-2 py-1.5 text-xs ${
        isActive ? 'bg-brand-soft/60' : 'hover:bg-surface-hover'
      }`}
      title={f.rule_id}
    >
      <div
        className="flex cursor-pointer items-start gap-2"
        onClick={() => {
          if (Object.keys(f.affected).length) {
            highlight(isActive ? null : f.affected);
          }
          setOpen((v) => !v);
        }}
      >
        {statusIcon(f)}
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-1">
            <span className="font-medium text-ink">{f.rule_title}</span>
            {nAffected > 0 && f.status === 'fail' && (
              <span
                className={`inline-flex items-center gap-0.5 rounded px-1 text-[10px] ${
                  isActive ? 'bg-brand text-white' : 'bg-surface-hover text-ink-soft'
                }`}
                title="Click to highlight on the plan"
              >
                <Crosshair className="h-2.5 w-2.5" />
                {nAffected} room{nAffected === 1 ? '' : 's'}
              </span>
            )}
            {f.provisional && (
              <span className="rounded bg-provisional/15 px-1 text-[10px] font-medium text-provisional">
                Provisional
              </span>
            )}
          </div>
          {f.status === 'fail' && (
            <div className="text-ink-soft">
              {f.message}
              {f.fix_hint && <span className="text-ink-muted"> — {f.fix_hint}</span>}
            </div>
          )}
          {f.status === 'pass' && f.measured != null && f.limit != null && (
            <div className="text-ink-muted">
              {String(f.measured)} {f.unit ?? ''} vs {String(f.limit)} {f.unit ?? ''}
            </div>
          )}
        </div>
      </div>

      {open && canAct && (
        <div className="mt-1 space-y-2 border-l-2 border-line pl-2">
          <div className="flex flex-wrap items-center gap-1">
            <button className="btn text-[11px]" disabled={explainBusy} onClick={doExplain}>
              {explainBusy ? 'Explaining…' : 'Explain'}
            </button>
            <select
              className="input !h-auto !w-auto !py-0.5 !text-[11px]"
              value={lang}
              onChange={(e) => setLang(e.target.value as typeof lang)}
              title="Explanation language"
            >
              <option value="en">English</option>
              <option value="roman-ur">Roman Urdu</option>
              <option value="ur">اردو</option>
            </select>
            {plan && (
              <button className="btn text-[11px]" disabled={suggestBusy} onClick={doSuggest}>
                {suggestBusy ? 'Thinking…' : 'Suggest fixes'}
              </button>
            )}
          </div>

          {error && <div className="text-fail">{error}</div>}

          {explanation && (
            <div className="whitespace-pre-wrap rounded border border-line bg-surface p-2 text-[11px] text-ink">
              {explanation}
            </div>
          )}

          {suggestions != null && (
            <div className="space-y-1 text-[11px]">
              {suggestions.length === 0 ? (
                <div className="text-ink-muted">
                  {rawCount && rawCount > 0
                    ? `No proposal survived verification (${rawCount} tried).`
                    : 'No proposals came back — try rephrasing or edit manually.'}
                </div>
              ) : (
                suggestions.map((s, i) => (
                  <div
                    key={i}
                    className="rounded border border-line bg-surface p-1.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-medium text-ink">{s.label}</span>
                      <button className="btn btn-primary text-[10px]" onClick={() => preview(s)}>
                        Preview
                      </button>
                    </div>
                    <div className="text-ink-muted">
                      {s.diff.modified_ids.length} modified
                      {s.diff.added_ids.length > 0 && `, +${s.diff.added_ids.length} added`}
                      {s.diff.removed_ids.length > 0 && `, -${s.diff.removed_ids.length} removed`}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      )}
    </li>
  );
}

export function ComplianceList() {
  const report = useStore((s) => s.report);

  const grouped = useMemo(() => {
    if (!report) return null;
    const bySort = (f: Finding) =>
      f.status === 'fail' ? 0 : f.status === 'not_applicable' ? 2 : 1;
    return {
      legal: [...report.legal].sort((a, b) => bySort(a) - bySort(b)),
      advice: [...report.recommendations].sort((a, b) => bySort(a) - bySort(b)),
    };
  }, [report]);

  if (!report) {
    return (
      <div className="text-xs text-ink-muted">
        Compliance will appear here once a plan loads.
      </div>
    );
  }

  const legalFails = report.legal_summary.failed;
  const includingProvisional = report.is_legally_compliant_including_provisional;
  const summaryText = report.is_legally_compliant
    ? includingProvisional
      ? 'Legally compliant'
      : `Legally compliant (${legalFails} provisional issue${legalFails === 1 ? '' : 's'})`
    : `${legalFails} legal issue${legalFails === 1 ? '' : 's'} to fix`;

  const summaryColor = report.is_legally_compliant
    ? includingProvisional
      ? 'text-pass'
      : 'text-provisional'
    : 'text-fail';

  return (
    <div className="flex flex-col gap-3">
      <div className={`text-sm font-medium ${summaryColor}`}>{summaryText}</div>

      <section>
        <div className="label">Legal requirements (LDA)</div>
        <ul className="mt-1 space-y-0.5">
          {grouped?.legal.map((f) => <Row key={f.rule_id} f={f} />)}
        </ul>
      </section>

      <section>
        <div className="label">Recommendations</div>
        <ul className="mt-1 space-y-0.5">
          {grouped?.advice.map((f) => <Row key={f.rule_id} f={f} />)}
        </ul>
      </section>
    </div>
  );
}
