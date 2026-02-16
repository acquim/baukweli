import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getRiskColor(riskScore: number): string {
  if (riskScore >= 75) return '#f87171'; // red
  if (riskScore >= 50) return '#fbbf24'; // yellow
  if (riskScore >= 25) return '#4f8cff'; // blue/accent
  return '#34d399'; // green
}

export function getGhostRateColor(rate: number): string {
  if (rate >= 60) return '#f87171';
  if (rate >= 30) return '#fbbf24';
  return '#34d399';
}

export function formatCategory(cat: string): string {
  return cat.replace(/_/g, ' ').replace(/^(MEP|LEGAL|SAFETY|STRUCTURAL)\s/, '$1 ');
}

export const STATUS_COLORS: Record<string, string> = {
  detected: '#4f8cff',
  assigned: '#fbbf24',
  inspected: '#a78bfa',
  resolved: '#34d399',
};

export const CATEGORY_COLORS = ['#4f8cff', '#f87171', '#fbbf24', '#34d399', '#a78bfa', '#fb923c', '#67e8f9', '#f472b6'];

export function getVendorRiskLevel(ghostRate: number): { label: string; color: string; bgColor: string } {
  if (ghostRate > 50) return { label: 'High', color: '#f87171', bgColor: 'rgba(248,113,113,0.15)' };
  if (ghostRate > 20) return { label: 'Med', color: '#fbbf24', bgColor: 'rgba(251,191,36,0.15)' };
  return { label: 'Low', color: '#34d399', bgColor: 'rgba(52,211,153,0.15)' };
}

export function formatCurrency(value: number | null): string {
  if (value == null) return '\u2014';
  return `\u20AC${value.toLocaleString('de-DE')}`;
}

/** Parse an ISO date string as UTC (backend returns naive UTC without Z suffix). */
export function parseUTC(iso: string): Date {
  return new Date(iso.endsWith('Z') ? iso : iso + 'Z');
}

export function formatTimeAgo(isoDate: string | null): string {
  if (!isoDate) return 'No inspections yet';
  const date = parseUTC(isoDate);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  if (diffDays === 0) return 'Today';
  if (diffDays === 1) return '1 day ago';
  if (diffDays < 30) return `${diffDays} days ago`;
  const diffMonths = Math.floor(diffDays / 30);
  if (diffMonths === 1) return '1 month ago';
  return `${diffMonths} months ago`;
}

export function formatRelativeTime(isoDate: string | null): string {
  if (!isoDate) return 'Never';
  const date = parseUTC(isoDate);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSecs = Math.floor(diffMs / 1000);
  if (diffSecs < 60) return 'Just now';
  const diffMins = Math.floor(diffSecs / 60);
  if (diffMins < 60) return `${diffMins} minute${diffMins === 1 ? '' : 's'} ago`;
  const diffHours = Math.floor(diffMins / 60);
  if (diffHours < 24) return `${diffHours} hour${diffHours === 1 ? '' : 's'} ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 30) return `${diffDays} day${diffDays === 1 ? '' : 's'} ago`;
  const diffMonths = Math.floor(diffDays / 30);
  return `${diffMonths} month${diffMonths === 1 ? '' : 's'} ago`;
}
