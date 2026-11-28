import { ChevronLeft, ChevronRight, Pencil, Search, Trash2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../../api';
import { Alert, BallSet, Card, Spinner, fmtDate, fmtMoney } from '../../components/ui';
import { useAsync } from '../../hooks';
import type { Draw, GameConfig } from '../../types';

export function HistoryTable({ game, version, onEdit, onChanged }: {
  game: GameConfig;
  version: number;
  onEdit: (d: Draw) => void;
  onChanged: () => void;
}) {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);
  const [search, setSearch] = useState('');
  const [q, setQ] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');

  // debounce search box
  useEffect(() => {
    const t = setTimeout(() => {
      setQ(search);
      setPage(1);
    }, 350);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => setPage(1), [game.key, from, to, pageSize]);

  const { data, error, loading, reload } = useAsync(
    () => api.list(game.key, { page, page_size: pageSize, search: q, date_from: from, date_to: to }),
    [game.key, page, pageSize, q, from, to, version],
  );

  const remove = async (d: Draw) => {
    if (!confirm(`Xóa kỳ #${d.draw_id}?`)) return;
    await api.remove(game.key, d.id);
    reload();
    onChanged();
  };

  const searchNums = new Set((q.match(/\d+/g) ?? []).filter((s) => s.length <= 2).map(Number));

  return (
    <Card title="Lịch sử kết quả" subtitle={data ? `${data.total} kỳ quay` : undefined}>
      <div className="mb-4 grid gap-3 md:grid-cols-[1fr_auto_auto_auto]">
        <div className="relative">
          <Search size={16} className="absolute left-3 top-2.5 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Tìm mã kỳ (≥3 chữ số) hoặc bộ số chứa: 07 15 22"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <input type="date" className="input" value={from} onChange={(e) => setFrom(e.target.value)} title="Từ ngày" />
        <input type="date" className="input" value={to} onChange={(e) => setTo(e.target.value)} title="Đến ngày" />
        <select className="input" value={pageSize} onChange={(e) => setPageSize(Number(e.target.value))}>
          {[10, 15, 30, 50, 100].map((n) => (
            <option key={n} value={n}>{n} / trang</option>
          ))}
        </select>
      </div>

      {error && <Alert>{error}</Alert>}
      {loading && !data && <Spinner />}

      {data && (
        <div className={loading ? 'opacity-60' : ''}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500 dark:border-slate-800">
                  <th className="py-2 pr-3">Kỳ</th>
                  <th className="py-2 pr-3">Ngày</th>
                  <th className="py-2 pr-3">Bộ số</th>
                  {game.has_jackpot && <th className="py-2 pr-3 text-right">Jackpot</th>}
                  <th className="py-2" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.items.map((d) => (
                  <tr key={d.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2 pr-3 font-mono font-semibold">#{d.draw_id}</td>
                    <td className="whitespace-nowrap py-2 pr-3 text-slate-500">{fmtDate(d.draw_date)}</td>
                    <td className="py-2 pr-3">
                      <BallSet numbers={d.numbers} special={d.special_num} size="sm" highlight={(n) => (searchNums.has(n) ? 'selected' : 'main')} />
                    </td>
                    {game.has_jackpot && <td className="whitespace-nowrap py-2 pr-3 text-right tabular-nums text-amber-600">{fmtMoney(d.jackpot_value)}</td>}
                    <td className="whitespace-nowrap py-2 text-right">
                      <button className="rounded p-1.5 text-slate-400 hover:bg-slate-100 hover:text-indigo-600 dark:hover:bg-slate-800" onClick={() => onEdit(d)} title="Sửa">
                        <Pencil size={15} />
                      </button>
                      <button className="rounded p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10" onClick={() => remove(d)} title="Xóa">
                        <Trash2 size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
                {data.items.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-10 text-center text-slate-500">Không có kết quả phù hợp</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="mt-4 flex items-center justify-between text-sm text-slate-500">
            <span>Trang {data.page}/{data.pages}</span>
            <div className="flex gap-2">
              <button className="btn-ghost px-2.5 py-1.5" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                <ChevronLeft size={16} />
              </button>
              <button className="btn-ghost px-2.5 py-1.5" disabled={page >= data.pages} onClick={() => setPage((p) => p + 1)}>
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}
