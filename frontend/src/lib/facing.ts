// Pull a plot facing out of a free-text brief ("north-facing", "facing east",
// "NE facing"). Returns null when the text doesn't say.
import type { Facing } from '@/types/api';

const WORDS: [RegExp, Facing][] = [
  [/north[\s-]?east/, 'NE'],
  [/north[\s-]?west/, 'NW'],
  [/south[\s-]?east/, 'SE'],
  [/south[\s-]?west/, 'SW'],
  [/north/, 'N'],
  [/south/, 'S'],
  [/east/, 'E'],
  [/west/, 'W'],
];

export function detectFacing(text: string): Facing | null {
  const t = text.toLowerCase();
  const m =
    t.match(/((?:north|south)?[\s-]?(?:east|west)|north|south)[\s-]*fac(?:ing|ed)/) ??
    t.match(/fac(?:ing|ed)[\s-]+((?:north|south)?[\s-]?(?:east|west)|north|south)/) ??
    t.match(/\b(n|s|e|w|ne|nw|se|sw)[\s-]*facing\b/);
  if (!m) return null;
  const word = m[1].trim();
  if (/^(n|s|e|w|ne|nw|se|sw)$/.test(word)) return word.toUpperCase() as Facing;
  for (const [re, f] of WORDS) if (re.test(word)) return f;
  return null;
}
