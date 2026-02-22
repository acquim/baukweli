import { useState } from 'react';
import { CheckCircle, XCircle, Bell } from 'lucide-react';
import type { EvidenceReadiness } from '@/types/api';
import { QuickTaskModal } from '@/components/QuickTaskModal';
import type { TicketContext } from '@/components/QuickTaskModal';

interface EvidenceReadyMeterProps {
  readiness: EvidenceReadiness;
  buildingId?: string;
  buildingAddress?: string;
  ticketContext?: TicketContext;
  readOnly?: boolean;
}

const SCROLL_TARGETS: Record<string, string> = {
  'Inspection': '#evidence-vault',
  'Moisture Reading': '#sensor-logs',
  'Photos': '#photo-carousel',
  'Tenant Statement': '#tenant-statements',
};

function EvidenceBadge({ met, label }: { met: boolean; label: string }) {
  const scrollTarget = SCROLL_TARGETS[label] ?? null;

  const handleClick = () => {
    if (!scrollTarget) return;
    const el = document.querySelector(scrollTarget);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  };

  return (
    <div
      className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-all"
      role={scrollTarget ? 'button' : undefined}
      tabIndex={scrollTarget ? 0 : undefined}
      onClick={scrollTarget ? handleClick : undefined}
      onKeyDown={scrollTarget ? (e) => { if (e.key === 'Enter') handleClick(); } : undefined}
      title={met ? 'Click to view evidence' : scrollTarget ? 'Click to view section' : undefined}
      style={{
        backgroundColor: met ? 'rgba(0, 200, 83, 0.1)' : 'rgba(255, 59, 48, 0.1)',
        color: met ? 'var(--success)' : 'var(--danger)',
        cursor: scrollTarget ? 'pointer' : 'default',
      }}
    >
      {met ? <CheckCircle size={16} /> : <XCircle size={16} />}
      <span className="flex-1">{label}</span>
      {scrollTarget && (
        <span className="text-xs opacity-60">{met ? 'View' : 'Go to'}</span>
      )}
    </div>
  );
}

const LEVEL_LABELS: Record<string, string> = {
  green: 'Defense Ready',
  yellow: 'Partial Evidence',
  red: 'Insufficient',
};

export function EvidenceReadyMeter({ readiness, buildingId, buildingAddress, ticketContext, readOnly }: EvidenceReadyMeterProps) {
  const [showTaskModal, setShowTaskModal] = useState(false);
  const { completion_pct, level } = readiness;
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (completion_pct / 100) * circumference;
  const color =
    level === 'green' ? 'var(--success)' : level === 'yellow' ? 'var(--warning)' : 'var(--danger)';

  const missingItems: string[] = [];
  if (!readiness.has_inspection) missingItems.push('inspection');
  if (!readiness.has_moisture_reading) missingItems.push('moisture reading');
  if (!readiness.has_photos) missingItems.push('photos');
  if (!readiness.has_tenant_statement) missingItems.push('tenant statement');

  return (
    <div
      className="rounded-xl border p-5 space-y-4"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.4s ease-out both',
      }}
    >
      <h3 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
        Evidence Readiness
      </h3>

      <div className="flex flex-col items-center gap-2">
        <svg width="140" height="140" viewBox="0 0 120 120">
          <circle cx="60" cy="60" r={radius} fill="none" stroke="var(--border)" strokeWidth="8" />
          <circle
            cx="60" cy="60" r={radius} fill="none" stroke={color} strokeWidth="8"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            transform="rotate(-90 60 60)"
            style={{ transition: 'stroke-dashoffset 0.8s ease' }}
          />
          <text x="60" y="56" textAnchor="middle" style={{ fill: color, fontSize: 22, fontWeight: 700 }}>
            {Math.round(completion_pct)}%
          </text>
          <text x="60" y="74" textAnchor="middle" style={{ fill: 'var(--text-muted)', fontSize: 10 }}>
            evidence
          </text>
        </svg>
        <span className="text-sm font-semibold" style={{ color }}>
          {LEVEL_LABELS[level] ?? level}
        </span>
      </div>

      <div className="space-y-2">
        <EvidenceBadge met={readiness.has_inspection} label="Inspection" />
        <EvidenceBadge met={readiness.has_moisture_reading} label="Moisture Reading" />
        <EvidenceBadge met={readiness.has_photos} label="Photos" />
        <EvidenceBadge met={readiness.has_tenant_statement} label="Tenant Statement" />
      </div>

      {level !== 'green' && buildingId && buildingAddress && !readOnly && (
        <>
          <button
            onClick={() => setShowTaskModal(true)}
            className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-lg text-sm font-medium cursor-pointer transition-colors"
            style={{
              backgroundColor: 'rgba(255,171,0,0.15)',
              color: 'var(--warning)',
              border: 'none',
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.backgroundColor = 'rgba(255,171,0,0.25)';
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.backgroundColor = 'rgba(255,171,0,0.15)';
            }}
          >
            <Bell size={14} />
            Send Reminder — Missing {missingItems.join(', ')}
          </button>

          {showTaskModal && (
            <QuickTaskModal
              buildingId={buildingId}
              buildingAddress={buildingAddress}
              alertType="no_inspection"
              alertMessage={`Evidence gaps: missing ${missingItems.join(', ')}`}
              ticketContext={ticketContext}
              onClose={() => setShowTaskModal(false)}
              onSent={() => setShowTaskModal(false)}
            />
          )}
        </>
      )}
    </div>
  );
}
