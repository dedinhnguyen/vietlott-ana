import type { ReactNode } from 'react';

export const pad = (n: number) => String(n).padStart(2, '0');

type Variant = 'main' | 'special' | 'hot' | 'cold' | 'muted' | 'outline' | 'selected';
type Size = 'xs' | 'sm' | 'md' | 'lg';

const VARIANT: Record<Variant, string> = {
  main: 'bg-linear-to-br from-sky-400 to-indigo-600 text-white shadow-indigo-500/30',
  special: 'bg-linear-to-br from-amber-300 to-rose-600 text-white ring-2 ring-amber-300/70 shadow-rose-500/40',
  hot: 'bg-linear-to-br from-orange-400 to-red-600 text-white shadow-red-500/30',
  cold: 'bg-linear-to-br from-cyan-300 to-sky-600 text-white shadow-sky-500/30',
  muted: 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300 shadow-none',
  outline:
    'border border-slate-300 text-slate-600 hover:border-indigo-400 hover:text-indigo-600 dark:border-slate-600 dark:text-slate-300 shadow-none bg-white dark:bg-slate-800',
  selected: 'bg-linear-to-br from-emerald-400 to-teal-600 text-white shadow-emerald-500/30',
};

const SIZE: Record<Size, string> = {
  xs: 'h-6 w-6 text-[10px]',
  sm: 'h-8 w-8 text-xs',
  md: 'h-10 w-10 text-sm',
  lg: 'h-12 w-12 text-base',
};

export function Ball({
  n,
  variant = 'main',
  size = 'md',
  title,
  onClick,
}: {
  n: number;
  variant?: Variant;
  size?: Size;
  title?: string;
  onClick?: () => void;
}) {
  const Comp = onClick ? 'button' : 'span';
  return (
    <Comp
      type={onClick ? 'button' : undefined}
      title={title}
      onClick={onClick}
      className={`relative inline-flex shrink-0 select-none items-center justify-center rounded-full font-bold tabular-nums shadow-md transition ${SIZE[size]} ${VARIANT[variant]} ${onClick ? 'cursor-pointer active:scale-95' : ''}`}
    >
      {/* glossy highlight */}
      {variant !== 'muted' && variant !== 'outline' && (
        <span className="pointer-events-none absolute left-[18%] top-[10%] h-[30%] w-[45%] rounded-full bg-white/35 blur-[1px]" />
      )}
      <span className="relative">{pad(n)}</span>
    </Comp>
  );
}

export function BallSet({
  numbers,
  special,
  size = 'md',
  highlight,
}: {
  numbers: number[];
  special?: number | null;
  size?: Size;
  highlight?: (n: number) => Variant | undefined;
}) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {numbers.map((n) => (
        <Ball key={n} n={n} size={size} variant={highlight?.(n) ?? 'main'} />
      ))}
      {special != null && (
        <>
          <span className="mx-0.5 text-lg font-light text-slate-400">|</span>
          <Ball n={special} size={size} variant="special" title="Số đặc biệt" />
        </>
      )}
    </div>
  );
}

export function Card({
  title,
  subtitle,
  action,
  children,
  className = '',
}: {
  title?: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      {(title || action) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-2">
          <div>
            {title && <h3 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h3>}
            {subtitle && <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, hint, icon }: { label: string; value: ReactNode; hint?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="card flex items-start gap-3">
      {icon && <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400">{icon}</div>}
      <div className="min-w-0">
        <div className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</div>
        <div className="mt-1 text-xl font-bold text-slate-900 dark:text-white">{value}</div>
        {hint && <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{hint}</div>}
      </div>
    </div>
  );
}

export function Segmented<T extends string | number>({
  value,
  options,
  onChange,
}: {
  value: T;
  options: { value: T; label: ReactNode }[];
  onChange: (v: T) => void;
}) {
  return (
    <div className="inline-flex rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
      {options.map((o) => (
        <button
          key={String(o.value)}
          type="button"
          onClick={() => onChange(o.value)}
          className={`rounded-lg px-3 py-1.5 text-sm font-medium transition ${
            o.value === value
              ? 'bg-white text-indigo-600 shadow-sm dark:bg-slate-700 dark:text-white'
              : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white'
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Alert({ kind = 'error', children }: { kind?: 'error' | 'success' | 'info'; children: ReactNode }) {
  const cls = {
    error: 'border-red-200 bg-red-50 text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300',
    info: 'border-indigo-200 bg-indigo-50 text-indigo-700 dark:border-indigo-500/30 dark:bg-indigo-500/10 dark:text-indigo-300',
  }[kind];
  return <div className={`rounded-lg border px-3 py-2 text-sm ${cls}`}>{children}</div>;
}

export function Spinner({ label = 'Đang tải…' }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
      {label}
    </div>
  );
}

export const fmtDate = (s: string | null | undefined) => {
  if (!s) return '—';
  const [y, m, d] = s.split('-');
  return `${d}/${m}/${y}`;
};

export const fmtDateTime = (s: string | null | undefined) => {
  if (!s) return 'Chưa đồng bộ';
  const iso = s.endsWith('Z') || /[+-]\d{2}:?\d{2}$/.test(s) ? s : `${s}Z`;
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return s;
  return dt.toLocaleString('vi-VN', { hour12: false });
};

export const fmtMoney = (v: number | null | undefined) =>
  v == null ? '—' : v.toLocaleString('vi-VN') + ' ₫';
