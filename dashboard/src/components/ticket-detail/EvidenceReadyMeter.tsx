import { CheckCircle, XCircle } from 'lucide-react';
import type { EvidenceReadiness } from '@/types/api';

interface EvidenceReadyMeterProps {
  readiness: EvidenceReadiness;
}

function EvidenceBadge({ met, label }: { met: boolean; label: string }) {
  return (
    <div
      className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm"
      style={{
        backgroundColor: met ? 'rgba(52, 211, 153, 0.1)' : 'rgba(248, 113, 113, 0.1)',
        color: met ? 'var(--success)' : 'var(--danger)',
      }}
    >
      {met ? <CheckCircle size={16} /> : <XCircle size={16} />}
      <span>{label}</span>
    </div>
  );
}

const LEVEL_LABELS: Record<string, string> = {
  green: 'Defense Ready',
  yellow: 'Partial Evidence',
  red: 'Insufficient',
};

export function EvidenceReadyMeter({ readiness }: EvidenceReadyMeterProps) {
  const { completion_pct, level } = readiness;
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (completion_pct / 100) * circumference;
  const color =
    level === 'green' ? 'var(--success)' : level === 'yellow' ? 'var(--warning)' : 'var(--danger)';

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
    </div>
  );
}
