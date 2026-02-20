import { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle, XCircle, AlertTriangle, ArrowUpDown } from 'lucide-react';
import type { LiabilityCase } from '@/types/api';

interface LiabilityShieldProps {
  cases: LiabilityCase[];
  avgCompletion: number;
}

function EvidenceBadge({ met, label }: { met: boolean; label: string }) {
  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium transition-colors"
      style={{
        backgroundColor: met ? 'rgba(0, 200, 83, 0.15)' : 'rgba(255, 59, 48, 0.15)',
        color: met ? 'var(--success)' : 'var(--danger)',
      }}
      title={met ? `${label}: Present` : `${label}: Missing`}
    >
      {met ? <CheckCircle size={12} /> : <XCircle size={12} />}
      {label}
    </span>
  );
}

function CompletionRing({ pct }: { pct: number }) {
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (pct / 100) * circumference;
  const color = pct >= 80 ? 'var(--success)' : pct >= 40 ? 'var(--warning)' : 'var(--danger)';

  return (
    <div
      className="flex flex-col items-center gap-2"
      style={{ animation: 'scaleIn 0.5s ease-out both' }}
    >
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
          {Math.round(pct)}%
        </text>
        <text x="60" y="74" textAnchor="middle" style={{ fill: 'var(--text-muted)', fontSize: 10 }}>
          avg evidence
        </text>
      </svg>
    </div>
  );
}

type LiabilitySortKey = 'building_address' | 'status' | 'evidence_completion_pct';

export function LiabilityShieldView({ cases, avgCompletion }: LiabilityShieldProps) {
  const [sortKey, setSortKey] = useState<LiabilitySortKey>('evidence_completion_pct');
  const [sortDesc, setSortDesc] = useState(false);

  const sorted = [...cases].sort((a, b) => {
    const av = a[sortKey];
    const bv = b[sortKey];
    if (typeof av === 'string' && typeof bv === 'string') {
      return sortDesc ? bv.localeCompare(av) : av.localeCompare(bv);
    }
    return sortDesc ? (bv as number) - (av as number) : (av as number) - (bv as number);
  });

  function toggleSort(key: LiabilitySortKey) {
    if (sortKey === key) {
      setSortDesc(!sortDesc);
    } else {
      setSortKey(key);
      setSortDesc(key === 'evidence_completion_pct' ? false : true);
    }
  }

  function SortHeader({ label, col, align = 'left' }: { label: string; col: LiabilitySortKey; align?: string }) {
    return (
      <th
        className={`text-${align} px-4 py-3 font-medium cursor-pointer select-none`}
        style={{ color: 'var(--text-secondary)' }}
        onClick={() => toggleSort(col)}
      >
        <span className="inline-flex items-center gap-1">
          {label}
          <ArrowUpDown size={12} style={{ opacity: sortKey === col ? 1 : 0.3 }} />
        </span>
      </th>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header with ring */}
      <div className="flex items-center gap-8 flex-wrap">
        <CompletionRing pct={avgCompletion} />
        <div>
          <h2 className="text-xl font-bold" style={{ color: 'var(--text-primary)' }}>
            LEGAL_MOLD Evidence Tracker
          </h2>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {cases.length} cases &middot; {cases.filter(c => c.evidence_completion_pct === 100).length} fully documented
          </p>
          {avgCompletion < 80 && (
            <div className="flex items-center gap-2 mt-2 text-sm" style={{ color: 'var(--warning)' }}>
              <AlertTriangle size={14} />
              <span>Evidence gaps expose liability risk</span>
            </div>
          )}
        </div>
      </div>

      {/* Cases table */}
      <div className="rounded-xl border overflow-x-auto" style={{ borderColor: 'var(--border)' }}>
        <table className="w-full text-sm min-w-[700px]">
          <thead>
            <tr style={{ backgroundColor: 'var(--bg-card)' }}>
              <SortHeader label="Building / Unit" col="building_address" />
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Description</th>
              <SortHeader label="Status" col="status" />
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Evidence</th>
              <SortHeader label="Completion" col="evidence_completion_pct" align="right" />
            </tr>
          </thead>
          <tbody>
            {sorted.map((c) => (
              <tr
                key={c.ticket_id}
                className="border-t"
                style={{ borderColor: 'var(--border)' }}
              >
                <td className="px-4 py-3">
                  <div className="font-medium" style={{ color: 'var(--text-primary)' }}>
                    {c.building_address.split(',')[0]}
                  </div>
                  <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    {c.unit_id ? `Unit ${c.unit_id}` : 'Building-wide'}
                    {c.is_ghost && <span style={{ color: 'var(--warning)' }}> &middot; Ghost</span>}
                  </div>
                </td>
                <td className="px-4 py-3 max-w-xs truncate">
                  <Link
                    to={`/ticket/${c.ticket_id}`}
                    state={{ fromLabel: 'Liability Shield' }}
                    className="hover:underline"
                    style={{ color: 'var(--accent)' }}
                  >
                    {c.description}
                  </Link>
                </td>
                <td className="px-4 py-3">
                  <span
                    className="px-2 py-0.5 rounded text-xs font-medium capitalize"
                    style={{
                      backgroundColor: c.status === 'resolved' ? 'rgba(52,211,153,0.15)' : 'rgba(79,140,255,0.15)',
                      color: c.status === 'resolved' ? 'var(--success)' : 'var(--accent)',
                    }}
                  >
                    {c.status}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1.5">
                    <EvidenceBadge met={c.has_inspection} label="Inspection" />
                    <EvidenceBadge met={c.has_moisture_reading} label="Moisture" />
                    <EvidenceBadge met={c.has_photos} label="Photos" />
                  </div>
                </td>
                <td className="px-4 py-3 text-right">
                  <span
                    className="text-sm font-semibold"
                    style={{
                      color: c.evidence_completion_pct >= 80 ? 'var(--success)'
                        : c.evidence_completion_pct >= 40 ? 'var(--warning)'
                        : 'var(--danger)',
                    }}
                  >
                    {Math.round(c.evidence_completion_pct)}%
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
