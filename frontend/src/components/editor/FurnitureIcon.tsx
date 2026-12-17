// Tiny SVG icons for the furniture catalogue (top-down, like the plan).
export function FurnitureIcon({ kind }: { kind: string }) {
  const s = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.4, strokeLinejoin: 'round' as const };
  let body: JSX.Element;
  switch (kind) {
    case 'double_bed':
    case 'single_bed': {
      const w = kind === 'double_bed' ? 18 : 11;
      const x = 12 - w / 2;
      body = (
        <>
          <rect x={x} y={3} width={w} height={18} rx={1.5} {...s} />
          <rect x={x} y={3} width={w} height={2.5} {...s} />
          <rect x={x + 1.5} y={6.5} width={kind === 'double_bed' ? 6.5 : 8} height={3} rx={1} {...s} />
          {kind === 'double_bed' && <rect x={x + 10} y={6.5} width={6.5} height={3} rx={1} {...s} />}
          <path d={`M${x} 12 H${x + w}`} {...s} />
        </>
      );
      break;
    }
    case 'wardrobe':
    case 'shelf':
      body = (<><rect x={3} y={8} width={18} height={8} {...s} /><path d="M3 8 L21 16 M3 16 L21 8" {...s} strokeWidth={0.9} /></>);
      break;
    case 'sofa_3':
    case 'sofa_2':
    case 'armchair':
      body = (<><rect x={kind === 'armchair' ? 6 : 2} y={7} width={kind === 'armchair' ? 12 : 20} height={11} rx={2} {...s} /><path d={kind === 'armchair' ? 'M6 9 H18' : 'M2 9 H22 M9 9 V18 M15 9 V18'} {...s} /></>);
      break;
    case 'dining_table':
      body = (<><rect x={6} y={8} width={12} height={8} rx={1} {...s} /><path d="M7 5 h3 M14 5 h3 M7 19 h3 M14 19 h3" {...s} /></>);
      break;
    case 'counter':
    case 'stove':
    case 'sink':
      body = (<><rect x={2} y={7} width={20} height={10} {...s} /><circle cx={7} cy={10} r={1.6} {...s} /><circle cx={7} cy={14} r={1.6} {...s} /><rect x={13} y={9.5} width={6} height={5} rx={1.5} {...s} /></>);
      break;
    case 'fridge':
    case 'washing_machine':
      body = (<><rect x={6} y={5} width={12} height={14} rx={1.5} {...s} /><circle cx={12} cy={12} r={kind === 'fridge' ? 0.01 : 4} {...s} /></>);
      break;
    case 'wc':
      body = (<><rect x={7} y={3} width={10} height={4} rx={1} {...s} /><ellipse cx={12} cy={13} rx={5} ry={6} {...s} /></>);
      break;
    case 'basin':
      body = (<><rect x={4} y={7} width={16} height={10} rx={1.5} {...s} /><ellipse cx={12} cy={12} rx={5} ry={3} {...s} /></>);
      break;
    case 'shower':
      body = (<><rect x={4} y={4} width={16} height={16} {...s} /><path d="M4 4 L20 20 M20 4 L4 20" {...s} strokeWidth={0.9} /></>);
      break;
    case 'car':
      body = (<><rect x={7} y={2} width={10} height={20} rx={3} {...s} /><rect x={8.5} y={8} width={7} height={7} rx={1} {...s} /></>);
      break;
    case 'plant':
      body = (<><circle cx={12} cy={12} r={7} {...s} /><circle cx={10} cy={10} r={2.5} {...s} /><circle cx={14.5} cy={14} r={2} {...s} /></>);
      break;
    case 'prayer_mat':
      body = (<><rect x={7} y={3} width={10} height={18} {...s} /><path d="M9 7 Q12 3 15 7 V9 H9 Z" {...s} /></>);
      break;
    case 'charpai':
      body = (<><rect x={7} y={3} width={10} height={18} {...s} /><path d="M7 8 H17 M7 13 H17 M7 18 H17 M12 3 V21" {...s} strokeWidth={0.9} /></>);
      break;
    case 'rug':
      body = (<><rect x={3} y={6} width={18} height={12} {...s} /><rect x={5} y={8} width={14} height={8} {...s} strokeDasharray="2 2" /></>);
      break;
    case 'tv_unit':
      body = (<><rect x={3} y={10} width={18} height={5} {...s} /><path d="M6 10 V8 H18 V10" {...s} /></>);
      break;
    default:
      body = <rect x={6} y={6} width={12} height={12} rx={2} {...s} />;
  }
  return (
    <svg viewBox="0 0 24 24" width={26} height={26} aria-hidden>
      {body}
    </svg>
  );
}
