import { useState } from 'react';
import { Ghost, ExternalLink, Database, ClipboardCheck, MessageSquare, AlertTriangle, Camera } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { GhostTimelineEntry } from '@/types/api';
import { formatCategory, parseUTC } from '@/lib/utils';
import { PhotoCompareModal } from './PhotoCompareModal';

interface GhostTimelineProps {
  timeline: GhostTimelineEntry[];
  currentTicketId: string;
}

const SOURCE_ICON: Record<string, { Icon: typeof Database; color: string; label: string }> = {
  erp_import: { Icon: Database, color: 'var(--accent)', label: 'ERP Import' },
  caretaker_log: { Icon: ClipboardCheck, color: 'var(--success)', label: 'Caretaker Log' },
  tenant_report: { Icon: MessageSquare, color: 'var(--warning)', label: 'Tenant Report' },
};

function GapWarning({ days }: { days: number }) {
  const isDanger = days > 30;
  const color = isDanger ? 'var(--danger)' : 'var(--warning)';
  const bg = isDanger ? 'rgba(255,59,48,0.1)' : 'rgba(255,171,0,0.1)';

  return (
    <div className="relative pl-10 py-1" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      {/* Dashed connector line segment */}
      <div
        className="absolute left-3 top-0 bottom-0 w-0.5"
        style={{
          background: `repeating-linear-gradient(to bottom, ${color} 0px, ${color} 4px, transparent 4px, transparent 8px)`,
        }}
      />
      <div
        className="flex items-center gap-2 px-3 py-1.5 rounded-md text-xs font-medium"
        style={{ backgroundColor: bg, color }}
      >
        <AlertTriangle size={12} />
        {days} days {isDanger ? 'unaccounted' : 'gap'}
      </div>
    </div>
  );
}

export function GhostTimeline({ timeline, currentTicketId }: GhostTimelineProps) {
  const [compareData, setCompareData] = useState<{
    olderDate: string;
    newerDate: string;
    olderPhotos: string[];
    newerPhotos: string[];
  } | null>(null);

  if (timeline.length === 0) {
    return null;
  }

  const handleCompare = (olderEntry: GhostTimelineEntry, newerEntry: GhostTimelineEntry) => {
    setCompareData({
      olderDate: parseUTC(olderEntry.ticket_created_at).toLocaleDateString('de-DE'),
      newerDate: parseUTC(newerEntry.ticket_created_at).toLocaleDateString('de-DE'),
      olderPhotos: olderEntry.photo_urls,
      newerPhotos: newerEntry.photo_urls,
    });
  };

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

        <div className="space-y-1">
          {timeline.map((entry, i) => {
            const isCurrent = entry.ticket_id === currentTicketId;
            const source = SOURCE_ICON[entry.source_type] ?? SOURCE_ICON.erp_import;
            const SourceIcon = source.Icon;

            // Check if adjacent entry has photos for comparison
            const nextEntry = i < timeline.length - 1 ? timeline[i + 1] : null;
            const canCompare = nextEntry && entry.photo_urls.length > 0 && nextEntry.photo_urls.length > 0;

            // Build source label with ERP name
            const sourceLabel = entry.source_type === 'erp_import' && entry.erp_source_name
              ? `ERP Import (${entry.erp_source_name})`
              : source.label;

            return (
              <div key={entry.ticket_id}>
                {/* Gap warning between entries */}
                {entry.gap_days_from_previous != null && entry.gap_days_from_previous > 14 && (
                  <GapWarning days={entry.gap_days_from_previous} />
                )}

                <div
                  className="relative pl-10 py-2"
                  style={{ animation: `timelineFade 0.3s ease-out ${i * 0.1}s both` }}
                >
                  {/* Source type icon */}
                  <div
                    className="absolute left-0 top-3 w-6 h-6 rounded-full flex items-center justify-center"
                    style={{
                      backgroundColor: isCurrent ? 'var(--accent)' : 'var(--border)',
                      color: isCurrent ? '#fff' : source.color,
                    }}
                    title={sourceLabel}
                  >
                    <SourceIcon size={12} />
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
                      <span className="text-xs" style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}>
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
                      <span
                        className="px-2 py-0.5 rounded text-xs font-medium"
                        style={{ backgroundColor: 'rgba(255,255,255,0.05)', color: source.color }}
                      >
                        {sourceLabel}
                      </span>
                      {isCurrent && (
                        <span className="px-2 py-0.5 rounded text-xs font-medium" style={{ backgroundColor: 'rgba(79,140,255,0.2)', color: 'var(--accent)' }}>
                          Current
                        </span>
                      )}
                    </div>

                    <p className="text-sm mb-2" style={{ color: 'var(--text-primary)' }}>{entry.description}</p>

                    <div className="flex items-center gap-3 flex-wrap">
                      {!isCurrent && (
                        <Link
                          to={`/ticket/${entry.ticket_id}`}
                          state={{ fromLabel: 'Ticket Detail' }}
                          className="inline-flex items-center gap-1.5 text-xs font-medium transition-colors"
                          style={{ color: 'var(--accent)' }}
                          onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--accent-hover)'; }}
                          onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--accent)'; }}
                        >
                          View Original Report
                          <ExternalLink size={12} />
                        </Link>
                      )}

                      {entry.photo_count > 0 && (
                        <span className="inline-flex items-center gap-1 text-xs" style={{ color: 'var(--text-muted)' }}>
                          <Camera size={12} /> {entry.photo_count} photo{entry.photo_count !== 1 ? 's' : ''}
                        </span>
                      )}

                      {canCompare && (
                        <button
                          onClick={() => handleCompare(entry, nextEntry!)}
                          className="inline-flex items-center gap-1.5 text-xs font-medium cursor-pointer transition-colors"
                          style={{ color: 'var(--accent)', backgroundColor: 'rgba(0,242,255,0.1)', border: 'none', borderRadius: 4, padding: '2px 8px' }}
                          onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'rgba(0,242,255,0.2)'; }}
                          onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'rgba(0,242,255,0.1)'; }}
                        >
                          <Camera size={12} />
                          Compare Photos
                        </button>
                      )}
                    </div>

                    {entry.vendor_name && (
                      <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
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
              </div>
            );
          })}
        </div>
      </div>

      {compareData && (
        <PhotoCompareModal
          olderDate={compareData.olderDate}
          newerDate={compareData.newerDate}
          olderPhotos={compareData.olderPhotos}
          newerPhotos={compareData.newerPhotos}
          onClose={() => setCompareData(null)}
        />
      )}
    </div>
  );
}
