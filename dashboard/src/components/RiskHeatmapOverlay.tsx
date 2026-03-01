import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Building2, AlertTriangle, Ghost, Link as LinkIcon } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { formatCategory } from '@/lib/utils';
import type { RiskHeatmapResponse, RiserSummary, RiskHeatmapUnit, BuildingListItem } from '@/types/api';
import { ErrorFallback } from '@/components/ErrorFallback';

const RISK_COLORS: Record<string, string> = {
  none: 'var(--border)',
  low: '#00C853',
  medium: '#FFAB00',
  high: '#FF3B30',
};

const CATEGORY_BADGE_COLORS: Record<string, string> = {
  LEGAL_MOLD: '#FF3B30',
  SAFETY_FIRE: '#FF6B35',
  MEP_ELECTRIC: '#FFAB00',
  MEP_PLUMBING: '#00F2FF',
  MEP_HEATING: '#FFD600',
  MEP_ELEVATOR: '#8FA3B8',
  STRUCTURAL_ROOF: '#5A7A94',
  STRUCTURAL_FACADE: '#00BFA5',
};

// Causal pairs for drawing flow lines
const CAUSAL_PAIRS: [string, string][] = [
  ['MEP_PLUMBING', 'LEGAL_MOLD'],
  ['STRUCTURAL_ROOF', 'LEGAL_MOLD'],
  ['STRUCTURAL_FACADE', 'LEGAL_MOLD'],
  ['MEP_ELECTRIC', 'SAFETY_FIRE'],
];

interface HeatmapCellProps {
  unit: RiskHeatmapUnit;
  cellSize: number;
  categoryFilter: Set<string>;
  onClick: () => void;
}

function HeatmapCell({ unit, cellSize, categoryFilter, onClick }: HeatmapCellProps) {
  const filteredCategories = categoryFilter.size > 0
    ? unit.categories.filter((c) => categoryFilter.has(c))
    : unit.categories;

  const riskColor = filteredCategories.length === 0 ? RISK_COLORS.none : RISK_COLORS[unit.risk_level];
  const hasMulti = filteredCategories.length > 1;

  return (
    <g onClick={onClick} style={{ cursor: 'pointer' }}>
      <rect
        x={0} y={0}
        width={cellSize} height={cellSize}
        rx={4}
        fill={riskColor}
        fillOpacity={unit.open_ticket_count > 0 ? 0.25 : 0.08}
        stroke={riskColor}
        strokeWidth={unit.open_ticket_count > 0 ? 1.5 : 0.5}
      />
      {/* Multi-category indicator: split color */}
      {hasMulti && (
        <line
          x1={cellSize / 2} y1={2}
          x2={cellSize / 2} y2={cellSize - 2}
          stroke={riskColor}
          strokeWidth={1}
          strokeDasharray="2,2"
          opacity={0.5}
        />
      )}
      {/* Ghost pulse */}
      {unit.has_ghost && (
        <circle
          cx={cellSize - 6} cy={6} r={3}
          fill="#FFAB00"
          opacity={0.8}
        >
          <animate attributeName="opacity" values="0.4;1;0.4" dur="2s" repeatCount="indefinite" />
        </circle>
      )}
      {/* Ticket count */}
      <text
        x={cellSize / 2} y={cellSize / 2 + 1}
        textAnchor="middle" dominantBaseline="middle"
        fill={unit.open_ticket_count > 0 ? riskColor : 'var(--text-muted)'}
        fontSize={10} fontWeight={600}
      >
        {unit.open_ticket_count > 0 ? unit.open_ticket_count : ''}
      </text>
      {/* Unit label */}
      <text
        x={cellSize / 2} y={cellSize - 4}
        textAnchor="middle"
        fill="var(--text-muted)" fontSize={7}
      >
        {unit.unit_id}
      </text>
    </g>
  );
}

interface Props {
  buildings: BuildingListItem[];
}

export function RiskHeatmapOverlay({ buildings }: Props) {
  const { scopeOrgId } = usePlatform();
  const [selectedBuildingId, setSelectedBuildingId] = useState<string>(buildings[0]?.id || '');
  const [categoryFilter, setCategoryFilter] = useState<Set<string>>(new Set());
  const [hoveredUnit, setHoveredUnit] = useState<RiskHeatmapUnit | null>(null);

  // Sync selected building when buildings load for the first time
  useEffect(() => {
    if (!selectedBuildingId && buildings.length > 0) {
      setSelectedBuildingId(buildings[0].id);
    }
  }, [buildings, selectedBuildingId]);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['risk-heatmap', selectedBuildingId, scopeOrgId],
    queryFn: () => api.getRiskHeatmap(selectedBuildingId, scopeOrgId),
    enabled: !!selectedBuildingId,
  });

  const allCategories = data
    ? [...new Set(data.units.flatMap((u) => u.categories))].sort()
    : [];

  function toggleCategory(cat: string) {
    setCategoryFilter((prev) => {
      const next = new Set(prev);
      if (next.has(cat)) next.delete(cat);
      else next.add(cat);
      return next;
    });
  }

  const cellSize = 56;
  const gap = 4;

  if (!selectedBuildingId) {
    return (
      <div className="text-center py-12" style={{ color: 'var(--text-muted)' }}>
        {buildings.length === 0 ? 'Loading buildings...' : 'No buildings available'}
      </div>
    );
  }

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      {/* Building Selector */}
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2">
          <Building2 size={16} style={{ color: 'var(--text-secondary)' }} />
          <select
            value={selectedBuildingId}
            onChange={(e) => setSelectedBuildingId(e.target.value)}
            className="rounded-lg px-3 py-2 text-sm"
            style={{
              backgroundColor: 'var(--bg-card)',
              border: '1px solid var(--border)',
              color: 'var(--text-primary)',
            }}
          >
            {buildings.map((b) => (
              <option key={b.id} value={b.id}>{b.address}</option>
            ))}
          </select>
        </div>

        {/* Category Toggles */}
        <div className="flex flex-wrap gap-1.5">
          {allCategories.map((cat) => {
            const active = categoryFilter.size === 0 || categoryFilter.has(cat);
            const color = CATEGORY_BADGE_COLORS[cat] || 'var(--text-muted)';
            return (
              <button
                key={cat}
                onClick={() => toggleCategory(cat)}
                className="px-2 py-1 rounded text-xs font-medium transition-opacity"
                style={{
                  backgroundColor: `${color}20`,
                  color,
                  opacity: active ? 1 : 0.3,
                  cursor: 'pointer',
                  border: 'none',
                }}
              >
                {formatCategory(cat)}
              </button>
            );
          })}
        </div>
      </div>

      {isLoading && (
        <div className="py-12 text-center" style={{ color: 'var(--text-muted)' }}>Loading heatmap...</div>
      )}
      {isError && <ErrorFallback message="Could not load heatmap data." onRetry={() => refetch()} />}

      {data && (
        <div className="flex gap-8 flex-wrap">
          {/* SVG Heatmap Grid */}
          <div className="overflow-x-auto">
            {/* Riser labels at top */}
            <div className="flex gap-1 mb-2 ml-8">
              {data.risers.map((r) => (
                <RiserBadge key={r.riser_id} riser={r} width={cellSize} />
              ))}
            </div>

            <svg
              width={data.units_per_floor * (cellSize + gap) + 40}
              height={data.floor_count * (cellSize + gap) + 20}
            >
              {/* Floor labels */}
              {Array.from({ length: data.floor_count }, (_, fi) => {
                const floor = data.floor_count - fi;
                const y = fi * (cellSize + gap);
                return (
                  <text
                    key={`fl-${floor}`}
                    x={16} y={y + cellSize / 2 + 1}
                    textAnchor="middle" dominantBaseline="middle"
                    fill="var(--text-muted)" fontSize={10}
                  >
                    F{floor}
                  </text>
                );
              })}

              {/* Unit cells */}
              {data.units
                .filter((u) => u.unit_id !== 'BLDG')
                .map((unit) => {
                  const col = unit.position - 1;
                  const row = data.floor_count - unit.floor;
                  const x = 32 + col * (cellSize + gap);
                  const y = row * (cellSize + gap);

                  return (
                    <g
                      key={unit.unit_id}
                      transform={`translate(${x}, ${y})`}
                      onMouseEnter={() => setHoveredUnit(unit)}
                      onMouseLeave={() => setHoveredUnit(null)}
                    >
                      <HeatmapCell
                        unit={unit}
                        cellSize={cellSize}
                        categoryFilter={categoryFilter}
                        onClick={() => {}}
                      />
                    </g>
                  );
                })}
            </svg>
          </div>

          {/* Tooltip / Detail Panel */}
          <div className="min-w-[240px] space-y-4">
            {hoveredUnit ? (
              <div
                className="rounded-xl p-4 space-y-3"
                style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
              >
                <div className="font-medium" style={{ color: 'var(--text-primary)' }}>
                  Unit {hoveredUnit.unit_id}
                </div>
                <div className="text-xs space-y-1" style={{ color: 'var(--text-secondary)' }}>
                  <div>Tickets: {hoveredUnit.ticket_count} ({hoveredUnit.open_ticket_count} open)</div>
                  <div>Risk: <span style={{ color: RISK_COLORS[hoveredUnit.risk_level] }}>{hoveredUnit.risk_level}</span></div>
                  <div>Stack Score: {hoveredUnit.liability_stack_score}</div>
                  {hoveredUnit.has_ghost && (
                    <div className="flex items-center gap-1" style={{ color: 'var(--warning)' }}>
                      <Ghost size={12} /> Ghost detected
                    </div>
                  )}
                </div>
                <div className="space-y-1">
                  {hoveredUnit.category_breakdown.map((cb) => (
                    <div key={cb.category} className="flex items-center justify-between text-xs">
                      <span style={{ color: CATEGORY_BADGE_COLORS[cb.category] || 'var(--text-secondary)' }}>
                        {formatCategory(cb.category)}
                      </span>
                      <span style={{ color: 'var(--text-muted)' }}>
                        {cb.ticket_count} / {Math.round(cb.evidence_pct)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div
                className="rounded-xl p-4 text-center text-sm"
                style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-muted)' }}
              >
                Hover over a unit cell to see details
              </div>
            )}

            {/* Riser Summary List */}
            <div className="space-y-2">
              <h3 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Riser Analysis</h3>
              {data.risers.map((r) => (
                <div
                  key={r.riser_id}
                  className="rounded-lg p-3 text-xs space-y-1"
                  style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium" style={{ color: 'var(--text-primary)' }}>Riser {r.riser_id}</span>
                    {r.has_causal_chain && (
                      <span className="flex items-center gap-1 text-xs" style={{ color: '#FF6B35' }}>
                        <LinkIcon size={10} /> Causal
                      </span>
                    )}
                  </div>
                  <div style={{ color: 'var(--text-muted)' }}>
                    {r.total_open_tickets} open / Ghost {r.ghost_rate}%
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {r.categories.map((c) => (
                      <span
                        key={c}
                        className="px-1.5 py-0.5 rounded text-[10px]"
                        style={{ backgroundColor: `${CATEGORY_BADGE_COLORS[c] || '#888'}20`, color: CATEGORY_BADGE_COLORS[c] || '#888' }}
                      >
                        {formatCategory(c)}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function RiserBadge({ riser, width }: { riser: RiserSummary; width: number }) {
  const dangerLevel = riser.has_causal_chain ? '#FF6B35'
    : riser.ghost_rate > 30 ? '#FFAB00'
    : 'var(--text-muted)';

  return (
    <div
      className="text-center text-xs font-medium rounded px-1 py-0.5"
      style={{ width, color: dangerLevel }}
      title={`Riser ${riser.riser_id}: ${riser.total_open_tickets} open, ${riser.ghost_rate}% ghost`}
    >
      {riser.riser_id}
      {riser.has_causal_chain && <AlertTriangle size={8} className="inline ml-0.5" />}
    </div>
  );
}
