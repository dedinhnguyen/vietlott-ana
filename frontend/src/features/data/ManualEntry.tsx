import { Save, X } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../../api';
import { Alert, Ball, Card, pad } from '../../components/ui';
import type { Draw, GameConfig } from '../../types';

const today = () => new Date().toISOString().slice(0, 10);

/** Client-side mirror of the backend validation (backend remains the source of truth). */
export function validateDraw(game: GameConfig, drawId: string, date: string, nums: number[], special: number | null): string[] {
  const errs: string[] = [];
  if (!/^#?\d{1,10}$/.test(drawId.trim())) errs.push('Mã kỳ quay chỉ gồm chữ số');
  if (!date) errs.push('Chưa chọn ngày quay');
  if (nums.length !== game.main_count) errs.push(`Cần chọn đúng ${game.main_count} số chính (đã chọn ${nums.length})`);
  if (new Set(nums).size !== nums.length) errs.push('Có số bị trùng');
  if (nums.some((n) => n < 1 || n > game.main_max)) errs.push(`Số chính phải trong 01-${game.main_max}`);
  if (game.special_max) {
    if (special == null) errs.push(`Chưa chọn số đặc biệt (01-${pad(game.special_max)})`);
    else if (special < 1 || special > game.special_max) errs.push(`Số đặc biệt phải trong 01-${pad(game.special_max)}`);
  }
  return errs;
}

export function ManualEntry({ game, editing, onSaved, onCancelEdit }: {
  game: GameConfig;
  editing: Draw | null;
  onSaved: () => void;
  onCancelEdit: () => void;
}) {
  const [drawId, setDrawId] = useState('');
  const [date, setDate] = useState(today());
  const [nums, setNums] = useState<number[]>([]);
  const [special, setSpecial] = useState<number | null>(null);
  const [jackpot, setJackpot] = useState('');
  const [typed, setTyped] = useState('');
  const [errors, setErrors] = useState<string[]>([]);
  const [ok, setOk] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const reset = () => {
    setDrawId('');
    setNums([]);
    setSpecial(null);
    setJackpot('');
    setTyped('');
    setErrors([]);
  };

  useEffect(() => {
    if (editing) {
      setDrawId(editing.draw_id);
      setDate(editing.draw_date);
      setNums(editing.numbers);
      setSpecial(editing.special_num);
      setJackpot(editing.jackpot_value ? String(editing.jackpot_value) : '');
      setErrors([]);
      setOk(null);
    } else reset();
  }, [editing, game.key]);

  const toggle = (n: number) => {
    setOk(null);
    setNums((cur) => (cur.includes(n) ? cur.filter((x) => x !== n) : cur.length >= game.main_count ? cur : [...cur, n].sort((a, b) => a - b)));
  };

  // quick typing: "05 12 19 27 33 41"
  const applyTyped = (v: string) => {
    setTyped(v);
    const parsed = (v.match(/\d+/g) ?? []).map(Number);
    if (parsed.length) setNums(parsed.slice(0, game.main_count));
    if (game.special_max && parsed.length > game.main_count) setSpecial(parsed[game.main_count]);
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const sorted = [...nums].sort((a, b) => a - b);
    const errs = validateDraw(game, drawId, date, sorted, special);
    setErrors(errs);
    if (errs.length) return;
    setSaving(true);
    try {
      const body = {
        draw_id: drawId.trim().replace('#', ''),
        draw_date: date,
        numbers: sorted,
        special_num: game.special_max ? special : null,
        jackpot_value: game.has_jackpot && jackpot ? Number(jackpot.replace(/\D/g, '')) : null,
      };
      if (editing) await api.update(game.key, editing.id, body);
      else await api.create(game.key, body);
      setOk(editing ? `Đã cập nhật kỳ #${body.draw_id}` : `Đã lưu kỳ #${body.draw_id.padStart(5, '0')}`);
      reset();
      onSaved();
      if (editing) onCancelEdit();
    } catch (err) {
      setErrors([(err as Error).message]);
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card
      title={editing ? `Sửa kỳ #${editing.draw_id}` : 'Nhập kết quả thủ công'}
      subtitle={`Chọn ${game.main_count} số chính (01-${game.main_max})${game.special_max ? ` và 1 số đặc biệt (01-${pad(game.special_max)})` : ''}`}
      action={editing && <button className="btn-ghost px-2 py-1 text-xs" onClick={onCancelEdit}><X size={14} /> Hủy</button>}
    >
      <form onSubmit={submit} className="space-y-4">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="label">Mã kỳ</label>
            <input className="input" placeholder="01234" value={drawId} onChange={(e) => setDrawId(e.target.value)} />
          </div>
          <div>
            <label className="label">Ngày quay</label>
            <input className="input" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
          </div>
        </div>

        <div>
          <label className="label">Nhập nhanh</label>
          <input
            className="input font-mono"
            placeholder={game.special_max ? '05 12 19 27 33 07  (5 số + số ĐB)' : '05 12 19 27 33 41'}
            value={typed}
            onChange={(e) => applyTyped(e.target.value)}
          />
        </div>

        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <span className="label !mb-0">Số chính · {nums.length}/{game.main_count}</span>
            {nums.length > 0 && (
              <button type="button" className="text-xs text-indigo-600 hover:underline" onClick={() => setNums([])}>Xóa chọn</button>
            )}
          </div>
          <div className="grid grid-cols-9 gap-1.5 sm:grid-cols-10">
            {Array.from({ length: game.main_max }, (_, i) => i + 1).map((n) => (
              <Ball key={n} n={n} size="sm" variant={nums.includes(n) ? 'main' : 'outline'} onClick={() => toggle(n)} />
            ))}
          </div>
        </div>

        {game.special_max && (
          <div>
            <span className="label">Số đặc biệt</span>
            <div className="flex flex-wrap gap-1.5">
              {Array.from({ length: game.special_max }, (_, i) => i + 1).map((n) => (
                <Ball key={n} n={n} size="sm" variant={special === n ? 'special' : 'outline'} onClick={() => setSpecial(special === n ? null : n)} />
              ))}
            </div>
          </div>
        )}

        {game.has_jackpot && (
          <div>
            <label className="label">Giá trị Jackpot (tùy chọn, VNĐ)</label>
            <input className="input" inputMode="numeric" placeholder="15000000000" value={jackpot} onChange={(e) => setJackpot(e.target.value)} />
          </div>
        )}

        {errors.length > 0 && (
          <Alert>
            <ul className="list-inside list-disc">{errors.map((e) => <li key={e}>{e}</li>)}</ul>
          </Alert>
        )}
        {ok && <Alert kind="success">{ok}</Alert>}

        <button type="submit" className="btn-primary w-full" disabled={saving}>
          <Save size={16} /> {saving ? 'Đang lưu…' : editing ? 'Cập nhật' : 'Lưu kỳ quay'}
        </button>
      </form>
    </Card>
  );
}
