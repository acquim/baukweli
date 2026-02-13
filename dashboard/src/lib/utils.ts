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
