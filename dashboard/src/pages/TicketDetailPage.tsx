import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, AlertTriangle, Clock } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { formatCategory, formatTimeAgo, parseUTC, COMPLIANCE_TAGS, STATUS_COLORS } from '@/lib/utils';
import { EvidenceVault } from '@/components/ticket-detail/EvidenceVault';
import { GhostTimeline } from '@/components/ticket-detail/GhostTimeline';
import { EvidenceReadyMeter } from '@/components/ticket-detail/EvidenceReadyMeter';
import { ActionSidebar } from '@/components/ticket-detail/ActionSidebar';
import { HeatmapCorrelation } from '@/components/ticket-detail/HeatmapCorrelation';
import { RiskScoreMeter } from '@/components/ticket-detail/RiskScoreMeter';
import { DecisionLog } from '@/components/ticket-detail/DecisionLog';
import { ChainOfCustody } from '@/components/ticket-detail/ChainOfCustody';

const STATUS_STEPS = ['detected', 'assigned', 'inspected', 'work_done', 'verified', 'resolved'] as const;

function SlaCountdown({
  slaStatus,
  slaResolutionDeadline,
}: {
  slaStatus: 'on_track' | 'at_risk' | 'breached';
  slaResolutionDeadline: string;
}) {
  const deadline = parseUTC(slaResolutionDeadline);
  const now = new Date();
  const diffMs = deadline.getTime() - now.getTime();

  const SLA_STYLES = {
    on_track: { color: 'var(--accent)', bg: 'rgba(0,242,255,0.1)' },
    at_risk: { color: 'var(--warning)', bg: 'rgba(255,171,0,0.1)' },
    breached: { color: 'var(--danger)', bg: 'rgba(255,59,48,0.1)' },
  };

  const style = SLA_STYLES[slaStatus];

  let text: string;
  if (slaStatus === 'breached') {
    const daysAgo = Math.ceil(Math.abs(diffMs) / (1000 * 60 * 60 * 24));
    text = `SLA breached ${daysAgo} day${daysAgo !== 1 ? 's' : ''} ago`;
  } else {
    const totalHours = Math.max(0, Math.floor(diffMs / (1000 * 60 * 60)));
    const days = Math.floor(totalHours / 24);
    const hours = totalHours % 24;
    text = days > 0
      ? `${days} day${days !== 1 ? 's' : ''}, ${hours}h remaining`
      : `${hours} hour${hours !== 1 ? 's' : ''} remaining`;
  }

  return (
    <div
      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium mt-2"
      style={{
        backgroundColor: style.bg,
        color: style.color,
        animation: slaStatus === 'at_risk' ? 'pulse 2s infinite' : 'none',
      }}
    >
      <Clock size={12} />
      {text}
    </div>
  );
}

function StatusProgression({ currentStatus, createdAt }: { currentStatus: string; createdAt: string }) {
  const currentIdx = STATUS_STEPS.indexOf(currentStatus as typeof STATUS_STEPS[number]);

  return (
    <div className="mt-4">
      <div className="flex items-center gap-1">
        {STATUS_STEPS.map((step, i) => {
          const isCompleted = i <= currentIdx;
          const isCurrent = i === currentIdx;
          const color = isCompleted ? (STATUS_COLORS[step] ?? 'var(--accent)') : 'var(--border)';

          return (
            <div key={step} className="flex items-center gap-1" style={{ flex: i < STATUS_STEPS.length - 1 ? 1 : 'none' }}>
              {/* Dot */}
              <div
                className="flex-shrink-0 w-3 h-3 rounded-full"
                style={{
                  backgroundColor: color,
                  boxShadow: isCurrent ? `0 0 0 3px ${color}33` : 'none',
                  animation: isCurrent ? 'pulse 2s infinite' : 'none',
                }}
              />
              {/* Connector line */}
              {i < STATUS_STEPS.length - 1 && (
                <div
                  className="flex-1 h-0.5 min-w-4"
                  style={{ backgroundColor: i < currentIdx ? (STATUS_COLORS[STATUS_STEPS[i + 1]] ?? 'var(--accent)') : 'var(--border)' }}
                />
              )}
            </div>
          );
        })}
      </div>
      <div className="flex justify-between mt-1.5">
        {STATUS_STEPS.map((step, i) => {
          const isCompleted = i <= currentIdx;
          const label = step === 'work_done' ? 'work done' : step;
          return (
            <span
              key={step}
              className="text-xs capitalize"
              style={{ color: isCompleted ? 'var(--text-secondary)' : 'var(--text-muted)', fontSize: 10 }}
            >
              {label}
            </span>
          );
        })}
      </div>
      <p className="text-xs mt-2" style={{ color: 'var(--text-muted)' }}>
        Created {formatTimeAgo(createdAt)}
      </p>
    </div>
  );
}

export function TicketDetailPage() {
  const { ticketId } = useParams<{ ticketId: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const { scopeOrgId, isPlatformUser } = usePlatform();
  const fromLabel = (location.state as { fromLabel?: string } | null)?.fromLabel ?? 'Overview';

  const goBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate('/');
    }
  };

  const { data: evidence, isLoading, error } = useQuery({
    queryKey: ['ticket-evidence', ticketId, scopeOrgId],
    queryFn: () => api.getTicketEvidence(ticketId!, scopeOrgId),
    enabled: !!ticketId,
  });

  const { data: heatmap } = useQuery({
    queryKey: ['building-heatmap', evidence?.building_id, scopeOrgId],
    queryFn: () => api.getBuildingHeatmap(evidence!.building_id, scopeOrgId),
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
        <button onClick={goBack} className="inline-flex items-center gap-2 text-sm mb-4 cursor-pointer" style={{ color: 'var(--accent)', background: 'none', border: 'none', padding: 0 }}>
          <ArrowLeft size={16} /> Back to {fromLabel}
        </button>
        <div className="flex items-center gap-3 p-4 rounded-xl border" style={{ borderColor: 'var(--danger)', backgroundColor: 'rgba(255,59,48,0.1)', color: 'var(--danger)' }}>
          <AlertTriangle size={20} />
          <span>Ticket not found or failed to load.</span>
        </div>
      </div>
    );
  }

  const complianceTag = COMPLIANCE_TAGS[evidence.category];

  return (
    <div className="p-6 space-y-6 max-w-7xl">
      {/* Breadcrumb */}
      <button onClick={goBack} className="inline-flex items-center gap-2 text-sm cursor-pointer" style={{ color: 'var(--accent)', background: 'none', border: 'none', padding: 0 }}>
        <ArrowLeft size={16} /> Back to {fromLabel}
      </button>

      {/* Ticket Header */}
      <div style={{ animation: 'slideUp 0.2s ease-out both' }}>
        <div className="flex items-center gap-3 flex-wrap mb-2">
          <span
            className="px-3 py-1 rounded-full text-sm font-semibold"
            style={{ backgroundColor: 'rgba(255,171,0,0.15)', color: 'var(--warning)' }}
          >
            {formatCategory(evidence.category)}
          </span>
          <span
            className="px-3 py-1 rounded-full text-sm font-medium capitalize"
            style={{
              backgroundColor:
                evidence.status === 'resolved' ? 'rgba(0,200,83,0.15)' :
                evidence.status === 'work_done' ? 'rgba(255,214,0,0.15)' :
                evidence.status === 'verified' ? 'rgba(0,191,165,0.15)' :
                'rgba(0,242,255,0.15)',
              color:
                evidence.status === 'resolved' ? 'var(--success)' :
                evidence.status === 'work_done' ? '#FFD600' :
                evidence.status === 'verified' ? '#00BFA5' :
                'var(--accent)',
            }}
          >
            {evidence.status === 'work_done' ? 'Work Done' : evidence.status}
          </span>
          {evidence.is_ghost && (
            <span className="px-3 py-1 rounded-full text-sm font-medium" style={{ backgroundColor: 'rgba(255,59,48,0.15)', color: 'var(--danger)' }}>
              Ghost Ticket
            </span>
          )}
          {evidence.human_flagged && (
            <span className="px-3 py-1 rounded-full text-sm font-medium" style={{ backgroundColor: 'rgba(255,171,0,0.15)', color: 'var(--warning)' }}>
              Flagged
            </span>
          )}
          {complianceTag && (
            <span
              className="px-3 py-1 rounded-full text-sm font-medium"
              style={{ backgroundColor: complianceTag.bg, color: complianceTag.color }}
            >
              {complianceTag.label}
            </span>
          )}
        </div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>{evidence.description}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {evidence.building_address} {evidence.unit_id ? `· Unit ${evidence.unit_id}` : ''} · {evidence.building_erp_id}
        </p>

        <StatusProgression currentStatus={evidence.status} createdAt={evidence.ticket_created_at} />
        {evidence.sla_status && evidence.sla_resolution_deadline && (
          <SlaCountdown
            slaStatus={evidence.sla_status}
            slaResolutionDeadline={evidence.sla_resolution_deadline}
          />
        )}
      </div>

      {/* Main grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left column */}
        <div className="lg:col-span-2 space-y-6">
          <EvidenceVault
            inspections={evidence.inspections}
            buildingId={evidence.building_id}
            buildingAddress={evidence.building_address}
            ticketContext={{
              category: evidence.category,
              description: evidence.description,
              unitId: evidence.unit_id,
              isGhost: evidence.is_ghost,
            }}
            buildingLatitude={evidence.building_latitude}
            buildingLongitude={evidence.building_longitude}
            readOnly={isPlatformUser}
          />
          <DecisionLog inspections={evidence.inspections} />
          <GhostTimeline timeline={evidence.ghost_timeline} currentTicketId={evidence.ticket_id} />
          {heatmap && (
            <HeatmapCorrelation
              buildingId={evidence.building_id}
              units={heatmap.units}
              floorCount={heatmap.floor_count}
              unitsPerFloor={heatmap.units_per_floor}
              highlightUnitId={evidence.unit_id}
              onUnitSwitch={(newTicketId) => navigate(`/ticket/${newTicketId}`, { state: { fromLabel: 'Ticket Detail' } })}
              scopeOrgId={scopeOrgId}
            />
          )}
        </div>

        {/* Right column */}
        <div className="space-y-6">
          <RiskScoreMeter riskScore={evidence.risk_score} ghostChainLength={evidence.ghost_chain_length} />
          <EvidenceReadyMeter
            readiness={evidence.evidence_readiness}
            buildingId={evidence.building_id}
            buildingAddress={evidence.building_address}
            ticketContext={{
              category: evidence.category,
              description: evidence.description,
              unitId: evidence.unit_id,
              isGhost: evidence.is_ghost,
            }}
            readOnly={isPlatformUser}
          />
          <ActionSidebar
            ticketId={evidence.ticket_id}
            status={evidence.status}
            vendor={evidence.vendor}
            category={evidence.category}
            evidenceReadiness={evidence.evidence_readiness}
            readOnly={isPlatformUser}
            scopeOrgId={scopeOrgId}
          />
          <ChainOfCustody ticketId={evidence.ticket_id} scopeOrgId={scopeOrgId} />
        </div>
      </div>
    </div>
  );
}
