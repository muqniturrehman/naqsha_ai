import { useEffect } from 'react';
import { useStore } from '@/state/store';
import { deleteRoom } from '@/lib/edit';
import { rotateItem } from '@/lib/furniture';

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
      const { plan, editor, ui } = useStore.getState();
      const editable = !ui.readOnly;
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
        if (editable && plan && editor.selection?.kind === 'room') {
          e.preventDefault();
          commit(deleteRoom(plan, editor.selection.id));
          select(null);
        }
        if (editable && plan && editor.selection?.kind === 'furniture') {
          e.preventDefault();
          const id = editor.selection.id;
          commit({ ...plan, furniture: (plan.furniture ?? []).filter((f) => f.id !== id) });
          select(null);
        }
      }
      if ((e.key === 'r' || e.key === 'R') && !e.ctrlKey && !e.metaKey) {
        if (editable && plan && editor.selection?.kind === 'furniture') {
          e.preventDefault();
          const id = editor.selection.id;
          commit({
            ...plan,
            furniture: (plan.furniture ?? []).map((f) => (f.id === id ? rotateItem(f) : f)),
          });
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
