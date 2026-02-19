import { useParams, Link, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, AlertTriangle } from 'lucide-react';
import { api } from '@/lib/api';
import { formatCategory } from '@/lib/utils';
import { EvidenceVault } from '@/components/ticket-detail/EvidenceVault';
import { GhostTimeline } from '@/components/ticket-detail/GhostTimeline';
import { EvidenceReadyMeter } from '@/components/ticket-detail/EvidenceReadyMeter';
import { ActionSidebar } from '@/components/ticket-detail/ActionSidebar';
import { HeatmapCorrelation } from '@/components/ticket-detail/HeatmapCorrelation';

export function TicketDetailPage() {
  const { ticketId } = useParams<{ ticketId: string }>();
  const navigate = useNavigate();

  const { data: evidence, isLoading, error } = useQuery({
    queryKey: ['ticket-evidence', ticketId],
    queryFn: () => api.getTicketEvidence(ticketId!),
    enabled: !!ticketId,
  });

  const { data: heatmap } = useQuery({
    queryKey: ['building-heatmap', evidence?.building_id],
    queryFn: () => api.getBuildingHeatmap(evidence!.building_id),
    enabled: !!evidence?.building_id,
  });

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <div className="h-8 w-48 rounded" style={{ backgroundColor: 'var(--bg-card)', animation: 'pulse 1.5s infinite' }} />
        <div className="h-64 rounded-xl" style={{ backgroundColor: 'var(--bg-card)', animation: 'pulse 1.5s infinite' }} />
      </div>
    );
  }

  if (error || !evidence) {
    return (
      <div className="p-6">
        <Link to="/" className="inline-flex items-center gap-2 text-sm mb-4" style={{ color: 'var(--accent)' }}>
          <ArrowLeft size={16} /> Back to Dashboard
        </Link>
        <div className="flex items-center gap-3 p-4 rounded-xl border" style={{ borderColor: 'var(--danger)', backgroundColor: 'rgba(248,113,113,0.1)', color: 'var(--danger)' }}>
          <AlertTriangle size={20} />
          <span>Ticket not found or failed to load.</span>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 space-y-6 max-w-7xl">
      {/* Breadcrumb */}
      <Link to="/" className="inline-flex items-center gap-2 text-sm" style={{ color: 'var(--accent)' }}>
        <ArrowLeft size={16} /> Back to Dashboard
      </Link>

      {/* Ticket Header */}
      <div style={{ animation: 'slideUp 0.2s ease-out both' }}>
        <div className="flex items-center gap-3 flex-wrap mb-2">
          <span
            className="px-3 py-1 rounded-full text-sm font-semibold"
            style={{ backgroundColor: 'rgba(251,191,36,0.15)', color: 'var(--warning)' }}
          >
            {formatCategory(evidence.category)}
          </span>
          <span
            className="px-3 py-1 rounded-full text-sm font-medium capitalize"
            style={{
              backgroundColor: evidence.status === 'resolved' ? 'rgba(52,211,153,0.15)' : 'rgba(79,140,255,0.15)',
              color: evidence.status === 'resolved' ? 'var(--success)' : 'var(--accent)',
            }}
          >
            {evidence.status}
          </span>
          {evidence.is_ghost && (
            <span className="px-3 py-1 rounded-full text-sm font-medium" style={{ backgroundColor: 'rgba(248,113,113,0.15)', color: 'var(--danger)' }}>
              Ghost Ticket
            </span>
          )}
          {evidence.human_flagged && (
            <span className="px-3 py-1 rounded-full text-sm font-medium" style={{ backgroundColor: 'rgba(167,139,250,0.15)', color: '#a78bfa' }}>
              Flagged
            </span>
          )}
        </div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>{evidence.description}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {evidence.building_address} {evidence.unit_id ? `· Unit ${evidence.unit_id}` : ''} · {evidence.building_erp_id}
        </p>
      </div>

      {/* Main grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left column */}
        <div className="lg:col-span-2 space-y-6">
          <EvidenceVault
            inspections={evidence.inspections}
            buildingId={evidence.building_id}
            buildingAddress={evidence.building_address}
          />
          <GhostTimeline timeline={evidence.ghost_timeline} currentTicketId={evidence.ticket_id} />
          {heatmap && (
            <HeatmapCorrelation
              buildingId={evidence.building_id}
              units={heatmap.units}
              floorCount={heatmap.floor_count}
              unitsPerFloor={heatmap.units_per_floor}
              highlightUnitId={evidence.unit_id}
              onUnitSwitch={(newTicketId) => navigate(`/ticket/${newTicketId}`)}
            />
          )}
        </div>

        {/* Right column */}
        <div className="space-y-6">
          <EvidenceReadyMeter readiness={evidence.evidence_readiness} />
          <ActionSidebar
            ticketId={evidence.ticket_id}
            status={evidence.status}
            vendor={evidence.vendor}
            category={evidence.category}
            evidenceReadiness={evidence.evidence_readiness}
          />
        </div>
      </div>
    </div>
  );
}
