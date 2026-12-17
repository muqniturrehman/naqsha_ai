// Side store for the 3-variant comparison (kept out of the main store so the
// editor's subscribers don't re-render when variants stream in).
import { create } from 'zustand';
import type { Variant } from '@/types/extra';

interface VariantsState {
  items: Variant[] | null;
  busy: boolean;
  error: string | null;
  set: (p: Partial<Omit<VariantsState, 'set'>>) => void;
}

export const useVariants = create<VariantsState>((set) => ({
  items: null,
  busy: false,
  error: null,
  set: (p) => set(p),
}));
