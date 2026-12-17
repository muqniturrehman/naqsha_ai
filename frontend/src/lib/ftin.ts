// Parse strings like "12'6", "12.5", "12-6", "12 ft 6 in" into decimal feet.
// Return null for unparseable input. Formatting back out lives in lib/format.

const PATTERNS: Array<[RegExp, (m: RegExpMatchArray) => number]> = [
  // 12'6" or 12' 6 or 12'6
  [/^\s*(-?\d+(?:\.\d+)?)'\s*(\d+(?:\.\d+)?)?"?\s*$/, (m) => parseFloat(m[1]!) + (m[2] ? parseFloat(m[2]) / 12 : 0)],
  // 12-6  (feet-inches dash form)
  [/^\s*(-?\d+)\s*-\s*(\d+(?:\.\d+)?)\s*$/, (m) => parseInt(m[1]!) + parseFloat(m[2]!) / 12],
  // 12 ft 6 in  / 12ft6in
  [/^\s*(-?\d+(?:\.\d+)?)\s*ft\s*(?:(\d+(?:\.\d+)?)\s*in)?\s*$/i, (m) => parseFloat(m[1]!) + (m[2] ? parseFloat(m[2]) / 12 : 0)],
  // Plain decimal feet, with optional 'ft' suffix
  [/^\s*(-?\d+(?:\.\d+)?)\s*(?:ft|')?\s*$/, (m) => parseFloat(m[1]!)],
  // Plain inches, e.g. "36in" or "36\""
  [/^\s*(-?\d+(?:\.\d+)?)\s*(?:in|")\s*$/i, (m) => parseFloat(m[1]!) / 12],
];

export function parseFtIn(input: string): number | null {
  if (input == null) return null;
  const s = String(input).trim();
  if (s === '') return null;
  for (const [re, f] of PATTERNS) {
    const m = s.match(re);
    if (m) {
      const n = f(m);
      return Number.isFinite(n) ? n : null;
    }
  }
  return null;
}

export function snapToGrid(feet: number, gridFt: number): number {
  if (gridFt <= 0) return feet;
  return Math.round(feet / gridFt) * gridFt;
}
