import { Activity, CalendarRange, Clock, Sigma } from 'lucide-react';
import { useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Legend,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../../api';
import { Alert, Ball, BallSet, Card, Segmented, Spinner, Stat, fmtDate, fmtDateTime, fmtMoney, pad } from '../../components/ui';
import { useAsync, useChartTheme } from '../../hooks';
import type { FrequencySection, GameConfig, GapSection, GapStatus } from '../../types';
import { PairHeatmap } from './PairHeatmap';

const WINDOWS = [
  { value: 30, label: '30 kỳ' },
  { value: 50, label: '50 kỳ' },
  { value: 100, label: '100 kỳ' },
  { value: 0, label: 'Toàn bộ' },
];

const GAP_LABEL: Record<GapStatus, string> = { fresh: 'Vừa về', due: 'Chu kỳ rơi', overdue: 'Gan' };
const GAP_COLOR: Record<GapStatus, string> = { fresh: '#94a3b8', due: '#10b981', overdue: '#f97316' };

export function Dashboard({ game, dark }: { game: GameConfig; dark: boolean }) {
  const [win, setWin] = useState(50);
  const { data, error, loading } = useAsync(() => api.analytics(game.key, win), [game.key, win]);
  const syncStatus = useAsync(() => api.syncStatus(game.key), [game.key]);
  const c = useChartTheme(dark);
  const tip = { contentStyle: { background: c.tooltipBg, borderColor: c.grid, borderRadius: 8 }, cursor: { fill: c.grid, opacity: 0.4 } };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">Dashboard phân tích · {game.name}</h2>
          <div className="mt-0.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-500 dark:text-slate-400">
            {data && (
              <span>
                {data.window}/{data.total_draws} kỳ · {fmtDate(data.date_range.from)} → {fmtDate(data.date_range.to)}
              </span>
            )}
            <span className="inline-flex items-center gap-1 text-xs text-slate-500 dark:text-slate-400">
              <Clock size={13} className="text-indigo-500" />
              Last Synced: <b className="text-slate-700 dark:text-slate-200">{fmtDateTime(syncStatus.data?.last_synced)}</b>
            </span>
          </div>
        </div>
        <Segmented value={win} options={WINDOWS} onChange={setWin} />
      </div>

      {error && <Alert>{error}</Alert>}
      {loading && !data && <Spinner />}

      {data && data.total_draws === 0 && <Alert kind="info">Chưa có dữ liệu. Hãy nhập kết quả ở tab “Dữ liệu”.</Alert>}

      {data && data.frequency && data.gaps && data.structure && data.pairs && (
        <div className={`space-y-6 transition-opacity ${loading ? 'opacity-60' : ''}`}>
          {/* ---------------- KPI row */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat icon={<CalendarRange size={20} />} label="Kỳ phân tích" value={data.window} hint={`Tổng lịch sử: ${data.total_draws} kỳ`} />
            <div className="card sm:col-span-2 xl:col-span-1">
              <div className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
                Kỳ mới nhất #{data.latest?.draw_id} · {fmtDate(data.latest?.draw_date)}
              </div>
              <div className="mt-2">
                {data.latest && <BallSet numbers={data.latest.numbers} special={data.latest.special_num} size="sm" />}
              </div>
              {game.has_jackpot && (
                <div className="mt-1.5 text-xs text-slate-500">Jackpot: <b className="text-amber-600">{fmtMoney(data.latest?.jackpot_value)}</b></div>
              )}
            </div>
            <Stat
              icon={<Sigma size={20} />}
              label="Tổng bộ số TB"
              value={`${data.structure.sum.mean} ± ${data.structure.sum.std}`}
              hint={`Lý thuyết ${data.structure.sum.theoretical_mean} ± ${data.structure.sum.theoretical_std} · vùng 70%: ${data.structure.sum.zone_low}-${data.structure.sum.zone_high}`}
            />
            <Stat
              icon={<Activity size={20} />}
              label="Chẵn/Lẻ phổ biến"
              value={[...data.structure.even_odd].sort((a, b) => b.count - a.count)[0].label}
              hint={`Có cặp số liên tiếp: ${data.structure.consecutive.with_pair_pct}% số kỳ`}
            />
          </div>

          {/* ---------------- Frequency */}
          <FrequencyCard title="1. Tần suất xuất hiện" freq={data.frequency} c={c} tip={tip} />

          {/* ---------------- Gaps */}
          <GapCard gaps={data.gaps} c={c} tip={tip} />

          {/* ---------------- Structure */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="3a. Tỷ lệ Chẵn / Lẻ" subtitle="Phân bố số lượng số chẵn trong mỗi kỳ">
              <DistChart data={data.structure.even_odd} color="#8b5cf6" c={c} tip={tip} />
            </Card>
            <Card title="3b. Tỷ lệ Cao / Thấp" subtitle={`Thấp: 01-${pad(data.structure.low_max)} · Cao: ${pad(data.structure.low_max + 1)}-${game.main_max}`}>
              <DistChart data={data.structure.high_low} color="#14b8a6" c={c} tip={tip} />
            </Card>
          </div>

          <Card
            title="3c. Phân phối Tổng giá trị bộ số"
            subtitle="Cột: số kỳ thực tế · Đường: kỳ vọng theo phân phối chuẩn lý thuyết · Vùng xanh: 70% trung tâm"
          >
            <div className="h-72">
              <ResponsiveContainer>
                <ComposedChart data={data.structure.sum.histogram} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={c.grid} vertical={false} />
                  <XAxis dataKey="bin" tick={{ fill: c.axis, fontSize: 11 }} interval="preserveStartEnd" />
                  <YAxis allowDecimals={false} tick={{ fill: c.axis, fontSize: 11 }} />
                  <Tooltip {...tip} />
                  {(() => {
                    const z = data.structure.sum.histogram.filter((h) => h.in_zone);
                    return z.length ? (
                      <ReferenceArea x1={z[0].bin} x2={z[z.length - 1].bin} fill="#10b981" fillOpacity={0.08} />
                    ) : null;
                  })()}
                  <Bar dataKey="count" name="Thực tế" radius={[4, 4, 0, 0]}>
                    {data.structure.sum.histogram.map((h) => (
                      <Cell key={h.bin} fill={h.in_zone ? c.accent : c.axis} fillOpacity={h.in_zone ? 0.9 : 0.5} />
                    ))}
                  </Bar>
                  <Line dataKey="expected" name="Chuẩn lý thuyết" type="monotone" stroke={c.line} strokeWidth={2} dot={false} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </Card>

          {/* ---------------- Pairs */}
          <div className="grid gap-6 xl:grid-cols-3">
            <Card
              className="xl:col-span-2"
              title="3d. Ma trận đồng xuất hiện (Co-occurrence)"
              subtitle={`Kỳ vọng ngẫu nhiên mỗi cặp ≈ ${data.pairs.expected} lần trong ${data.window} kỳ`}
            >
              <PairHeatmap matrix={data.pairs.matrix} max={data.pairs.max} dark={dark} />
            </Card>
            <Card title="Top cặp số đi cùng nhau">
              <ul className="space-y-2">
                {data.pairs.top.map((p, i) => (
                  <li key={`${p.a}-${p.b}`} className="flex items-center gap-3">
                    <span className="w-5 text-right text-xs text-slate-400">{i + 1}</span>
                    <Ball n={p.a} size="sm" />
                    <Ball n={p.b} size="sm" />
                    <div className="h-2 flex-1 rounded bg-slate-100 dark:bg-slate-800">
                      <div className="h-2 rounded bg-indigo-500" style={{ width: `${(100 * p.count) / Math.max(1, data.pairs!.max)}%` }} />
                    </div>
                    <span className="w-8 text-right text-sm font-semibold tabular-nums">{p.count}</span>
                  </li>
                ))}
              </ul>
            </Card>
          </div>

          {/* ---------------- Special number (Lotto 5/35) */}
          {data.special && (
            <div className="grid gap-6 lg:grid-cols-2">
              <FrequencyCard title="Số đặc biệt · Tần suất (01-12)" freq={data.special.frequency} c={c} tip={tip} special />
              <Card title="Số đặc biệt · Độ trễ" subtitle="Số kỳ chưa xuất hiện kể từ lần gần nhất">
                <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
                  {data.special.gaps.items.map((g) => (
                    <div key={g.number} className="flex items-center gap-2 rounded-xl border border-slate-200 p-2 dark:border-slate-800">
                      <Ball n={g.number} size="sm" variant="special" />
                      <div className="text-xs">
                        <div className="font-semibold">{g.current_gap} kỳ</div>
                        <div style={{ color: GAP_COLOR[g.status] }}>{GAP_LABEL[g.status]}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

type ChartTheme = ReturnType<typeof useChartTheme>;

function FrequencyCard({ title, freq, c, tip, special }: { title: string; freq: FrequencySection; c: ChartTheme; tip: any; special?: boolean }) {
  const fill = { hot: c.hot, cold: c.cold, neutral: c.neutral };
  return (
    <Card
      title={title}
      subtitle={`Kỳ vọng mỗi số ≈ ${freq.expected} lần · Nóng = top tần suất, Lạnh = nhóm thấp nhất`}
      action={
        <div className="flex gap-3 text-xs">
          <Legendary color={c.hot} label="Nóng" />
          <Legendary color={c.neutral} label="Trung bình" />
          <Legendary color={c.cold} label="Lạnh" />
        </div>
      }
    >
      <div className={special ? 'h-56' : 'h-72'}>
        <ResponsiveContainer>
          <BarChart data={freq.items} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={c.grid} vertical={false} />
            <XAxis dataKey="number" tickFormatter={pad} tick={{ fill: c.axis, fontSize: 10 }} interval={0} />
            <YAxis allowDecimals={false} tick={{ fill: c.axis, fontSize: 11 }} />
            <Tooltip {...tip} labelFormatter={(l) => `Số ${pad(Number(l))}`} formatter={(v: number, _n, p: any) => [`${v} lần (${p.payload.pct}%, z=${p.payload.z})`, 'Tần suất']} />
            <ReferenceLine y={freq.expected} stroke={c.line} strokeDasharray="4 4" label={{ value: 'Kỳ vọng', fill: c.line, fontSize: 10, position: 'right' }} />
            <Bar dataKey="count" radius={[3, 3, 0, 0]}>
              {freq.items.map((i) => (
                <Cell key={i.number} fill={fill[i.status]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <div>
          <div className="label">🔥 Số nóng</div>
          <div className="flex flex-wrap gap-1.5">
            {freq.hot.map((n) => (
              <Ball key={n} n={n} size="sm" variant={special ? 'special' : 'hot'} />
            ))}
          </div>
        </div>
        <div>
          <div className="label">❄️ Số lạnh</div>
          <div className="flex flex-wrap gap-1.5">
            {freq.cold.map((n) => (
              <Ball key={n} n={n} size="sm" variant="cold" />
            ))}
          </div>
        </div>
      </div>
    </Card>
  );
}

function GapCard({ gaps, c, tip }: { gaps: GapSection; c: ChartTheme; tip: any }) {
  const top = [...gaps.items].sort((a, b) => b.ratio - a.ratio).slice(0, 10);
  return (
    <div className="grid gap-6 xl:grid-cols-3">
      <Card
        className="xl:col-span-2"
        title="2. Độ trễ / Chu kỳ gan"
        subtitle={`Cột: số kỳ chưa về hiện tại · Đường: độ trễ trung bình · Lý thuyết ≈ ${gaps.expected_gap} kỳ (tính trên toàn bộ lịch sử)`}
        action={
          <div className="flex gap-3 text-xs">
            {(Object.keys(GAP_LABEL) as GapStatus[]).map((s) => (
              <Legendary key={s} color={GAP_COLOR[s]} label={GAP_LABEL[s]} />
            ))}
          </div>
        }
      >
        <div className="h-72">
          <ResponsiveContainer>
            <ComposedChart data={gaps.items} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={c.grid} vertical={false} />
              <XAxis dataKey="number" tickFormatter={pad} tick={{ fill: c.axis, fontSize: 10 }} interval={0} />
              <YAxis allowDecimals={false} tick={{ fill: c.axis, fontSize: 11 }} />
              <Tooltip
                {...tip}
                labelFormatter={(l) => `Số ${pad(Number(l))}`}
                formatter={(v: number, name: string) => [v, name]}
              />
              <Bar dataKey="current_gap" name="Độ trễ hiện tại" radius={[3, 3, 0, 0]}>
                {gaps.items.map((g) => (
                  <Cell key={g.number} fill={GAP_COLOR[g.status]} />
                ))}
              </Bar>
              <Line dataKey="avg_gap" name="Độ trễ TB" type="monotone" stroke={c.accent} strokeWidth={2} dot={false} />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </Card>
      <Card title="Top số gan / quá hạn" subtitle="Tỷ lệ = (trễ hiện tại+1)/(trễ TB+1)">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase text-slate-400">
              <th className="pb-2">Số</th>
              <th className="pb-2 text-right">Trễ</th>
              <th className="pb-2 text-right">TB</th>
              <th className="pb-2 text-right">Max</th>
              <th className="pb-2 text-right">Tỷ lệ</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {top.map((g) => (
              <tr key={g.number}>
                <td className="py-1.5">
                  <Ball n={g.number} size="xs" variant={g.status === 'overdue' ? 'hot' : 'main'} />
                </td>
                <td className="text-right font-semibold tabular-nums">{g.current_gap}</td>
                <td className="text-right tabular-nums text-slate-500">{g.avg_gap}</td>
                <td className="text-right tabular-nums text-slate-500">{g.max_gap}</td>
                <td className="text-right tabular-nums" style={{ color: GAP_COLOR[g.status] }}>
                  {g.ratio.toFixed(2)}×
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}

function DistChart({ data, color, c, tip }: { data: { label: string; count: number; pct: number }[]; color: string; c: ChartTheme; tip: any }) {
  return (
    <div className="h-56">
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 30, left: 20, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={c.grid} horizontal={false} />
          <XAxis type="number" allowDecimals={false} tick={{ fill: c.axis, fontSize: 11 }} />
          <YAxis type="category" dataKey="label" width={95} tick={{ fill: c.axis, fontSize: 11 }} />
          <Tooltip {...tip} formatter={(v: number, _n, p: any) => [`${v} kỳ (${p.payload.pct}%)`, 'Số kỳ']} />
          <Bar dataKey="count" fill={color} radius={[0, 4, 4, 0]} label={{ position: 'right', fill: c.axis, fontSize: 11, formatter: (v: number) => (v ? v : '') }} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function Legendary({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
      <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
      {label}
    </span>
  );
}

