import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getRiskColor(riskScore: number): string {
  if (riskScore >= 75) return '#FF3B30'; // critical
  if (riskScore >= 50) return '#FFAB00'; // risk amber
  if (riskScore >= 25) return '#00F2FF'; // ukweli cyan
  return '#00C853'; // truth green
}

export function getGhostRateColor(rate: number): string {
  if (rate >= 60) return '#FF3B30';
  if (rate >= 30) return '#FFAB00';
  return '#00C853';
}

export function formatCategory(cat: string): string {
  return cat.replace(/_/g, ' ').replace(/^(MEP|LEGAL|SAFETY|STRUCTURAL)\s/, '$1 ');
}

export const STATUS_COLORS: Record<string, string> = {
  detected: '#5A7A94',
  assigned: '#FFAB00',
  inspected: '#00F2FF',
  work_done: '#FFD600',
  verified: '#00BFA5',
  resolved: '#00C853',
};

export const CATEGORY_COLORS = ['#00F2FF', '#FF3B30', '#FFAB00', '#00C853', '#8FA3B8', '#FF6B35', '#FFD600', '#5A7A94'];

export const COMPLIANCE_TAGS: Record<string, { label: string; color: string; bg: string }> = {
  LEGAL_MOLD: { label: 'Mietminderung Risk', color: 'var(--danger)', bg: 'rgba(255,59,48,0.15)' },
  SAFETY_FIRE: { label: 'Safety Code Violation', color: '#FF6B35', bg: 'rgba(255,107,53,0.15)' },
  MEP_ELECTRIC: { label: 'Safety Code Violation', color: '#FF6B35', bg: 'rgba(255,107,53,0.15)' },
  STRUCTURAL: { label: 'Structural Integrity', color: 'var(--warning)', bg: 'rgba(255,171,0,0.15)' },
};

export function getVendorRiskLevel(ghostRate: number): { label: string; color: string; bgColor: string } {
  if (ghostRate > 50) return { label: 'High', color: '#FF3B30', bgColor: 'rgba(255,59,48,0.15)' };
  if (ghostRate > 20) return { label: 'Med', color: '#FFAB00', bgColor: 'rgba(255,171,0,0.15)' };
  return { label: 'Low', color: '#00C853', bgColor: 'rgba(0,200,83,0.15)' };
}

export function getVendorStatusStyle(status: string): { label: string; color: string; bgColor: string } {
  switch (status) {
    case 'probation':
      return { label: 'Probation', color: '#FFAB00', bgColor: 'rgba(255,171,0,0.15)' };
    case 'blocked':
      return { label: 'Blocked', color: '#FF3B30', bgColor: 'rgba(255,59,48,0.15)' };
    case 'active':
    default:
      return { label: 'Active', color: '#00C853', bgColor: 'rgba(0,200,83,0.15)' };
  }
}

export function getHealthBadgeStyle(badge: string | null): { label: string; color: string; bgColor: string } {
  switch (badge) {
    case 'CRITICAL':
      return { label: 'Critical', color: '#FF3B30', bgColor: 'rgba(255,59,48,0.15)' };
    case 'WARNING':
      return { label: 'Warning', color: '#FFAB00', bgColor: 'rgba(255,171,0,0.15)' };
    case 'HEALTHY':
      return { label: 'Healthy', color: '#00C853', bgColor: 'rgba(0,200,83,0.15)' };
    default:
      return { label: '--', color: 'var(--text-muted)', bgColor: 'rgba(255,255,255,0.06)' };
  }
}

export function getReliabilityColor(index: number | null): string {
  if (index == null) return 'var(--text-muted)';
  if (index >= 70) return '#00C853';
  if (index >= 40) return '#FFAB00';
  return '#FF3B30';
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
