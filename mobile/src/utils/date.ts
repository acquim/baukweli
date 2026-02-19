/** Parse an ISO date string as UTC (backend returns naive UTC without Z suffix). */
export function parseUTC(iso: string): Date {
  return new Date(iso.endsWith('Z') ? iso : iso + 'Z');
}
