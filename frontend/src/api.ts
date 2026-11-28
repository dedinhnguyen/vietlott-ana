import type {
  Analytics,
  Draw,
  DrawInput,
  GameConfig,
  GameKey,
  ImportReport,
  Page,
  PredictMode,
  PredictionResult,
  SyncRunResponse,
  SyncStatus,
} from './types';

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? '/api';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init);
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') msg = body.detail;
      else if (Array.isArray(body.detail))
        msg = body.detail.map((d: any) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`).join('; ');
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, msg);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});

export interface ListParams {
  page?: number;
  page_size?: number;
  search?: string;
  date_from?: string;
  date_to?: string;
}

export const api = {
  games: () => request<GameConfig[]>('/games'),
  list: (g: GameKey, p: ListParams) => {
    const q = new URLSearchParams();
    Object.entries(p).forEach(([k, v]) => v !== undefined && v !== '' && q.set(k, String(v)));
    return request<Page<Draw>>(`/${g}/results?${q}`);
  },
  create: (g: GameKey, d: DrawInput) => request<Draw>(`/${g}/results`, json('POST', d)),
  update: (g: GameKey, id: number, d: DrawInput) => request<Draw>(`/${g}/results/${id}`, json('PUT', d)),
  remove: (g: GameKey, id: number) => request<void>(`/${g}/results/${id}`, { method: 'DELETE' }),
  importText: (g: GameKey, text: string, on_conflict: 'skip' | 'update') =>
    request<ImportReport>(`/${g}/import/text`, json('POST', { text, on_conflict })),
  importFile: (g: GameKey, file: File, on_conflict: 'skip' | 'update') => {
    const fd = new FormData();
    fd.append('file', file);
    fd.append('on_conflict', on_conflict);
    return request<ImportReport>(`/${g}/import/file`, { method: 'POST', body: fd });
  },
  exportUrl: (g: GameKey) => `${BASE}/${g}/export.csv`,
  analytics: (g: GameKey, window: number) => request<Analytics>(`/${g}/analytics?window=${window}`),
  predict: (g: GameKey, mode: PredictMode, count: number, window: number) =>
    request<PredictionResult>(`/${g}/predict`, json('POST', { mode, count, window })),
  syncNow: (g: GameKey, backfill_pages = 1) =>
    request<SyncRunResponse>(`/${g}/sync`, json('POST', { backfill_pages })),
  syncStatus: (g: GameKey) => request<SyncStatus>(`/${g}/sync/status`),
};
