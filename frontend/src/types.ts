export type GameKey = 'mega645' | 'lotto535';

export interface GameConfig {
  key: GameKey;
  name: string;
  main_count: number;
  main_max: number;
  special_max: number | null;
  has_jackpot: boolean;
  low_max: number;
}

export interface Draw {
  id: number;
  draw_id: string;
  draw_date: string;
  numbers: number[];
  special_num: number | null;
  jackpot_value: number | null;
}

export interface DrawInput {
  draw_id: string;
  draw_date: string;
  numbers: number[];
  special_num?: number | null;
  jackpot_value?: number | null;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ImportReport {
  total_lines: number;
  inserted: number;
  updated: number;
  skipped: number;
  errors: { line: number; raw: string; error: string }[];
}

export type FreqStatus = 'hot' | 'cold' | 'neutral';
export type GapStatus = 'fresh' | 'due' | 'overdue';

export interface FrequencySection {
  expected: number;
  items: { number: number; count: number; pct: number; z: number; status: FreqStatus }[];
  hot: number[];
  cold: number[];
}

export interface GapItem {
  number: number;
  current_gap: number;
  avg_gap: number;
  max_gap: number;
  ratio: number;
  status: GapStatus;
  appearances: number;
  last_draw_id: string | null;
  last_date: string | null;
}

export interface GapSection {
  expected_gap: number;
  items: GapItem[];
}

export interface DistItem {
  key: number;
  label: string;
  count: number;
  pct: number;
}

export interface Analytics {
  game: GameConfig;
  window: number;
  total_draws: number;
  date_range: { from: string | null; to: string | null };
  latest: Omit<Draw, 'id'> | null;
  frequency: FrequencySection | null;
  gaps: GapSection | null;
  structure: {
    low_max: number;
    even_odd: DistItem[];
    high_low: DistItem[];
    sum: {
      mean: number;
      std: number;
      median: number;
      min: number;
      max: number;
      zone_low: number;
      zone_high: number;
      theoretical_mean: number;
      theoretical_std: number;
      histogram: { bin: string; start: number; end: number; count: number; expected: number; in_zone: boolean }[];
      series: number[];
    };
    consecutive: { with_pair_pct: number; distribution: { run: number; label: string; count: number }[] };
  } | null;
  pairs: { matrix: number[][]; max: number; expected: number; top: { a: number; b: number; count: number }[] } | null;
  special: { frequency: FrequencySection; gaps: GapSection } | null;
}

export type PredictMode = 'weighted' | 'balanced' | 'ml';

export interface Ticket {
  numbers: number[];
  special_num: number | null;
  score: number;
  explanation: string;
  stats: {
    even: number;
    odd: number;
    high: number;
    low: number;
    sum: number;
    sum_in_zone: boolean;
    due: number[];
    overdue: number[];
    hot: number[];
    max_run: number;
  };
}

export interface PredictionResult {
  game: GameKey;
  mode: PredictMode;
  mode_label: string;
  window: number;
  based_on_draws: number;
  tickets: Ticket[];
  meta: Record<string, any>;
  disclaimer: string;
}

export interface ScrapeLog {
  id: number;
  game_key: string;
  trigger: string;
  status: 'success' | 'error';
  backfill_pages: number;
  fetched_count: number;
  inserted_count: number;
  skipped_count: number;
  error_message: string | null;
  started_at: string;
  finished_at: string;
}

export interface SyncStatus {
  game: string;
  last_synced: string | null;
  last_status: string | null;
  logs: ScrapeLog[];
  scheduler_jobs: { id: string; name: string; next_run_time: string | null }[];
}

export interface SyncRunResponse {
  log: ScrapeLog;
  message: string;
}
