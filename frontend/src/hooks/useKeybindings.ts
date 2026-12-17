import { useEffect } from 'react';
import { useStore } from '@/state/store';
import { deleteRoom } from '@/lib/edit';

/** Global shortcuts: undo/redo, delete, escape. */
export function useKeybindings() {
  const undo = useStore((s) => s.undo);
  const redo = useStore((s) => s.redo);
  const commit = useStore((s) => s.commit);
  const select = useStore((s) => s.select);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      // Skip when typing in a form control.
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) {
        return;
      }
      const { plan, editor } = useStore.getState();
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        undo();
        return;
      }
      if (
        ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') ||
        ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === 'z')
      ) {
        e.preventDefault();
        redo();
        return;
      }
      if (e.key === 'Delete' || e.key === 'Backspace') {
        if (plan && editor.selection?.kind === 'room') {
          e.preventDefault();
          commit(deleteRoom(plan, editor.selection.id));
          select(null);
        }
      }
      if (e.key === 'Escape') {
        select(null);
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [undo, redo, commit, select]);
}
