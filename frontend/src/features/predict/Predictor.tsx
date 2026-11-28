import { BrainCircuit, Copy, Filter, Scale, Sparkles } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';
import { api } from '../../api';
import { Alert, Ball, BallSet, Card, Segmented, Spinner, pad } from '../../components/ui';
import type { GameConfig, PredictMode, PredictionResult, Ticket } from '../../types';

const MODES: { key: PredictMode; title: string; icon: ReactNode; desc: string }[] = [
  {
    key: 'weighted',
    title: 'Weighted Random',
    icon: <Scale size={20} />,
    desc: 'Lấy mẫu ngẫu nhiên có trọng số: ưu tiên số có tần suất ổn định và số đang chạm ngưỡng chu kỳ gan trung bình.',
  },
  {
    key: 'balanced',
    title: 'Balanced Pattern Filter',
    icon: <Filter size={20} />,
    desc: 'Sinh ngẫu nhiên rồi loại bỏ bộ số “bất thường”: toàn chẵn/lẻ, ≥4 số liên tiếp, tổng ngoài vùng 70% lịch sử…',
  },
  {
    key: 'ml',
    title: 'Machine Learning',
    icon: <BrainCircuit size={20} />,
    desc: 'Random Forest trên đặc trưng tần suất & độ trễ + xác suất chuyển trạng thái Markov để chấm điểm và xếp hạng ứng viên.',
  },
];

export function Predictor({ game }: { game: GameConfig }) {
  const [mode, setMode] = useState<PredictMode>('weighted');
  const [count, setCount] = useState(5);
  const [win, setWin] = useState(50);
  const [res, setRes] = useState<PredictionResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => setRes(null), [game.key]);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      setRes(await api.predict(game.key, mode, count, win));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-white">Công cụ gợi ý bộ số · {game.name}</h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">Chọn thuật toán, số dãy cần tạo và cửa sổ dữ liệu tham chiếu.</p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {MODES.map((m) => (
          <button
            key={m.key}
            type="button"
            onClick={() => setMode(m.key)}
            className={`card text-left transition hover:-translate-y-0.5 ${
              mode === m.key ? 'ring-2 ring-indigo-500 border-transparent' : 'hover:border-indigo-300 dark:hover:border-indigo-700'
            }`}
          >
            <div className="flex items-center gap-3">
              <div className={`rounded-xl p-2.5 ${mode === m.key ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'}`}>
                {m.icon}
              </div>
              <div className="font-semibold text-slate-900 dark:text-white">{m.title}</div>
            </div>
            <p className="mt-3 text-sm text-slate-500 dark:text-slate-400">{m.desc}</p>
          </button>
        ))}
      </div>

      <div className="card flex flex-wrap items-end gap-6">
        <div>
          <div className="label">Số dãy</div>
          <div className="flex items-center gap-2">
            <Segmented value={count} onChange={setCount} options={[1, 5, 10].map((v) => ({ value: v, label: v }))} />
            <input
              type="number"
              min={1}
              max={20}
              value={count}
              onChange={(e) => setCount(Math.max(1, Math.min(20, Number(e.target.value) || 1)))}
              className="input w-20"
            />
          </div>
        </div>
        <div>
          <div className="label">Dữ liệu tham chiếu</div>
          <Segmented
            value={win}
            onChange={setWin}
            options={[30, 50, 100, 0].map((v) => ({ value: v, label: v ? `${v} kỳ` : 'Toàn bộ' }))}
          />
        </div>
        <button className="btn-primary ml-auto px-6 py-2.5" onClick={run} disabled={loading}>
          <Sparkles size={16} />
          {loading ? 'Đang tính toán…' : 'Sinh bộ số'}
        </button>
      </div>

      {error && <Alert>{error}</Alert>}
      {loading && !res && <Spinner label="Đang chạy mô hình…" />}

      {res && (
        <div className={`grid gap-6 xl:grid-cols-3 ${loading ? 'opacity-60' : ''}`}>
          <div className="space-y-3 xl:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <span>
                <b className="text-slate-700 dark:text-slate-200">{res.mode_label}</b> · dựa trên {res.based_on_draws} kỳ (cửa sổ {res.window})
              </span>
              <span className="flex items-center gap-3">
                <span className="flex items-center gap-1"><i className="h-3 w-3 rounded-full bg-linear-to-br from-emerald-400 to-teal-600" /> Chu kỳ rơi</span>
                <span className="flex items-center gap-1"><i className="h-3 w-3 rounded-full bg-linear-to-br from-orange-400 to-red-600" /> Gan</span>
              </span>
            </div>
            {res.tickets.map((t, i) => (
              <TicketRow key={t.numbers.join('-') + i} idx={i + 1} t={t} />
            ))}
            {res.tickets.length < count && (
              <Alert kind="info">Chỉ tìm được {res.tickets.length} bộ số thỏa mãn điều kiện.</Alert>
            )}
          </div>
          <MetaPanel res={res} />
        </div>
      )}
    </div>
  );
}

function TicketRow({ idx, t }: { idx: number; t: Ticket }) {
  const [copied, setCopied] = useState(false);
  const due = new Set(t.stats.due);
  const overdue = new Set(t.stats.overdue);
  const copy = () => {
    const text = t.numbers.map(pad).join(' ') + (t.special_num != null ? ` | ${pad(t.special_num)}` : '');
    navigator.clipboard?.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1200);
  };
  return (
    <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
      <div className="flex items-center gap-3">
        <span className="w-6 text-center text-sm font-bold text-slate-400">#{idx}</span>
        <BallSet
          numbers={t.numbers}
          special={t.special_num}
          size="lg"
          highlight={(n) => (due.has(n) ? 'selected' : overdue.has(n) ? 'hot' : 'main')}
        />
      </div>
      <div className="min-w-0 flex-1 sm:pl-3">
        <p className="text-sm text-slate-600 dark:text-slate-300">
          <span className="font-medium text-slate-800 dark:text-white">Lý do chọn: </span>
          {t.explanation}
        </p>
        <div className="mt-2 flex items-center gap-2">
          <div className="h-1.5 w-32 rounded bg-slate-100 dark:bg-slate-800">
            <div className="h-1.5 rounded bg-linear-to-r from-indigo-500 to-emerald-500" style={{ width: `${t.score}%` }} />
          </div>
          <span className="text-xs tabular-nums text-slate-500">Điểm {t.score}</span>
        </div>
      </div>
      <button className="btn-ghost self-start px-2.5 py-1.5 text-xs sm:self-center" onClick={copy} title="Sao chép">
        <Copy size={14} /> {copied ? 'Đã chép' : 'Chép'}
      </button>
    </div>
  );
}

function MetaPanel({ res }: { res: PredictionResult }) {
  const m = res.meta;
  return (
    <Card title="Chi tiết thuật toán" subtitle={m.description}>
      {res.mode === 'weighted' && (
        <>
          <div className="label">Top trọng số</div>
          <ul className="space-y-1.5">
            {m.top_weighted.map((x: any) => (
              <li key={x.number} className="flex items-center gap-2 text-sm">
                <Ball n={x.number} size="xs" />
                <div className="h-1.5 flex-1 rounded bg-slate-100 dark:bg-slate-800">
                  <div className="h-1.5 rounded bg-indigo-500" style={{ width: `${(x.weight / m.top_weighted[0].weight) * 100}%` }} />
                </div>
                <span className="w-14 text-right tabular-nums text-xs">{x.weight}%</span>
              </li>
            ))}
          </ul>
        </>
      )}

      {res.mode === 'balanced' && (
        <div className="space-y-3 text-sm">
          <div className="grid grid-cols-3 gap-2 text-center">
            <Mini label="Đã thử" value={m.attempts} />
            <Mini label="Chấp nhận" value={m.accepted} />
            <Mini label="Tỷ lệ đạt" value={`${m.acceptance_rate}%`} />
          </div>
          <div className="label">Lý do bị loại</div>
          <ul className="space-y-1">
            {m.rejected.map((r: any) => (
              <li key={r.reason} className="flex justify-between">
                <span className="text-slate-600 dark:text-slate-300">{r.reason}</span>
                <span className="tabular-nums text-slate-500">{r.count}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {res.mode === 'ml' && (
        <div className="space-y-4 text-sm">
          <div className="grid grid-cols-2 gap-2 text-center">
            <Mini label="Mẫu huấn luyện" value={m.training_samples} />
            <Mini label="Ứng viên" value={m.candidates} />
            <Mini label={`AUC (${m.test_draws} kỳ test)`} value={m.test_auc ?? '—'} />
            <Mini label="Hit@k / ngẫu nhiên" value={`${m.hit_at_k ?? '—'} / ${m.baseline_hit_at_k}`} />
          </div>
          <Alert kind="info">{m.note}</Alert>
          <div>
            <div className="label">Xác suất RF cao nhất</div>
            <div className="flex flex-wrap gap-2">
              {m.top_numbers.map((x: any) => (
                <div key={x.number} className="flex flex-col items-center">
                  <Ball n={x.number} size="sm" />
                  <span className="mt-0.5 text-[10px] tabular-nums text-slate-500">{x.prob}%</span>
                </div>
              ))}
            </div>
          </div>
          <div>
            <div className="label">Độ quan trọng đặc trưng</div>
            {m.feature_importances.map((f: any) => (
              <div key={f.feature} className="flex items-center gap-2 py-0.5 text-xs">
                <span className="w-24 font-mono text-slate-500">{f.feature}</span>
                <div className="h-1.5 flex-1 rounded bg-slate-100 dark:bg-slate-800">
                  <div className="h-1.5 rounded bg-emerald-500" style={{ width: `${f.importance * 100 / m.feature_importances[0].importance}%` }} />
                </div>
                <span className="w-10 text-right tabular-nums">{f.importance}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      <p className="mt-4 border-t border-slate-100 pt-3 text-xs italic text-slate-500 dark:border-slate-800">{res.disclaimer}</p>
    </Card>
  );
}

function Mini({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-lg bg-slate-50 p-2 dark:bg-slate-800/60">
      <div className="text-base font-bold tabular-nums text-slate-900 dark:text-white">{value}</div>
      <div className="text-[10px] uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}
