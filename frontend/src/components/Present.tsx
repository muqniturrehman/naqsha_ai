// Present: a full-screen showcase of the current design for clients and
// investors. Same plan, same checks: nothing here is computed differently
// from the editor; it is only laid out for presenting.
import { Suspense, lazy, useEffect, useMemo } from 'react';
import {
  Banknote,
  BedDouble,
  Bath,
  CheckCircle2,
  AlertTriangle,
  Ruler,
  ShieldCheck,
  Sofa,
  Loader2,
} from 'lucide-react';
import { useStore } from '@/state/store';
import { useEstimate } from '@/hooks/useEstimate';
import { fmtInt, fmtPkr } from '@/lib/money';
import { rooms as planRooms } from '@/lib/geometry';
import { PlanCanvas } from './PlanCanvas';
import { ScoreDial } from './Scorecard';
import { grade } from './ComplianceList';

const Scene3D = lazy(() =>
  import('./editor/Scene3D').then((m) => ({ default: m.Scene3D })),
);

export function Present() {
  const plan = useStore((s) => s.plan);
  const report = useStore((s) => s.report);
  const plot = useStore((s) => s.plot);
  const projectName = useStore((s) => s.projectName);
  const liveScore = useStore((s) => s.ui.liveScore);
  const genScore = useStore((s) => s.gen.final?.score ?? null);
  const tier = useStore((s) => s.ui.costTier);
  const { data: est } = useEstimate();
  const score = (liveScore ?? genScore)?.total ?? null;
  const select = useStore((s) => s.select);
  const highlight = useStore((s) => s.highlight);
  // A clean picture: no selection handles or rule highlights.
  useEffect(() => {
    select(null);
    highlight(null);
  }, [select, highlight]);

  const rooms = plan ? planRooms(plan) : [];
  const count = (types: string[]) => rooms.filter((r) => types.includes(r.type)).length;
  const beds = count(['bedroom', 'master_bedroom']);
  const baths = count(['bathroom', 'attached_bath']);
  const living = count(['drawing_room', 'tv_lounge', 'dining']);

  const checks = useMemo(() => {
    if (!report) return { legalPass: 0, legalAll: 0, advPass: 0, advAll: 0, issues: [] as string[], verifiedOk: true };
    const legal = report.legal.filter((f) => f.status !== 'not_applicable');
    const adv = report.recommendations.filter((f) => f.status !== 'not_applicable');
    const issues = [...report.legal, ...report.recommendations]
      .filter((f) => grade(f) === 'fail' || grade(f) === 'warn')
      .map((f) => f.rule_title);
    return {
      legalPass: legal.filter((f) => f.status === 'pass').length,
      legalAll: legal.length,
      advPass: adv.filter((f) => f.status === 'pass').length,
      advAll: adv.length,
      issues,
      verifiedOk: report.is_legally_compliant,
    };
  }, [report]);

  if (!plan) {
    return <div className="flex flex-1 items-center justify-center text-sm text-ink-muted">No design to present yet.</div>;
  }

  const sched = est?.schedule;
  const cost = est?.cost;

  return (
    <div className="min-w-0 flex-1 overflow-auto bg-[#f3f1ec]">
      {/* Hero band */}
      <div className="bg-gradient-to-br from-[#0b2e2b] via-[#0f4c45] to-[#0f766e] px-8 pb-24 pt-7 text-white">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-end justify-between gap-6">
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-[0.22em] text-teal-200/80">
              NaqshaAI design · {plot.width_ft}×{plot.depth_ft} ft · 5 marla · faces {plot.facing}
            </div>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">{projectName}</h1>
            <p className="mt-1 max-w-xl text-sm text-teal-50/80">
              Drafted by AI, checked rule-by-rule by deterministic code against LDA Building &amp;
              Zoning Regulations (values marked provisional until confirmed).
            </p>
          </div>
          <div className="flex gap-3">
            <HeroStat icon={<BedDouble className="h-4 w-4" />} label="Bedrooms" value={beds} />
            <HeroStat icon={<Bath className="h-4 w-4" />} label="Baths" value={baths} />
            <HeroStat icon={<Sofa className="h-4 w-4" />} label="Living" value={living} />
            <HeroStat
              icon={<Ruler className="h-4 w-4" />}
              label="Covered"
              value={sched ? `${fmtInt(sched.covered_area_sqft)} ft²` : '—'}
            />
          </div>
        </div>
      </div>

      <div className="mx-auto -mt-16 max-w-[1400px] space-y-5 px-8 pb-10">
        {/* 3D + plan */}
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
          <div className="relative h-[520px] overflow-hidden rounded-2xl border border-black/5 bg-white shadow-xl shadow-black/10 xl:col-span-3">
            <Suspense
              fallback={
                <div className="flex h-full items-center justify-center gap-2 text-sm text-ink-muted">
                  <Loader2 className="h-4 w-4 animate-spin" /> Loading 3D…
                </div>
              }
            >
              <Scene3D autoFly />
            </Suspense>
          </div>
          <div className="relative h-[520px] overflow-hidden rounded-2xl border border-black/5 bg-white shadow-xl shadow-black/10 xl:col-span-2">
            <div className="absolute left-4 top-3 z-10 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Ground floor plan
            </div>
            <div className="pointer-events-none h-full">
              <PlanCanvas />
            </div>
          </div>
        </div>

        {/* Key numbers */}
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-4">
          <Card>
            <div className="flex items-center gap-4">
              <ScoreDial score={score} size={104} />
              <div className="space-y-1.5 text-sm">
                <div className="flex items-center gap-1.5 font-semibold text-ink">
                  <ShieldCheck className="h-4 w-4 text-brand" /> Design score
                </div>
                <div className="text-ink-soft">
                  Legal rules: <b className="text-ink">{checks.legalPass}/{checks.legalAll}</b> pass
                </div>
                <div className="text-ink-soft">
                  Best practice: <b className="text-ink">{checks.advPass}/{checks.advAll}</b> pass
                </div>
                <div className={`text-xs font-medium ${checks.verifiedOk ? 'text-emerald-700' : 'text-fail'}`}>
                  {checks.verifiedOk ? 'Passes all verified LDA rules' : 'Fails a verified LDA rule'}
                </div>
              </div>
            </div>
          </Card>
          <Card>
            <Kicker icon={<Ruler className="h-3.5 w-3.5" />}>Areas</Kicker>
            {sched ? (
              <div className="mt-2 grid grid-cols-2 gap-3 text-sm">
                <Num label="Plot" value={`${fmtInt(sched.plot_area_sqft)} ft²`} />
                <Num label="Covered" value={`${fmtInt(sched.covered_area_sqft)} ft²`} />
                <Num label="Ground coverage" value={`${sched.coverage_pct.toFixed(1)}%`} />
                <Num label="FAR" value={sched.far.toFixed(2)} />
              </div>
            ) : (
              <Wait />
            )}
          </Card>
          <Card className="!bg-gradient-to-br !from-brand !to-brand-ink text-white">
            <Kicker icon={<Banknote className="h-3.5 w-3.5" />} light>
              Indicative cost · {tier}
            </Kicker>
            {cost ? (
              <>
                <div className="mt-2 text-3xl font-semibold tracking-tight">{fmtPkr(cost.total)}</div>
                <div className="mt-1 text-xs text-teal-50/80">
                  {fmtInt(cost.costed_area_sqft)} ft² × PKR {fmtInt(cost.rate_per_sqft)}/ft² · Lahore, {cost.as_of}
                </div>
                <div className="mt-2 text-xs text-teal-50/80">
                  Grey structure {fmtPkr(cost.grey_structure_total)} · Finishing {fmtPkr(cost.finishing_and_services)}
                </div>
              </>
            ) : (
              <Wait light />
            )}
          </Card>
          <Card>
            <Kicker icon={<CheckCircle2 className="h-3.5 w-3.5" />}>Open points</Kicker>
            {checks.issues.length === 0 ? (
              <div className="mt-2 text-sm text-emerald-700">No open issues.</div>
            ) : (
              <ul className="mt-2 space-y-1 text-[13px] text-ink-soft">
                {checks.issues.slice(0, 4).map((t) => (
                  <li key={t} className="flex gap-1.5">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" /> {t}
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        {/* Room schedule */}
        <Card>
          <Kicker icon={<Ruler className="h-3.5 w-3.5" />}>Room schedule</Kicker>
          {sched ? (
            <div className="mt-3 grid grid-cols-1 gap-x-8 gap-y-0 md:grid-cols-2 xl:grid-cols-3">
              {sched.rows.map((r) => (
                <div key={r.room_id} className="flex items-baseline justify-between border-b border-line py-1.5 text-sm">
                  <span className="font-medium text-ink">{r.name}</span>
                  <span className="tabular-nums text-ink-soft">
                    {r.size_ft_in} · {fmtInt(r.area_sqft)} ft²
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <Wait />
          )}
          <p className="mt-3 text-[11px] text-ink-muted">
            Pre-design aid — not an approved drawing. Costs are indicative Lahore thumb rules, not a BOQ.
          </p>
        </Card>
      </div>
    </div>
  );
}

function HeroStat({ icon, label, value }: { icon: React.ReactNode; label: string; value: React.ReactNode }) {
  return (
    <div className="min-w-[96px] rounded-xl border border-white/15 bg-white/10 px-3 py-2 backdrop-blur">
      <div className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-teal-100/80">
        {icon} {label}
      </div>
      <div className="mt-0.5 text-xl font-semibold tabular-nums">{value}</div>
    </div>
  );
}

function Card({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return <div className={`rounded-2xl border border-black/5 bg-white p-5 shadow-sm ${className}`}>{children}</div>;
}

function Kicker({ icon, children, light }: { icon: React.ReactNode; children: React.ReactNode; light?: boolean }) {
  return (
    <div
      className={`flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider ${
        light ? 'text-teal-100/80' : 'text-ink-muted'
      }`}
    >
      {icon} {children}
    </div>
  );
}

function Num({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-[11px] text-ink-muted">{label}</div>
      <div className="text-lg font-semibold tabular-nums text-ink">{value}</div>
    </div>
  );
}

function Wait({ light }: { light?: boolean }) {
  return (
    <div className={`mt-3 flex items-center gap-2 text-sm ${light ? 'text-teal-50/80' : 'text-ink-muted'}`}>
      <Loader2 className="h-4 w-4 animate-spin" /> Calculating…
    </div>
  );
}
