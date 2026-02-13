import { describe, it, expect } from 'vitest';
import { getRiskColor, getGhostRateColor, formatCategory, cn } from './utils';

describe('getRiskColor', () => {
  it('returns red for risk >= 75', () => {
    expect(getRiskColor(75)).toBe('#f87171');
    expect(getRiskColor(100)).toBe('#f87171');
  });

  it('returns yellow for risk >= 50', () => {
    expect(getRiskColor(50)).toBe('#fbbf24');
    expect(getRiskColor(74)).toBe('#fbbf24');
  });

  it('returns blue/accent for risk >= 25', () => {
    expect(getRiskColor(25)).toBe('#4f8cff');
    expect(getRiskColor(49)).toBe('#4f8cff');
  });

  it('returns green for risk < 25', () => {
    expect(getRiskColor(0)).toBe('#34d399');
    expect(getRiskColor(24)).toBe('#34d399');
  });
});

describe('getGhostRateColor', () => {
  it('returns red for rate >= 60', () => {
    expect(getGhostRateColor(60)).toBe('#f87171');
    expect(getGhostRateColor(100)).toBe('#f87171');
  });

  it('returns yellow for rate >= 30', () => {
    expect(getGhostRateColor(30)).toBe('#fbbf24');
    expect(getGhostRateColor(59)).toBe('#fbbf24');
  });

  it('returns green for rate < 30', () => {
    expect(getGhostRateColor(0)).toBe('#34d399');
    expect(getGhostRateColor(29)).toBe('#34d399');
  });
});

describe('formatCategory', () => {
  it('replaces underscores with spaces', () => {
    expect(formatCategory('LEGAL_MOLD')).toBe('LEGAL MOLD');
  });

  it('handles MEP prefix categories', () => {
    expect(formatCategory('MEP_PLUMBING')).toBe('MEP PLUMBING');
    expect(formatCategory('MEP_HEATING')).toBe('MEP HEATING');
  });

  it('handles STRUCTURAL prefix categories', () => {
    expect(formatCategory('STRUCTURAL_FACADE')).toBe('STRUCTURAL FACADE');
  });

  it('handles SAFETY prefix categories', () => {
    expect(formatCategory('SAFETY_FIRE')).toBe('SAFETY FIRE');
  });
});

describe('cn', () => {
  it('merges class names', () => {
    expect(cn('px-4', 'py-2')).toBe('px-4 py-2');
  });

  it('handles conditional classes', () => {
    expect(cn('px-4', false && 'py-2')).toBe('px-4');
  });

  it('merges conflicting tailwind classes', () => {
    expect(cn('px-4', 'px-6')).toBe('px-6');
  });
});
