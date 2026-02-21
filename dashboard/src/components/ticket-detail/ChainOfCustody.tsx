import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Eye, Edit3, FileText, Flag, ChevronDown, ChevronUp, Link2 } from 'lucide-react';
import { api } from '@/lib/api';
import { parseUTC } from '@/lib/utils';

interface AuditLogEntry {
  id: string;
  action: string;
  user_email: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

interface ChainOfCustodyProps {
  ticketId: string;
  scopeOrgId?: string | null;
}

const ACTION_CONFIG: Record<string, { Icon: typeof Eye; color: string; label: string }> = {
  viewed: { Icon: Eye, color: 'var(--text-secondary)', label: 'Viewed' },
  status_changed: { Icon: Edit3, color: 'var(--accent)', label: 'Status Changed' },
  report_generated: { Icon: FileText, color: 'var(--warning)', label: 'Report Generated' },
  flagged: { Icon: Flag, color: 'var(--danger)', label: 'Flagged' },
};

export function ChainOfCustody({ ticketId, scopeOrgId }: ChainOfCustodyProps) {
  const [expanded, setExpanded] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ['ticket-audit-log', ticketId, scopeOrgId],
    queryFn: () => api.getTicketAuditLog(ticketId, scopeOrgId),
    enabled: !!ticketId,
  });

  const entries: AuditLogEntry[] = data?.entries ?? [];
  const visibleEntries = expanded ? entries : entries.slice(0, 5);
  const hasMore = entries.length > 5;

  if (isLoading) {
    return (
      <div
        className="rounded-xl border p-5"
        style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
      >
        <h3 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
          Chain of Custody
        </h3>
        <div className="h-16 rounded mt-3" style={{ backgroundColor: 'rgba(255,255,255,0.03)', animation: 'pulse 1.5s infinite' }} />
      </div>
    );
  }

  return (
    <div
      className="rounded-xl border p-5 space-y-3"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.55s ease-out both',
      }}
    >
      <h3 className="text-sm font-semibold uppercase tracking-wider flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
        <Link2 size={14} />
        Chain of Custody
        {entries.length > 0 && (
          <span className="text-xs font-normal" style={{ color: 'var(--text-muted)' }}>
            ({entries.length})
          </span>
        )}
      </h3>

      {entries.length === 0 ? (
        <p className="text-xs py-2" style={{ color: 'var(--text-muted)' }}>
          No audit trail recorded yet.
        </p>
      ) : (
        <>
          <div className="space-y-2">
            {visibleEntries.map((entry) => {
              const cfg = ACTION_CONFIG[entry.action] ?? ACTION_CONFIG.viewed;
              const ActionIcon = cfg.Icon;

              return (
                <div
                  key={entry.id}
                  className="flex items-start gap-2.5 py-1.5"
                >
                  <div
                    className="flex-shrink-0 mt-0.5 w-5 h-5 rounded flex items-center justify-center"
                    style={{ backgroundColor: 'rgba(255,255,255,0.05)' }}
                  >
                    <ActionIcon size={11} style={{ color: cfg.color }} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-xs font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                        {entry.user_email}
                      </span>
                      <span className="text-xs" style={{ color: cfg.color }}>
                        {cfg.label}
                      </span>
                    </div>
                    <span
                      className="text-xs"
                      style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace", fontSize: 10 }}
                    >
                      {parseUTC(entry.created_at).toISOString().replace('T', ' ').slice(0, 19)} UTC
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          {hasMore && (
            <button
              onClick={() => setExpanded(!expanded)}
              className="flex items-center gap-1 text-xs font-medium cursor-pointer"
              style={{ color: 'var(--accent)', background: 'none', border: 'none', padding: 0 }}
            >
              {expanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              {expanded ? 'Show less' : `Show all ${entries.length}`}
            </button>
          )}
        </>
      )}
    </div>
  );
}
