/**
 * Client-side recurrence analysis for ghost-linked tickets.
 * Produces alert levels and category-specific tips.
 */

export type AlertLevel = 'none' | 'info' | 'warning' | 'critical';

export interface RecurrenceAnalysis {
  level: AlertLevel;
  count: number;
  avgIntervalDays: number | null;
  isAccelerating: boolean;
  tip: string | null;
}

/** Category-specific inspection tips for recurring issues. */
const CATEGORY_TIPS: Record<string, string> = {
  LEGAL_MOLD: 'Document baseboards and window seals thoroughly. Check for condensation patterns.',
  SAFETY_FIRE: 'Verify safety equipment status. Document all exit routes and hazards.',
  MEP_PLUMBING: 'Check pipe risers and ceilings below. Look for water stain age patterns.',
  MEP_HEATING: 'Inspect radiator valves and thermostat function across affected floors.',
  MEP_ELECTRIC: 'Check circuit breaker panel and junction boxes for scorch marks.',
};

/**
 * Analyze recurrence patterns from a set of related ticket dates.
 *
 * @param ticketDates - ISO date strings of related tickets, sorted oldest first
 * @param currentCategory - The category of the current ticket
 * @returns RecurrenceAnalysis with alert level and optional tip
 */
export function analyzeRecurrence(
  ticketDates: string[],
  currentCategory: string
): RecurrenceAnalysis {
  const count = ticketDates.length;

  if (count <= 1) {
    return { level: 'none', count, avgIntervalDays: null, isAccelerating: false, tip: null };
  }

  // Parse and sort dates
  const sorted = ticketDates
    .map((d) => new Date(d).getTime())
    .filter((t) => !isNaN(t))
    .sort((a, b) => a - b);

  // Compute intervals between consecutive tickets (in days)
  const intervals: number[] = [];
  for (let i = 1; i < sorted.length; i++) {
    intervals.push((sorted[i] - sorted[i - 1]) / (1000 * 60 * 60 * 24));
  }

  const avgIntervalDays =
    intervals.length > 0
      ? Math.round(intervals.reduce((a, b) => a + b, 0) / intervals.length)
      : null;

  // Detect acceleration: compare first half intervals to second half
  let isAccelerating = false;
  if (intervals.length >= 3) {
    const mid = Math.floor(intervals.length / 2);
    const firstHalf = intervals.slice(0, mid);
    const secondHalf = intervals.slice(mid);

    const avgFirst = firstHalf.reduce((a, b) => a + b, 0) / firstHalf.length;
    const avgSecond = secondHalf.reduce((a, b) => a + b, 0) / secondHalf.length;

    // Accelerating if second half intervals are at least 20% shorter
    if (avgSecond < avgFirst * 0.8) {
      isAccelerating = true;
    }
  }

  // Determine alert level
  let level: AlertLevel;
  if (count >= 3 && isAccelerating) {
    level = 'critical';
  } else if (count >= 3) {
    level = 'warning';
  } else if (count === 2) {
    level = 'info';
  } else {
    level = 'none';
  }

  const tip = CATEGORY_TIPS[currentCategory] ?? null;

  return { level, count, avgIntervalDays, isAccelerating, tip };
}
