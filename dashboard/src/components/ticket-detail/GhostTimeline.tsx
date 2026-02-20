import { Ghost, ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GhostTimelineEntry } from '@/types/api';
import { formatCategory, parseUTC } from '@/lib/utils';

interface GhostTimelineProps {
  timeline: GhostTimelineEntry[];
  currentTicketId: string;
}

export function GhostTimeline({ timeline, currentTicketId }: GhostTimelineProps) {
  if (timeline.length === 0) {
    return null;
  }

  return (
    <div
      className="rounded-xl border p-5"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.5s ease-out both',
      }}
    >
      <h3 className="text-lg font-semibold flex items-center gap-2 mb-6" style={{ color: 'var(--text-primary)' }}>
        <Ghost size={18} style={{ color: 'var(--warning)' }} />
        Ghost Timeline
        <span className="text-xs font-normal px-2 py-0.5 rounded-full" style={{ backgroundColor: 'rgba(255,171,0,0.15)', color: 'var(--warning)' }}>
          {timeline.length} occurrences
        </span>
      </h3>

      <div className="relative ml-4">
        {/* Vertical connecting line */}
        <div
          className="absolute left-3 top-2 bottom-2 w-0.5"
          style={{ backgroundColor: 'var(--border)' }}
        />

        <div className="space-y-6">
          {timeline.map((entry, i) => {
            const isCurrent = entry.ticket_id === currentTicketId;
            return (
              <div
                key={entry.ticket_id}
                className="relative pl-10"
                style={{ animation: `timelineFade 0.3s ease-out ${i * 0.1}s both` }}
              >
                {/* Date circle */}
                <div
                  className="absolute left-0 top-1 w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold"
                  style={{
                    backgroundColor: isCurrent ? 'var(--accent)' : 'var(--border)',
                    color: isCurrent ? '#fff' : 'var(--text-muted)',
                  }}
                >
                  {i + 1}
                </div>

                {/* Card */}
                <div
                  className="rounded-lg border p-4"
                  style={{
                    borderColor: isCurrent ? 'var(--accent)' : 'var(--border)',
                    backgroundColor: isCurrent ? 'rgba(0, 242, 255, 0.05)' : 'transparent',
                  }}
                >
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <span className="text-xs font-mono" style={{ color: 'var(--text-muted)' }}>
                      {parseUTC(entry.ticket_created_at).toLocaleDateString('de-DE')}
                    </span>
                    <span
                      className="px-2 py-0.5 rounded text-xs font-medium"
                      style={{ backgroundColor: 'rgba(255,171,0,0.15)', color: 'var(--warning)' }}
                    >
                      {formatCategory(entry.category)}
                    </span>
                    <span
                      className="px-2 py-0.5 rounded text-xs font-medium capitalize"
                      style={{
                        backgroundColor: entry.status === 'resolved' ? 'rgba(52,211,153,0.15)' : 'rgba(79,140,255,0.15)',
                        color: entry.status === 'resolved' ? 'var(--success)' : 'var(--accent)',
                      }}
                    >
                      {entry.status}
                    </span>
                    {isCurrent && (
                      <span className="px-2 py-0.5 rounded text-xs font-medium" style={{ backgroundColor: 'rgba(79,140,255,0.2)', color: 'var(--accent)' }}>
                        Current
                      </span>
                    )}
                  </div>

                  <p className="text-sm mb-2" style={{ color: 'var(--text-primary)' }}>{entry.description}</p>

                  {!isCurrent && (
                    <Link
                      to={`/ticket/${entry.ticket_id}`}
                      state={{ fromLabel: 'Ticket Detail' }}
                      className="inline-flex items-center gap-1.5 text-xs font-medium mb-2 transition-colors"
                      style={{ color: 'var(--accent)' }}
                      onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--accent-hover)'; }}
                      onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--accent)'; }}
                    >
                      View Original Report
                      <ExternalLink size={12} />
                    </Link>
                  )}

                  {entry.vendor_name && (
                    <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                      Vendor: {entry.vendor_name}
                    </div>
                  )}
                  {entry.inspection_notes && (
                    <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
                      Notes: {entry.inspection_notes}
                    </div>
                  )}
                  {entry.nlp_keywords.length > 0 && (
                    <div className="flex gap-1 mt-2">
                      {entry.nlp_keywords.map(kw => (
                        <span key={kw} className="px-1.5 py-0.5 rounded text-xs" style={{ backgroundColor: 'rgba(255,255,255,0.05)', color: 'var(--text-muted)' }}>
                          {kw}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
