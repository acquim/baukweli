import { describe, it, expect } from 'vitest';
import { getRiskColor, getGhostRateColor, formatCategory, formatTimeAgo, cn, STATUS_COLORS, CATEGORY_COLORS, getVendorRiskLevel, formatCurrency } from './utils';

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

describe('STATUS_COLORS', () => {
  it('has entries for all ticket statuses', () => {
    expect(STATUS_COLORS.detected).toBe('#4f8cff');
    expect(STATUS_COLORS.assigned).toBe('#fbbf24');
    expect(STATUS_COLORS.inspected).toBe('#a78bfa');
    expect(STATUS_COLORS.resolved).toBe('#34d399');
  });
});

describe('CATEGORY_COLORS', () => {
  it('has at least 8 colors', () => {
    expect(CATEGORY_COLORS.length).toBeGreaterThanOrEqual(8);
  });
});

describe('getVendorRiskLevel', () => {
  it('returns High for ghost rate > 50', () => {
    const result = getVendorRiskLevel(51);
    expect(result.label).toBe('High');
    expect(result.color).toBe('#f87171');
  });

  it('returns Med for ghost rate > 20', () => {
    const result = getVendorRiskLevel(21);
    expect(result.label).toBe('Med');
    expect(result.color).toBe('#fbbf24');
  });

  it('returns Low for ghost rate <= 20', () => {
    const result = getVendorRiskLevel(20);
    expect(result.label).toBe('Low');
    expect(result.color).toBe('#34d399');
  });
});

describe('formatCurrency', () => {
  it('returns em dash for null', () => {
    expect(formatCurrency(null)).toBe('\u2014');
  });

  it('formats number with euro sign', () => {
    const result = formatCurrency(1500);
    expect(result).toContain('\u20AC');
    expect(result).toContain('1');
    expect(result).toContain('500');
  });
});

describe('formatTimeAgo', () => {
  it('returns "No inspections yet" for null', () => {
    expect(formatTimeAgo(null)).toBe('No inspections yet');
  });

  it('returns "Today" for recent dates', () => {
    const now = new Date().toISOString();
    expect(formatTimeAgo(now)).toBe('Today');
  });

  it('returns "1 day ago" for yesterday', () => {
    const yesterday = new Date(Date.now() - 86400000).toISOString();
    expect(formatTimeAgo(yesterday)).toBe('1 day ago');
  });

  it('returns days ago for recent dates', () => {
    const fiveDaysAgo = new Date(Date.now() - 5 * 86400000).toISOString();
    expect(formatTimeAgo(fiveDaysAgo)).toBe('5 days ago');
  });

  it('returns months for old dates', () => {
    const sixtyDaysAgo = new Date(Date.now() - 60 * 86400000).toISOString();
    expect(formatTimeAgo(sixtyDaysAgo)).toBe('2 months ago');
  });
});
