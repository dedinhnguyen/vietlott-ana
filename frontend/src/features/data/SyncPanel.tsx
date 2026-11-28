import { CheckCircle2, Clock, RefreshCw, XCircle } from 'lucide-react';
import { useState } from 'react';
import { api } from '../../api';
import { Alert, Card, fmtDateTime } from '../../components/ui';
import { useAsync } from '../../hooks';
import type { GameConfig, SyncRunResponse } from '../../types';

export function SyncPanel({ game, onSynced }: { game: GameConfig; onSynced: () => void }) {
  const [backfillPages, setBackfillPages] = useState(1);
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState<SyncRunResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const status = useAsync(() => api.syncStatus(game.key), [game.key]);

  const syncNow = async () => {
    setBusy(true);
    setError(null);
    setRes(null);
    try {
      const r = await api.syncNow(game.key, backfillPages);
      setRes(r);
      status.reload();
      if (r.log.inserted_count > 0) onSynced();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const s = status.data;

  return (
    <Card
      title="Đồng bộ tự động (Vietlott Scraper)"
      subtitle={
        s
          ? `Cập nhật gần nhất: ${fmtDateTime(s.last_synced)}`
          : 'Đang kiểm tra trạng thái đồng bộ…'
      }
      action={
        <button className="btn-primary" onClick={syncNow} disabled={busy}>
          <RefreshCw size={15} className={busy ? 'animate-spin' : ''} />
          {busy ? 'Đang đồng bộ…' : 'Đồng bộ kết quả mới nhất (Sync Now)'}
        </button>
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 px-3 py-2.5 text-xs dark:bg-slate-800/60">
          <div className="flex flex-wrap items-center gap-2 text-slate-600 dark:text-slate-300">
            <Clock size={14} className="text-indigo-500" />
            <span className="font-medium">Lịch chạy tự động:</span>
            {s?.scheduler_jobs.length ? (
              s.scheduler_jobs.map((j) => (
                <span key={j.id} className="rounded-md bg-white px-2 py-0.5 shadow-xs dark:bg-slate-900">
                  {j.name}
                </span>
              ))
            ) : (
              <span>Tắt</span>
            )}
          </div>
          <label className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
            <span>Số trang backfill:</span>
            <input
              type="number"
              min={1}
              max={250}
              value={backfillPages}
              onChange={(e) => setBackfillPages(Math.max(1, Math.min(250, Number(e.target.value) || 1)))}
              className="input w-16 py-1 text-center"
            />
          </label>
        </div>

        {error && <Alert>{error}</Alert>}
        {res && (
          <Alert kind={res.log.status === 'success' ? 'success' : 'error'}>
            {res.message}
          </Alert>
        )}

        {s && s.logs.length > 0 && (
          <div>
            <div className="label">Lịch sử chạy gần đây</div>
            <div className="max-h-44 overflow-auto rounded-lg border border-slate-200 text-xs dark:border-slate-800">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-left text-[11px] uppercase text-slate-500 dark:border-slate-800 dark:bg-slate-800/50">
                    <th className="px-2.5 py-1.5">Thời gian</th>
                    <th className="px-2.5 py-1.5">Nguồn</th>
                    <th className="px-2.5 py-1.5">Trạng thái</th>
                    <th className="px-2.5 py-1.5 text-right">Kết quả</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {s.logs.map((l) => (
                    <tr key={l.id}>
                      <td className="whitespace-nowrap px-2.5 py-1.5 text-slate-500">{fmtDateTime(l.finished_at)}</td>
                      <td className="px-2.5 py-1.5 font-mono text-slate-600 dark:text-slate-300">{l.trigger} (p={l.backfill_pages})</td>
                      <td className="px-2.5 py-1.5">
                        {l.status === 'success' ? (
                          <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                            <CheckCircle2 size={13} /> Thành công
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-red-600 dark:text-red-400" title={l.error_message ?? ''}>
                            <XCircle size={13} /> Lỗi
                          </span>
                        )}
                      </td>
                      <td className="px-2.5 py-1.5 text-right tabular-nums text-slate-600 dark:text-slate-300">
                        {l.status === 'success' ? `+${l.inserted_count} mới / ${l.skipped_count} trùng` : (l.error_message ?? '—').slice(0, 45)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
