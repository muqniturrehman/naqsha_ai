// PKR formatting the way Pakistani clients read it (lakh / crore).
export function fmtPkr(v: number, short = false): string {
  if (!Number.isFinite(v)) return '—';
  if (v >= 1e7) return `${short ? '' : 'PKR '}${(v / 1e7).toFixed(2)} crore`;
  if (v >= 1e5) return `${short ? '' : 'PKR '}${(v / 1e5).toFixed(1)} lakh`;
  return `${short ? '' : 'PKR '}${Math.round(v).toLocaleString('en-PK')}`;
}

export function fmtInt(v: number): string {
  return Math.round(v).toLocaleString('en-PK');
}
