import { useMemo, useState } from 'react';
import { pad } from '../../components/ui';

/** N×N co-occurrence heatmap rendered with CSS grid (fast enough for 45×45 = 2025 cells). */
export function PairHeatmap({ matrix, max, dark }: { matrix: number[][]; max: number; dark: boolean }) {
  const N = matrix.length;
  const [hover, setHover] = useState<{ a: number; b: number; v: number } | null>(null);
  const cell = N > 40 ? 11 : 14;

  const color = useMemo(
    () => (v: number) => {
      if (v === 0) return dark ? '#0f172a' : '#f1f5f9';
      const t = Math.min(1, v / Math.max(1, max));
      // indigo -> amber -> red ramp
      const hue = 240 - 240 * t;
      return `hsl(${hue < 0 ? 0 : hue} 85% ${dark ? 35 + 20 * t : 75 - 30 * t}%)`;
    },
    [max, dark],
  );

  return (
    <div>
      <div className="mb-2 h-5 text-xs text-slate-500 dark:text-slate-400">
        {hover ? (
          <>
            Cặp <b className="text-slate-800 dark:text-white">{pad(hover.a)} – {pad(hover.b)}</b> xuất hiện cùng nhau{' '}
            <b className="text-indigo-600 dark:text-indigo-400">{hover.v}</b> lần
          </>
        ) : (
          'Di chuột lên ô để xem số lần hai số cùng xuất hiện'
        )}
      </div>
      <div className="overflow-auto">
        <div
          className="inline-grid gap-px"
          style={{ gridTemplateColumns: `20px repeat(${N}, ${cell}px)` }}
          onMouseLeave={() => setHover(null)}
        >
          <div />
          {Array.from({ length: N }, (_, j) => (
            <div key={`h${j}`} className="text-center text-[8px] leading-3 text-slate-400">
              {(j + 1) % 5 === 0 || j === 0 ? j + 1 : ''}
            </div>
          ))}
          {matrix.map((row, i) => (
            <Row key={i} i={i} row={row} cell={cell} color={color} onHover={setHover} />
          ))}
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2 text-[11px] text-slate-500">
        <span>0</span>
        <div
          className="h-2 w-40 rounded"
          style={{ background: `linear-gradient(90deg, ${color(0.0001)}, ${color(max / 2)}, ${color(max)})` }}
        />
        <span>{max}</span>
      </div>
    </div>
  );
}

function Row({
  i,
  row,
  cell,
  color,
  onHover,
}: {
  i: number;
  row: number[];
  cell: number;
  color: (v: number) => string;
  onHover: (h: { a: number; b: number; v: number }) => void;
}) {
  return (
    <>
      <div className="pr-1 text-right text-[8px] leading-none text-slate-400" style={{ lineHeight: `${cell}px` }}>
        {(i + 1) % 5 === 0 || i === 0 ? i + 1 : ''}
      </div>
      {row.map((v, j) => (
        <div
          key={j}
          onMouseEnter={() => i !== j && onHover({ a: Math.min(i, j) + 1, b: Math.max(i, j) + 1, v })}
          className="rounded-[2px] transition-transform hover:scale-150 hover:ring-1 hover:ring-white"
          style={{ width: cell, height: cell, background: i === j ? 'transparent' : color(v) }}
        />
      ))}
    </>
  );
}
