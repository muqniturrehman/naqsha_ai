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
    title: 'Family home, 2 bed',
    blurb: 'Master with attached bath, drawing room by the gate, TV lounge.',
    facing: 'S',
    tags: ['South-facing', '2 bed', 'Stair'],
    text: '5 marla, south-facing, 2 bedrooms with attached bath for the master, drawing room near the gate, TV lounge, store and a car porch.',
  },
  {
    id: 'sehan',
    title: 'Courtyard (sehan) house',
    blurb: 'Open sehan lights the middle of the house, two attached baths.',
    facing: 'N',
    tags: ['North-facing', '2 bed', 'Sehan'],
    text: '5 marla, north-facing, 2 bedrooms with attached baths, sehan in the middle, drawing room and a car porch.',
  },
  {
    id: 'compact',
    title: 'Drawing room + guest bath',
    blurb: 'Guest bath off the drawing room, dining beside the kitchen.',
    facing: 'E',
    tags: ['East-facing', '2 bed', 'Guest bath'],
    text: '5 marla, east-facing, 2 bedrooms, drawing room with guest bath, dining, TV lounge, car porch.',
  },
];
