import { BarChart3, Database, Moon, Sparkles, Sun, TriangleAlert } from 'lucide-react';
import { useState } from 'react';
import { api } from './api';
import { Alert, Spinner } from './components/ui';
import { DataManager } from './features/data/DataManager';
import { Dashboard } from './features/dashboard/Dashboard';
import { Predictor } from './features/predict/Predictor';
import { useAsync, useTheme } from './hooks';
import type { GameKey } from './types';

type View = 'dashboard' | 'predict' | 'data';

const VIEWS: { key: View; label: string; icon: JSX.Element }[] = [
  { key: 'dashboard', label: 'Thống kê', icon: <BarChart3 size={16} /> },
  { key: 'predict', label: 'Dự đoán', icon: <Sparkles size={16} /> },
  { key: 'data', label: 'Dữ liệu', icon: <Database size={16} /> },
];

export default function App() {
  const { dark, toggle } = useTheme();
  const [gameKey, setGameKey] = useState<GameKey>('mega645');
  const [view, setView] = useState<View>('dashboard');
  const games = useAsync(() => api.games(), []);
  const game = games.data?.find((g) => g.key === gameKey);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/80 backdrop-blur dark:border-slate-800 dark:bg-slate-950/80">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-4 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-linear-to-br from-indigo-500 to-rose-500 text-sm font-black text-white shadow">
              VL
            </div>
            <div className="leading-tight">
              <div className="font-bold text-slate-900 dark:text-white">Vietlott Analytics</div>
              <div className="text-[11px] text-slate-500">Thống kê · Phân tích · Gợi ý</div>
            </div>
          </div>

          {/* game tabs */}
          <div className="flex rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
            {(games.data ?? []).map((g) => (
              <button
                key={g.key}
                onClick={() => setGameKey(g.key)}
                className={`rounded-lg px-4 py-1.5 text-sm font-semibold transition ${
                  g.key === gameKey
                    ? g.key === 'mega645'
                      ? 'bg-linear-to-r from-indigo-600 to-sky-500 text-white shadow'
                      : 'bg-linear-to-r from-rose-600 to-amber-500 text-white shadow'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                }`}
              >
                {g.name}
              </button>
            ))}
          </div>

          <nav className="flex gap-1 md:ml-auto">
            {VIEWS.map((v) => (
              <button
                key={v.key}
                onClick={() => setView(v.key)}
                className={`flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  view === v.key
                    ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800'
                }`}
              >
                {v.icon}
                {v.label}
              </button>
            ))}
          </nav>
          <button onClick={toggle} className="btn-ghost px-2.5" title="Đổi giao diện sáng/tối">
            {dark ? <Sun size={16} /> : <Moon size={16} />}
          </button>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        {games.error && <Alert>Không kết nối được API backend: {games.error}. Hãy chạy <code>uvicorn app.main:app</code> ở thư mục backend.</Alert>}
        {games.loading && <Spinner />}
        {game && (
          <div key={`${game.key}-${view}`}>
            {view === 'dashboard' && <Dashboard game={game} dark={dark} />}
            {view === 'predict' && <Predictor game={game} />}
            {view === 'data' && <DataManager game={game} onDataChanged={() => undefined} />}
          </div>
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto max-w-7xl px-4 py-5 text-xs text-slate-500 dark:text-slate-400">
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-300">
            <TriangleAlert size={16} className="mt-0.5 shrink-0" />
            <p>
              <b>Miễn trừ trách nhiệm:</b> Kết quả xổ số Vietlott là hoàn toàn ngẫu nhiên và độc lập giữa các kỳ quay. Mọi thống kê,
              phân tích và bộ số gợi ý trên công cụ này chỉ phục vụ mục đích <b>tham khảo thống kê</b>, không làm tăng xác suất trúng
              thưởng và không phải lời khuyên tham gia. Vui lòng chơi có trách nhiệm; sản phẩm chỉ dành cho người từ 18 tuổi.
            </p>
          </div>
          <p className="mt-3 text-center">Vietlott Analytics · FastAPI + React · Dữ liệu mẫu là dữ liệu giả lập theo đúng luật chơi.</p>
        </div>
      </footer>
    </div>
  );
}
