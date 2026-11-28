import { FileUp, ClipboardPaste, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { api } from '../../api';
import { Alert, Card, Segmented } from '../../components/ui';
import type { GameConfig, ImportReport } from '../../types';

export function ImportPanel({ game, onImported }: { game: GameConfig; onImported: () => void }) {
  const [tab, setTab] = useState<'paste' | 'file'>('paste');
  const [text, setText] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [policy, setPolicy] = useState<'skip' | 'update'>('skip');
  const [report, setReport] = useState<ImportReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const example = game.special_max
    ? '01031 28/11/2026 03 11 19 24 33 07\n01032 28/11/2026 05 08 17 26 35 | 12'
    : '01616 29/11/2026 04 09 18 27 36 44 13.500.000.000\n01617 02/12/2026 01 15 22 23 39 45';

  const submit = async () => {
    setBusy(true);
    setError(null);
    setReport(null);
    try {
      const r = tab === 'paste' ? await api.importText(game.key, text, policy) : await api.importFile(game.key, file!, policy);
      setReport(r);
      if (r.inserted || r.updated) onImported();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card
      title="Import dữ liệu hàng loạt"
      subtitle="Dán chuỗi dữ liệu thô hoặc tải file CSV / Excel"
      action={
        <Segmented
          value={tab}
          onChange={setTab}
          options={[
            { value: 'paste', label: <span className="flex items-center gap-1"><ClipboardPaste size={14} /> Dán</span> },
            { value: 'file', label: <span className="flex items-center gap-1"><FileUp size={14} /> File</span> },
          ]}
        />
      }
    >
      <div className="space-y-3">
        {tab === 'paste' ? (
          <>
            <textarea
              className="input h-40 font-mono text-xs"
              placeholder={example}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <p className="text-xs text-slate-500">
              Mỗi dòng: <code className="font-mono">mã_kỳ ngày {Array.from({ length: game.main_count }, (_, i) => `n${i + 1}`).join(' ')}{' '}
              {game.special_max ? 'số_ĐB' : '[jackpot]'}</code>. Phân cách bằng dấu cách, tab, phẩy, chấm phẩy hoặc “|”.
              Ngày: <code>YYYY-MM-DD</code> hoặc <code>DD/MM/YYYY</code>.
            </p>
          </>
        ) : (
          <div
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              setFile(e.dataTransfer.files[0] ?? null);
            }}
            className="flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 hover:border-indigo-400 dark:border-slate-700"
          >
            <Upload size={24} />
            {file ? <b className="text-slate-800 dark:text-white">{file.name}</b> : 'Kéo thả hoặc bấm để chọn file .csv / .xlsx / .txt'}
            <span className="text-xs">
              Cột: draw_id, draw_date, {Array.from({ length: game.main_count }, (_, i) => `num_${i + 1}`).join(', ')}
              {game.special_max ? ', special_num' : ', jackpot_value'}
            </span>
            <input
              ref={inputRef}
              type="file"
              accept=".csv,.txt,.xlsx,.xls"
              hidden
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-sm">
            <span className="text-slate-500">Kỳ đã tồn tại:</span>
            <select className="input w-auto py-1.5" value={policy} onChange={(e) => setPolicy(e.target.value as 'skip' | 'update')}>
              <option value="skip">Bỏ qua</option>
              <option value="update">Ghi đè</option>
            </select>
          </label>
          <div className="flex gap-2">
            <a className="btn-ghost" href={api.exportUrl(game.key)}>Export CSV</a>
            <button className="btn-primary" onClick={submit} disabled={busy || (tab === 'paste' ? !text.trim() : !file)}>
              {busy ? 'Đang import…' : 'Import'}
            </button>
          </div>
        </div>

        {error && <Alert>{error}</Alert>}
        {report && (
          <div className="space-y-2">
            <Alert kind={report.errors.length ? 'info' : 'success'}>
              Đã xử lý {report.total_lines} dòng · <b>{report.inserted}</b> thêm mới · <b>{report.updated}</b> cập nhật ·{' '}
              <b>{report.skipped}</b> bỏ qua · <b>{report.errors.length}</b> lỗi
            </Alert>
            {report.errors.length > 0 && (
              <div className="max-h-40 overflow-auto rounded-lg border border-red-200 text-xs dark:border-red-500/30">
                {report.errors.map((e) => (
                  <div key={e.line} className="flex gap-2 border-b border-red-100 px-2 py-1 last:border-0 dark:border-red-500/10">
                    <span className="w-12 shrink-0 font-mono text-red-500">L{e.line}</span>
                    <span className="flex-1 text-red-700 dark:text-red-300">{e.error}</span>
                    <span className="hidden max-w-[40%] truncate font-mono text-slate-400 md:block">{e.raw}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </Card>
  );
}
