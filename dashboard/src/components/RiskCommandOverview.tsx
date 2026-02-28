import { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Shield, AlertTriangle, CheckCircle, XCircle, ChevronLeft, ChevronRight,
  ArrowUpDown, Ghost, Scale, Flame, Zap, Droplets,
} from 'lucide-react';
import type { RiskCommandResponse, RiskCommandCase, VectorSummary } from '@/types/api';
import { formatCategory } from '@/lib/utils';

interface Props {
  data: RiskCommandResponse;
  vectorFilter: string | null;
  setVectorFilter: (v: string | null) => void;
  strategicFilter: string | null;
  setStrategicFilter: (v: string | null) => void;
  page: number;
  setPage: (p: number) => void;
  sortBy: string;
  setSortBy: (s: string) => void;
  sortDesc: boolean;
  setSortDesc: (d: boolean) => void;
}

const VECTOR_ICONS: Record<string, typeof Shield> = {
  legal_health: Scale,
  structural: Shield,
  life_safety: Flame,
  habitability: Droplets,
};

const VECTOR_COLORS: Record<string, string> = {
  legal_health: '#FF3B30',
  structural: '#FFAB00',
  life_safety: '#FF6B35',
  habitability: '#00F2FF',
};

const CRITICALITY_STYLES: Record<string, { color: string; bg: string }> = {
  critical: { color: '#FF3B30', bg: 'rgba(255,59,48,0.15)' },
  high: { color: '#FF6B35', bg: 'rgba(255,107,53,0.15)' },
  medium: { color: '#FFAB00', bg: 'rgba(255,171,0,0.15)' },
  low: { color: '#00C853', bg: 'rgba(0,200,83,0.15)' },
};

function CompletionRing({ pct, size = 140 }: { pct: number; size?: number }) {
  const viewBox = 120;
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (pct / 100) * circumference;
  const color = pct >= 80 ? 'var(--success)' : pct >= 40 ? 'var(--warning)' : 'var(--danger)';

  return (
    <svg width={size} height={size} viewBox={`0 0 ${viewBox} ${viewBox}`}>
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
        global shield
      </text>
    </svg>
  );
}

function VectorProgressBar({ label, pct, color }: { label: string; pct: number; color: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs w-28 truncate" style={{ color: 'var(--text-secondary)' }}>{label}</span>
      <div className="flex-1 h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--border)' }}>
        <div
          className="h-full rounded-full"
          style={{ width: `${Math.min(pct, 100)}%`, backgroundColor: color, transition: 'width 0.6s ease' }}
        />
      </div>
      <span className="text-xs font-medium w-10 text-right" style={{ color }}>{Math.round(pct)}%</span>
    </div>
  );
}

function VectorCard({ summary, active, onClick }: { summary: VectorSummary; active: boolean; onClick: () => void }) {
  const Icon = VECTOR_ICONS[summary.vector] || Shield;
  const color = VECTOR_COLORS[summary.vector] || 'var(--accent)';

  return (
    <button
      onClick={onClick}
      className="rounded-xl p-4 text-left transition-all"
      style={{
        backgroundColor: active ? `${color}15` : 'var(--bg-card)',
        border: `1px solid ${active ? color : 'var(--border)'}`,
        cursor: 'pointer',
        minWidth: 140,
      }}
    >
      <div className="flex items-center gap-2 mb-2">
        <Icon size={16} style={{ color }} />
        <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>{summary.label}</span>
      </div>
      <div className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
        {summary.total_cases}
      </div>
      <div className="flex items-center gap-1 mt-1">
        {summary.critical_count > 0 && (
          <span className="text-xs px-1.5 py-0.5 rounded" style={{ color: '#FF3B30', backgroundColor: 'rgba(255,59,48,0.15)' }}>
            {summary.critical_count} critical
          </span>
        )}
      </div>
      <div className="mt-2 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--border)' }}>
        <div
          className="h-full rounded-full"
          style={{ width: `${Math.min(summary.avg_completion, 100)}%`, backgroundColor: color }}
        />
      </div>
    </button>
  );
}

function EvidenceMatrix({ evidenceStatus }: { evidenceStatus: Record<string, boolean> }) {
  const labels: Record<string, string> = {
    inspection: 'Insp',
    moisture_reading: 'Moist',
    photos: 'Photo',
    gps_geotag: 'GPS',
    tenant_statement: 'Stmt',
    post_fix_verification: 'Verify',
  };

  return (
    <div className="flex flex-wrap gap-1">
      {Object.entries(evidenceStatus).map(([key, met]) => (
        <span
          key={key}
          className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded text-xs"
          style={{
            backgroundColor: met ? 'rgba(0,200,83,0.12)' : 'rgba(255,59,48,0.12)',
            color: met ? 'var(--success)' : 'var(--danger)',
          }}
          title={`${labels[key] || key}: ${met ? 'Present' : 'Missing'}`}
        >
          {met ? <CheckCircle size={10} /> : <XCircle size={10} />}
          {labels[key] || key}
        </span>
      ))}
    </div>
  );
}

export function RiskCommandOverview({
  data, vectorFilter, setVectorFilter, strategicFilter, setStrategicFilter,
  page, setPage, sortBy, setSortBy, sortDesc, setSortDesc,
}: Props) {
  function toggleSort(col: string) {
    if (sortBy === col) {
      setSortDesc(!sortDesc);
    } else {
      setSortBy(col);
      setSortDesc(col === 'evidence_completion_pct' ? false : true);
    }
  }

  function SortHeader({ label, col, align = 'left' }: { label: string; col: string; align?: string }) {
    return (
      <th
        className={`text-${align} px-4 py-3 font-medium cursor-pointer select-none`}
        style={{ color: 'var(--text-secondary)' }}
        onClick={() => toggleSort(col)}
      >
        <span className="inline-flex items-center gap-1">
          {label}
          <ArrowUpDown size={12} style={{ opacity: sortBy === col ? 1 : 0.3 }} />
        </span>
      </th>
    );
  }

  const strategicChips = [
    { key: 'unshielded', label: 'Unshielded Hazards', color: '#FF3B30', bg: 'rgba(255,59,48,0.15)' },
    { key: 'ghost_alert', label: 'Ghost Alert', color: '#FFAB00', bg: 'rgba(255,171,0,0.15)' },
    { key: 'verified', label: 'Verified', color: '#00C853', bg: 'rgba(0,200,83,0.15)' },
  ];

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      {/* Shield Meter + Vector Progress Bars */}
      <div className="flex items-start gap-8 flex-wrap">
        <div className="flex flex-col items-center" style={{ animation: 'scaleIn 0.5s ease-out both' }}>
          <CompletionRing pct={data.global_shield_score} />
        </div>
        <div className="flex-1 min-w-[240px] space-y-2 pt-2">
          <h2 className="text-sm font-medium mb-3" style={{ color: 'var(--text-secondary)' }}>
            Vector Coverage
          </h2>
          {data.vectors.map((v) => (
            <VectorProgressBar
              key={v.vector}
              label={v.label}
              pct={v.avg_completion}
              color={VECTOR_COLORS[v.vector] || 'var(--accent)'}
            />
          ))}
        </div>
        <div className="text-right space-y-1 pt-2">
          <div className="text-3xl font-bold" style={{ color: 'var(--text-primary)' }}>{data.total_cases}</div>
          <div className="text-xs" style={{ color: 'var(--text-secondary)' }}>open cases</div>
          {data.critical_gap_count > 0 && (
            <div className="flex items-center justify-end gap-1 text-xs" style={{ color: '#FF3B30' }}>
              <AlertTriangle size={12} />
              {data.critical_gap_count} critical
            </div>
          )}
        </div>
      </div>

      {/* Vector Cards */}
      <div className="flex gap-3 overflow-x-auto pb-1">
        {data.vectors.map((v) => (
          <VectorCard
            key={v.vector}
            summary={v}
            active={vectorFilter === v.vector}
            onClick={() => setVectorFilter(vectorFilter === v.vector ? null : v.vector)}
          />
        ))}
      </div>

      {/* Strategic Filter Chips */}
      <div className="flex flex-wrap gap-2">
        {strategicChips.map((chip) => (
          <button
            key={chip.key}
            onClick={() => setStrategicFilter(strategicFilter === chip.key ? null : chip.key)}
            className="px-3 py-1.5 rounded-lg text-xs font-medium transition-all"
            style={{
              backgroundColor: strategicFilter === chip.key ? chip.bg : 'var(--bg-card)',
              color: strategicFilter === chip.key ? chip.color : 'var(--text-secondary)',
              border: `1px solid ${strategicFilter === chip.key ? chip.color : 'var(--border)'}`,
              cursor: 'pointer',
            }}
          >
            {chip.label}
          </button>
        ))}
      </div>

      {/* Master Liability Table */}
      <div className="rounded-xl border overflow-x-auto" style={{ borderColor: 'var(--border)' }}>
        <table className="w-full text-sm min-w-[900px]">
          <thead>
            <tr style={{ backgroundColor: 'var(--bg-card)' }}>
              <SortHeader label="Building / Unit / Riser" col="building_address" />
              <SortHeader label="Category" col="category" />
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Liability Threat</th>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Evidence Matrix</th>
              <SortHeader label="Comp%" col="evidence_completion_pct" align="right" />
              <SortHeader label="Criticality" col="criticality" />
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Ghost / Vendor</th>
            </tr>
          </thead>
          <tbody>
            {data.cases.map((c) => {
              const critStyle = CRITICALITY_STYLES[c.criticality] || CRITICALITY_STYLES.low;
              const vecColor = VECTOR_COLORS[c.liability_vector] || 'var(--accent)';

              return (
                <tr key={c.ticket_id} className="border-t" style={{ borderColor: 'var(--border)' }}>
                  {/* Building / Unit / Riser */}
                  <td className="px-4 py-3">
                    <Link
                      to={`/ticket/${c.ticket_id}`}
                      state={{ fromLabel: 'Risk Command' }}
                      className="hover:underline"
                      style={{ color: 'var(--text-primary)' }}
                    >
                      <div className="font-medium text-sm">{c.building_address.split(',')[0]}</div>
                    </Link>
                    <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
                      {c.unit_id ? `Unit ${c.unit_id}` : 'Building-wide'}
                      {c.riser_id && <span> / Riser {c.riser_id}</span>}
                    </div>
                  </td>
                  {/* Category */}
                  <td className="px-4 py-3">
                    <span
                      className="px-2 py-0.5 rounded text-xs font-medium"
                      style={{ backgroundColor: `${vecColor}15`, color: vecColor }}
                    >
                      {formatCategory(c.category)}
                    </span>
                  </td>
                  {/* Liability Threat */}
                  <td className="px-4 py-3 max-w-[200px]">
                    <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                      {c.liability_threat}
                    </span>
                  </td>
                  {/* Evidence Matrix */}
                  <td className="px-4 py-3">
                    <EvidenceMatrix evidenceStatus={c.evidence_status} />
                  </td>
                  {/* Completion % */}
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
                  {/* Criticality */}
                  <td className="px-4 py-3">
                    <span
                      className="px-2 py-0.5 rounded text-xs font-medium capitalize"
                      style={{ backgroundColor: critStyle.bg, color: critStyle.color }}
                    >
                      {c.criticality}
                    </span>
                  </td>
                  {/* Ghost / Vendor */}
                  <td className="px-4 py-3">
                    <div className="space-y-0.5">
                      {c.is_ghost && (
                        <div className="flex items-center gap-1 text-xs" style={{ color: 'var(--warning)' }}>
                          <Ghost size={12} />
                          Ghost{c.ghost_chain_length > 1 ? ` x${c.ghost_chain_length}` : ''}
                        </div>
                      )}
                      {c.vendor_name && (
                        <div className="text-xs truncate max-w-[120px]" style={{ color: 'var(--text-muted)' }}>
                          {c.vendor_name}
                        </div>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
            {data.cases.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center" style={{ color: 'var(--text-muted)' }}>
                  No cases match the current filters
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {data.total_pages > 1 && (
        <div className="flex items-center justify-between">
          <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            Page {data.page} of {data.total_pages} ({data.total_cases} cases)
          </span>
          <div className="flex gap-2">
            <button
              onClick={() => setPage(Math.max(1, page - 1))}
              disabled={page <= 1}
              className="p-2 rounded-lg disabled:opacity-30"
              style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', cursor: page <= 1 ? 'default' : 'pointer' }}
            >
              <ChevronLeft size={16} />
            </button>
            <button
              onClick={() => setPage(Math.min(data.total_pages, page + 1))}
              disabled={page >= data.total_pages}
              className="p-2 rounded-lg disabled:opacity-30"
              style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', cursor: page >= data.total_pages ? 'default' : 'pointer' }}
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
