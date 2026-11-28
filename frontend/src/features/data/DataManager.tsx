import { useState } from 'react';
import type { Draw, GameConfig } from '../../types';
import { HistoryTable } from './HistoryTable';
import { ImportPanel } from './ImportPanel';
import { ManualEntry } from './ManualEntry';
import { SyncPanel } from './SyncPanel';

export function DataManager({ game, onDataChanged }: { game: GameConfig; onDataChanged: () => void }) {
  const [version, setVersion] = useState(0);
  const [editing, setEditing] = useState<Draw | null>(null);
  const bump = () => {
    setVersion((v) => v + 1);
    onDataChanged();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 dark:text-white">Quản lý dữ liệu · {game.name}</h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">Nhập tay, đồng bộ tự động, import hàng loạt và tra cứu lịch sử quay thưởng.</p>
      </div>
      <SyncPanel game={game} onSynced={bump} />
      <div className="grid gap-6 xl:grid-cols-[420px_1fr]">
        <div className="space-y-6">
          <ManualEntry game={game} editing={editing} onSaved={bump} onCancelEdit={() => setEditing(null)} />
          <ImportPanel game={game} onImported={bump} />
        </div>
        <HistoryTable
          game={game}
          version={version}
          onEdit={(d) => {
            setEditing(d);
            window.scrollTo({ top: 0, behavior: 'smooth' });
          }}
          onChanged={onDataChanged}
        />
      </div>
    </div>
  );
}
