import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function isFiniteNumber(value: number | null | undefined): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

export function formatCurrency(value: number | null | undefined, decimals = 2): string {
  if (!isFiniteNumber(value)) return '—';
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatCompactCurrency(value: number | null | undefined): string {
  if (!isFiniteNumber(value)) return '—';
  const abs = Math.abs(value);
  const sign = value < 0 ? '-' : '';
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}T`;
  if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
  if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(1)}M`;
  if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(1)}K`;
  return formatCurrency(value, 0);
}

export function formatPercent(
  value: number | null | undefined,
  decimals = 1,
  showPlus = false,
): string {
  if (!isFiniteNumber(value)) return '—';
  const pct = value * 100;
  const sign = showPlus && pct > 0 ? '+' : '';
  return `${sign}${pct.toFixed(decimals)}%`;
}

export function formatMultiple(value: number | null | undefined, decimals = 1): string {
  if (!isFiniteNumber(value)) return '—';
  return `${value.toFixed(decimals)}x`;
}

export function formatNumber(value: number | null | undefined, decimals = 2): string {
  if (!isFiniteNumber(value)) return '—';
  return value.toFixed(decimals);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  return value.slice(0, 10);
}

const ACRONYMS = new Set([
  'DCF',
  'EBIT',
  'EBITDA',
  'FFO',
  'REIT',
  'SBC',
  'ROIC',
  'ROE',
  'QVM',
  'FCF',
  'EV',
  'SEC',
  'CAGR',
  'WACC',
  'NAV',
  'EPS',
  'TTM',
  'PE',
  'PB',
  'AI',
  'USD',
  'KPI',
  'PEAD',
  'FTS',
]);

export function humanizeToken(token: string | null | undefined): string {
  if (!token) return '—';
  return token
    .replace(/_/g, ' ')
    .split(/\s+/)
    .map((word) => {
      const upper = word.toUpperCase();
      if (ACRONYMS.has(upper)) return upper;
      return word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
    })
    .join(' ');
}
