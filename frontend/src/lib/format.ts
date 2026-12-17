// Format decimal feet as ft-in (12'6") and square feet as "X sq ft".

export function ftToFtIn(feet: number): string {
  const sign = feet < 0 ? '-' : '';
  const abs = Math.abs(feet);
  let ft = Math.floor(abs);
  let inches = Math.round((abs - ft) * 12);
  if (inches === 12) {
    ft += 1;
    inches = 0;
  }
  return inches === 0 ? `${sign}${ft}'` : `${sign}${ft}'${inches}"`;
}

export function sqFt(area: number): string {
  return `${Math.round(area)} sq ft`;
}

export function marla(area: number, marlaSqFt = 225): string {
  return `${(area / marlaSqFt).toFixed(2)} marla`;
}

export function compactNumber(n: number): string {
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}
