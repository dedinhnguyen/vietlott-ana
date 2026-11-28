import { useCallback, useEffect, useRef, useState } from 'react';

/** Minimal async-data hook with stale-response protection. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const reqId = useRef(0);

  const run = useCallback(() => {
    const id = ++reqId.current;
    setLoading(true);
    setError(null);
    fn()
      .then((d) => id === reqId.current && setData(d))
      .catch((e: Error) => id === reqId.current && setError(e.message))
      .finally(() => id === reqId.current && setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(run, [run]);
  return { data, error, loading, reload: run };
}

export function useTheme() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'));
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('theme', dark ? 'dark' : 'light');
  }, [dark]);
  return { dark, toggle: () => setDark((d) => !d) };
}

/** Recharts colours that follow the theme. */
export function useChartTheme(dark: boolean) {
  return {
    grid: dark ? '#1e293b' : '#e2e8f0',
    axis: dark ? '#94a3b8' : '#64748b',
    hot: '#ef4444',
    cold: '#0ea5e9',
    neutral: dark ? '#6366f1' : '#818cf8',
    accent: '#6366f1',
    line: dark ? '#fbbf24' : '#f59e0b',
    tooltipBg: dark ? '#0f172a' : '#ffffff',
  };
}
