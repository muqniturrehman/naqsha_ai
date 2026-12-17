interface SparklineProps {
  values: number[];
  width?: number;
  height?: number;
  min?: number;
  max?: number;
}

export function Sparkline({ values, width = 90, height = 24, min = 0, max = 100 }: SparklineProps) {
  if (values.length === 0) return <svg width={width} height={height} />;
  if (values.length === 1) {
    const y = height - ((values[0] - min) / (max - min || 1)) * height;
    return (
      <svg width={width} height={height}>
        <circle cx={width / 2} cy={y} r={2} fill="#0f766e" />
      </svg>
    );
  }
  const step = width / (values.length - 1);
  const pts = values
    .map((v, i) => {
      const y = height - ((v - min) / (max - min || 1)) * height;
      return `${i * step},${y}`;
    })
    .join(' ');
  const last = values[values.length - 1];
  const lastY = height - ((last - min) / (max - min || 1)) * height;
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
      <polyline fill="none" stroke="#0f766e" strokeWidth={1.5} points={pts} />
      <circle cx={width} cy={lastY} r={2.5} fill="#0f766e" />
    </svg>
  );
}
