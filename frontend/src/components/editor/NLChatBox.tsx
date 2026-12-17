// Chat-style command box for natural-language edits.
//
// Sits in the LeftPanel. Sends an instruction + the current plan + report
// to /plans/nl-edit, then either:
//   * stashes a `pendingEdit` in the store (Accept / Reject shown as a
//     banner over the canvas by PendingEditBanner);
//   * surfaces the LLM's clarifying question in-line here;
//   * shows an error without touching the plan.
import { useRef, useState } from 'react';
import { ApiCallError, api } from '@/api/client';
import { useStore } from '@/state/store';

const PLACEHOLDERS = [
  'make the kitchen bigger',
  'move drawing room next to the gate',
  'add a store under the stairs',
  'kitchen ko lounge se door karo',
];

const MAX_CHARS = 1000;

export function NLChatBox() {
  const plan = useStore((s) => s.plan);
  const report = useStore((s) => s.report);
  const nl = useStore((s) => s.nl);
  const nlStart = useStore((s) => s.nlStart);
  const nlSetPending = useStore((s) => s.nlSetPending);
  const nlSetClarify = useStore((s) => s.nlSetClarify);
  const nlSetError = useStore((s) => s.nlSetError);
  const nlClear = useStore((s) => s.nlClear);
  const [text, setText] = useState('');
  const placeholder = useRef(
    PLACEHOLDERS[Math.floor(Math.random() * PLACEHOLDERS.length)],
  );

  const disabled = !plan || nl.busy;

  async function submit() {
    if (!plan) return;
    const instruction = text.trim();
    if (!instruction) return;
    if (instruction.length > MAX_CHARS) {
      nlSetError(`Instruction is ${instruction.length} characters; limit is ${MAX_CHARS}.`);
      return;
    }
    nlStart();
    try {
      const r = await api.nlEdit(plan, instruction, report);
      if (r.status === 'edit' && r.plan && r.diff && r.report) {
        nlSetPending({
          instruction,
          beforePlan: plan,
          afterPlan: r.plan,
          diff: r.diff,
          report: r.report,
          tokens: r.tokens,
          createdAt: Date.now(),
        });
        setText('');
      } else if (r.status === 'clarify' && r.clarifying_question) {
        nlSetClarify(r.clarifying_question, r.tokens);
      } else {
        nlSetError(r.error ?? 'The assistant did not return a valid edit.');
      }
    } catch (e) {
      const msg = e instanceof ApiCallError ? e.message : String(e);
      nlSetError(msg);
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <div className="label">Ask the assistant</div>
        {nl.log.length > 0 && (
          <span className="text-[10px] text-ink-muted">{nl.log.length} turn{nl.log.length === 1 ? '' : 's'}</span>
        )}
      </div>

      <textarea
        className="input min-h-[62px] resize-y text-xs"
        value={text}
        placeholder={plan ? placeholder.current : 'Generate or load a plan first.'}
        maxLength={MAX_CHARS + 50}
        disabled={disabled}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            submit();
          }
        }}
      />

      <div className="flex items-center justify-between gap-2">
        <span className="text-[10px] text-ink-muted">
          Ctrl+Enter sends · English or Roman Urdu
        </span>
        <button
          className="btn btn-primary"
          disabled={disabled || !text.trim()}
          onClick={submit}
        >
          {nl.busy ? 'Thinking…' : 'Send'}
        </button>
      </div>

      {nl.clarifyingQuestion && (
        <div className="rounded border border-provisional/40 bg-provisional/10 p-2 text-xs text-ink">
          <div className="mb-1 font-medium text-provisional">Needs clarification</div>
          <p>{nl.clarifyingQuestion}</p>
          <button className="mt-1 text-[11px] text-ink-muted hover:text-ink" onClick={nlClear}>
            Dismiss
          </button>
        </div>
      )}

      {nl.error && (
        <div className="rounded border border-fail/40 bg-fail/10 p-2 text-xs text-fail">
          {nl.error}
          <button className="ml-2 text-[11px] text-ink-muted hover:text-ink" onClick={nlClear}>
            Dismiss
          </button>
        </div>
      )}

      {nl.pending && (
        <div className="rounded border border-brand/50 bg-brand/5 p-2 text-xs">
          Edit ready — review the diff on the canvas and Accept / Reject.
        </div>
      )}
    </div>
  );
}
