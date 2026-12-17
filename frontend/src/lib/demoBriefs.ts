// Three one-click demo briefs. Their text matches backend/demo_cache/card_*.json
// (built by app.scripts.build_demo_cache — keep LANDING_CARDS in sync), so with NAQSHA_DEMO_MODE=1 they work with no API key
// and no internet.
import type { Facing } from '@/types/api';

export interface DemoBrief {
  id: string;
  title: string;
  blurb: string;
  facing: Facing;
  tags: string[];
  text: string;
}

export const DEMO_BRIEFS: DemoBrief[] = [
  {
    id: 'family',
    title: 'Family home, 3 bed',
    blurb: 'Master with attached bath, drawing room by the gate, TV lounge.',
    facing: 'S',
    tags: ['South-facing', '3 bed', 'Car porch'],
    text: '5 marla, south-facing, 3 bedrooms with attached bath for the master, drawing room near the gate, TV lounge and a car porch.',
  },
  {
    id: 'sehan',
    title: 'Courtyard (sehan) house',
    blurb: 'Traditional open sehan in the middle, drawing room, store.',
    facing: 'N',
    tags: ['North-facing', '3 bed', 'Sehan'],
    text: '5 marla, north-facing, 3 bedrooms, sehan in the middle, drawing room, car porch and a store.',
  },
  {
    id: 'compact',
    title: 'Compact 2 bed',
    blurb: 'Smaller family: drawing room, TV lounge, open kitchen.',
    facing: 'E',
    tags: ['East-facing', '2 bed', 'Open kitchen'],
    text: '5 marla, east-facing, 2 bedrooms, drawing room, TV lounge, open kitchen, car porch.',
  },
];
