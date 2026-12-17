// Landing hero: step 1 of the guided flow (Brief -> Generate -> Edit & Export).
import { useEffect, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  Compass,
  FileCheck2,
  Home,
  LayoutTemplate,
  PencilRuler,
  ScrollText,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trees,
  Wand2,
} from 'lucide-react';
import { api } from '@/api/client';
import { useGenerate } from '@/hooks/useGenerate';
import { DEMO_BRIEFS } from '@/lib/demoBriefs';
import { useStore } from '@/state/store';
import type { Plan } from '@/types/plan';
import { BriefForm } from './BriefForm';
import { LibraryPicker } from './LibraryPicker';
import { MiniPlan } from './ui/MiniPlan';

const DEMO_ICONS = [Home, Trees, LayoutTemplate];

export function Landing() {
  const briefText = useStore((s) => s.briefText);
  const setBriefText = useStore((s) => s.setBriefText);
  const running = useStore((s) => s.gen.running);
  const generate = useGenerate();
  const [more, setMore] = useState<null | 'details' | 'library'>(null);
  const [heroPlan, setHeroPlan] = useState<Plan | null>(null);

  useEffect(() => {
    // Blueprint illustration: any library plan, fetched once.
    api
      .library()
      .then((items) => {
        const pick = items.find((i) => i.id.includes('sehan')) ?? items[0];
        return pick ? api.libraryPlan(pick.id) : null;
      })
      .then((r) => r && setHeroPlan(r.plan))
      .catch(() => undefined);
  }, []);

  const canGo = briefText.trim().length > 8 && !running;

  return (
    <div className="h-full w-full overflow-auto bg-paper">
      {/* Hero */}
      <section className="relative overflow-hidden bg-brand-ink text-white">
        <div className="blueprint-grid pointer-events-none absolute inset-0 opacity-60" />
        <div className="relative mx-auto grid max-w-6xl gap-10 px-6 pb-14 pt-12 lg:grid-cols-[1.25fr_1fr]">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs text-teal-100">
              <Compass className="h-3.5 w-3.5" />
              5 marla · Lahore · LDA Building &amp; Zoning Regulations
            </div>
            <h1 className="mt-5 text-4xl font-semibold leading-[1.1] tracking-tight md:text-[2.9rem]">
              Describe your home.
              <br />
              <span className="text-teal-300">Get a rule-checked floor plan</span> in seconds.
            </h1>
            <p className="mt-4 max-w-xl text-[15px] leading-relaxed text-teal-50/80">
              Type it the way you’d tell your naqsha-nawees — in English or Roman Urdu. NaqshaAI
              drafts the layout, checks every room against LDA rules and Pakistani home
              conventions, and lets you edit, cost and export it.
            </p>

            {/* Prompt box */}
            <div className="mt-7 rounded-2xl bg-white p-2 text-ink shadow-2xl shadow-black/30 ring-1 ring-black/5">
              <textarea
                className="block min-h-[112px] w-full resize-none rounded-xl border-0 px-4 py-3 text-[16px] leading-relaxed text-ink placeholder:text-ink-muted focus:outline-none focus:ring-0"
                placeholder="e.g. 5 marla, south facing, 3 bedrooms with attached master, drawing room near gate, car porch"
                value={briefText}
                onChange={(e) => setBriefText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && canGo) generate();
                }}
                aria-label="Describe your house"
              />
              <div className="flex flex-wrap items-center gap-2 border-t border-line px-2 pt-2">
                <button
                  className={`chip ${more === 'details' ? '!border-brand !text-brand' : ''}`}
                  onClick={() => setMore(more === 'details' ? null : 'details')}
                >
                  <SlidersHorizontal className="h-3.5 w-3.5" /> Plot &amp; rooms
                </button>
                <button
                  className={`chip ${more === 'library' ? '!border-brand !text-brand' : ''}`}
                  onClick={() => setMore(more === 'library' ? null : 'library')}
                >
                  <BookOpen className="h-3.5 w-3.5" /> Start from a library plan
                </button>
                <button
                  title="Ctrl + Enter"
                  className="btn-primary ml-auto !rounded-xl !px-5 !py-2.5 !text-[15px]"
                  disabled={!canGo}
                  onClick={() => generate()}
                >
                  <Sparkles className="h-4 w-4" />
                  Design my house
                </button>
              </div>
              {more && (
                <div className="mt-2 max-h-[340px] overflow-auto rounded-xl bg-surface-panel p-3">
                  {more === 'details' ? <BriefForm /> : <LibraryPicker />}
                </div>
              )}
            </div>

            {/* Demo briefs */}
            <div className="mt-7">
              <div className="mb-2 flex items-center gap-2 text-xs font-medium uppercase tracking-wider text-teal-100/70">
                <Wand2 className="h-3.5 w-3.5" /> One-click demo briefs
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                {DEMO_BRIEFS.map((d, i) => {
                  const Icon = DEMO_ICONS[i % DEMO_ICONS.length];
                  return (
                    <button
                      key={d.id}
                      data-demo={d.id}
                      disabled={running}
                      onClick={() => generate({ text: d.text, facing: d.facing })}
                      className="group rounded-xl border border-white/10 bg-white/[0.06] p-3.5 text-left transition hover:-translate-y-0.5 hover:border-teal-300/60 hover:bg-white/[0.1] disabled:opacity-50"
                    >
                      <div className="flex items-center justify-between">
                        <span className="grid h-8 w-8 place-items-center rounded-lg bg-teal-300/15 text-teal-200">
                          <Icon className="h-4 w-4" />
                        </span>
                        <ArrowRight className="h-4 w-4 text-teal-200/0 transition group-hover:text-teal-200" />
                      </div>
                      <div className="mt-2.5 text-sm font-semibold">{d.title}</div>
                      <div className="mt-0.5 text-xs leading-snug text-teal-50/70">{d.blurb}</div>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {d.tags.map((t) => (
                          <span key={t} className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] text-teal-50/80">
                            {t}
                          </span>
                        ))}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Blueprint illustration */}
          <div className="relative hidden items-center justify-center lg:flex">
            <div className="relative w-full max-w-[360px]">
              <div className="absolute -inset-6 rounded-[2rem] bg-teal-300/10 blur-2xl" />
              <div className="relative rounded-2xl border border-teal-200/20 bg-brand-ink/60 p-5 backdrop-blur">
                <div className="mb-3 flex items-center justify-between text-[11px] uppercase tracking-wider text-teal-100/70">
                  <span>Road side</span>
                  <span>25′ × 45′</span>
                </div>
                {heroPlan ? (
                  <MiniPlan plan={heroPlan} variant="blueprint" animate className="w-full" />
                ) : (
                  <div className="aspect-[25/45] w-full rounded border border-dashed border-teal-200/30" />
                )}
                <div className="mt-3 flex items-center gap-2 text-[11px] text-teal-100/80">
                  <ShieldCheck className="h-3.5 w-3.5 text-teal-300" />
                  Every rule checked by deterministic code, not the AI
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="mx-auto max-w-6xl px-6 py-10">
        <div className="grid gap-4 md:grid-cols-3">
          {[
            {
              icon: ScrollText,
              step: '1',
              title: 'Brief',
              text: 'Plain-language brief or a short form. Plot size, facing, bedrooms, sehan, servant quarter…',
            },
            {
              icon: Sparkles,
              step: '2',
              title: 'Generate',
              text: 'The AI drafts layouts; a rule engine scores them against LDA bylaws and home conventions. Three variants to compare.',
            },
            {
              icon: PencilRuler,
              step: '3',
              title: 'Edit & export',
              text: 'Drag and resize rooms with live re-checks, see it in 3D, estimate cost in PKR, export a PDF or share a link.',
            },
          ].map(({ icon: Icon, step, title, text }) => (
            <div key={title} className="rounded-2xl border border-line bg-white p-5">
              <div className="flex items-center gap-3">
                <span className="grid h-9 w-9 place-items-center rounded-xl bg-brand-50 text-brand">
                  <Icon className="h-[18px] w-[18px]" />
                </span>
                <span className="text-xs font-semibold text-ink-muted">STEP {step}</span>
              </div>
              <div className="mt-3 font-semibold text-ink">{title}</div>
              <p className="mt-1 text-sm leading-relaxed text-ink-soft">{text}</p>
            </div>
          ))}
        </div>
        <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-ink-muted">
          <span className="inline-flex items-center gap-1.5">
            <FileCheck2 className="h-3.5 w-3.5 text-brand" /> Rules stored as data (YAML) with clause references
          </span>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="h-3.5 w-3.5 text-brand" /> Unconfirmed bylaws shown as “Provisional”
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium text-amber-700">
            Pre-design aid — not an approved drawing
          </span>
        </div>
      </section>
    </div>
  );
}
