// Collapsible left panel: an icon rail + one panel at a time.
import type { ComponentType } from 'react';
import {
  Banknote,
  BookOpen,
  ChevronsLeft,
  MessageSquareText,
  RefreshCw,
  Ruler,
  ScrollText,
  ShieldCheck,
} from 'lucide-react';
import { useGenerate } from '@/hooks/useGenerate';
import { useStore, type LeftTab } from '@/state/store';
import { AreaPanel } from './AreaPanel';
import { BriefForm } from './BriefForm';
import { CostPanel } from './CostPanel';
import { LibraryPicker } from './LibraryPicker';
import { Scorecard } from './Scorecard';
import { NLChatBox } from './editor/NLChatBox';

const TABS: { id: LeftTab; label: string; icon: ComponentType<{ className?: string }>; edit?: boolean }[] = [
  { id: 'checks', label: 'Scorecard', icon: ShieldCheck },
  { id: 'areas', label: 'Areas', icon: Ruler },
  { id: 'cost', label: 'Cost', icon: Banknote },
  { id: 'ai', label: 'AI edit', icon: MessageSquareText, edit: true },
  { id: 'brief', label: 'Brief', icon: ScrollText, edit: true },
  { id: 'library', label: 'Library', icon: BookOpen, edit: true },
];

function BriefTab() {
  const briefText = useStore((s) => s.briefText);
  const setBriefText = useStore((s) => s.setBriefText);
  const running = useStore((s) => s.gen.running);
  const generate = useGenerate();
  return (
    <div className="space-y-3">
      <div>
        <div className="label mb-1">Your brief</div>
        <textarea className="input min-h-[96px] text-sm" value={briefText} onChange={(e) => setBriefText(e.target.value)} />
      </div>
      <button className="btn-primary w-full" disabled={running} onClick={() => generate()}>
        <RefreshCw className="h-4 w-4" /> Regenerate from brief
      </button>
      <div className="rounded-xl border border-line bg-white p-3">
        <BriefForm />
      </div>
    </div>
  );
}

export function WorkspaceLeft() {
  const tab = useStore((s) => s.ui.leftTab);
  const collapsed = useStore((s) => s.ui.leftCollapsed);
  const readOnly = useStore((s) => s.ui.readOnly);
  const setUi = useStore((s) => s.setUi);
  const tabs = TABS.filter((t) => !(readOnly && t.edit));
  const active = tabs.find((t) => t.id === tab) ?? tabs[0];

  return (
    <aside className="flex h-full shrink-0 border-r border-line bg-white">
      <nav className="flex w-[68px] flex-col items-center gap-1 border-r border-line py-3" aria-label="Panels">
        {tabs.map((t) => {
          const on = t.id === active.id && !collapsed;
          return (
            <button
              key={t.id}
              data-tab={t.id}
              onClick={() => setUi(on ? { leftCollapsed: true } : { leftTab: t.id, leftCollapsed: false })}
              className={`flex w-14 flex-col items-center gap-0.5 rounded-xl py-2 text-[10px] font-medium transition ${
                on ? 'bg-brand-50 text-brand' : 'text-ink-soft hover:bg-surface-hover hover:text-ink'
              }`}
              title={t.label}
            >
              <t.icon className="h-[18px] w-[18px]" />
              {t.label}
            </button>
          );
        })}
      </nav>
      {!collapsed && (
        <div className="flex w-[360px] flex-col">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <active.icon className="h-4 w-4 text-brand" /> {active.label}
            </div>
            <button
              className="rounded-md p-1 text-ink-muted hover:bg-surface-hover hover:text-ink"
              onClick={() => setUi({ leftCollapsed: true })}
              title="Collapse panel"
              aria-label="Collapse panel"
            >
              <ChevronsLeft className="h-4 w-4" />
            </button>
          </div>
          <div className="flex-1 overflow-auto p-4">
            {active.id === 'checks' && <Scorecard />}
            {active.id === 'areas' && <AreaPanel />}
            {active.id === 'cost' && <CostPanel />}
            {active.id === 'ai' && <NLChatBox />}
            {active.id === 'brief' && <BriefTab />}
            {active.id === 'library' && <LibraryPicker />}
          </div>
        </div>
      )}
    </aside>
  );
}
