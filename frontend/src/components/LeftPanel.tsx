import { BriefText } from './BriefText';
import { BriefForm } from './BriefForm';
import { GenProgress } from './GenProgress';
import { LibraryPicker } from './LibraryPicker';
import { ComplianceList } from './ComplianceList';
import { NLChatBox } from './editor/NLChatBox';
import { useStore } from '@/state/store';

export function LeftPanel() {
  const hasPlan = useStore((s) => s.plan != null);
  return (
    <aside className="flex h-full w-[360px] flex-col overflow-hidden border-r border-line bg-surface-panel">
      <div className="flex-1 space-y-4 overflow-auto p-3">
        <section className="card p-3">
          <BriefText />
        </section>
        <section className="card p-3">
          <BriefForm />
        </section>
        <section className="card p-3">
          <GenProgress />
        </section>
        <section className="card p-3">
          <LibraryPicker />
        </section>
        {hasPlan && (
          <section className="card p-3">
            <NLChatBox />
          </section>
        )}
        <section className="card p-3">
          <ComplianceList />
        </section>
      </div>
    </aside>
  );
}
