import { useMemo, useState } from 'react';
import { Triangle, Layers, AlertTriangle as AlertTriangleIcon } from 'lucide-react';
import { api } from '@/lib/api';
import { formatCategory } from '@/lib/utils';
import type { UnitRiskData } from '@/types/api';

interface HeatmapCorrelationProps {
  buildingId: string;
  units: UnitRiskData[];
  floorCount: number;
  unitsPerFloor: number;
  highlightUnitId: string | null;
  onUnitSwitch?: (ticketId: string) => void;
  scopeOrgId?: string | null;
}

const RISK_COLORS: Record<string, string> = {
  critical: '#FF3B30',
  high: '#FFAB00',
  medium: '#FFD600',
  low: '#00C853',
  none: 'var(--border)',
};

const RISK_VALUES: Record<string, number> = {
  critical: 4,
  high: 3,
  medium: 2,
  low: 1,
  none: 0,
};

// Source category → effect category (gravity/water flows downward)
const CAUSAL_PAIRS: [string, string][] = [
  ['STRUCTURAL', 'LEGAL_MOLD'],
  ['STRUCTURAL', 'MEP_PLUMBING'],
  ['MEP_PLUMBING', 'LEGAL_MOLD'],
];

export function HeatmapCorrelation({
  buildingId,
  units,
  floorCount,
  unitsPerFloor,
  highlightUnitId,
  onUnitSwitch,
  scopeOrgId,
}: HeatmapCorrelationProps) {
  const [hoveredUnit, setHoveredUnit] = useState<UnitRiskData | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number } | null>(null);
  const [switching, setSwitching] = useState(false);

  const unitMap = new Map(units.map((u) => [`${u.floor}-${u.position}`, u]));

  // Compute gravity lines: connect causally related units in the same riser
  const gravityLines = useMemo(() => {
    const lines: { pos: number; sourceFloor: number; effectFloor: number; sourceCategory: string; effectCategory: string }[] = [];
    for (let pos = 1; pos <= unitsPerFloor; pos++) {
      const riserUnits = Array.from({ length: floorCount }, (_, i) => {
        const floor = floorCount - i;
        return unitMap.get(`${floor}-${pos}`);
      }).filter((u): u is UnitRiskData => u != null && u.categories.length > 0);

      for (const [source, effect] of CAUSAL_PAIRS) {
        const sourceUnits = riserUnits.filter((u) => u.categories.includes(source));
        const effectUnits = riserUnits.filter((u) => u.categories.includes(effect));
        for (const su of sourceUnits) {
          for (const eu of effectUnits) {
            if (su.floor > eu.floor) {
              lines.push({
                pos,
                sourceFloor: su.floor,
                effectFloor: eu.floor,
                sourceCategory: source,
                effectCategory: effect,
              });
            }
          }
        }
      }
    }
    return lines;
  }, [units, floorCount, unitsPerFloor]);

  // Compute per-riser health scores
  const riserScores = useMemo(() => {
    return Array.from({ length: unitsPerFloor }, (_, i) => {
      const pos = i + 1;
      let total = 0;
      let count = 0;
      for (let floor = 1; floor <= floorCount; floor++) {
        const unit = unitMap.get(`${floor}-${pos}`);
        total += RISK_VALUES[unit?.risk_level ?? 'none'];
        count++;
      }
      const avg = count > 0 ? total / count : 0;
      return { pos, avg: Math.round(avg * 10) / 10 };
    });
  }, [units, floorCount, unitsPerFloor]);

  const cellSize = 48;
  const gap = 4;
  const labelW = 56;
  const riserHeaderH = 48; // expanded for score badge row
  const roofH = 36;
  const basementH = 36;
  const svgW = labelW + unitsPerFloor * (cellSize + gap);
  const gridH = floorCount * (cellSize + gap);
  const svgH = roofH + riserHeaderH + gridH + basementH;

  const gridTopY = roofH + riserHeaderH;

  const handleCellClick = async (unit: UnitRiskData | undefined) => {
    if (!unit || !onUnitSwitch || unit.unit_id === highlightUnitId || unit.open_ticket_count === 0) return;
    setSwitching(true);
    try {
      const resp = await api.getTickets({
        building_id: buildingId,
        unit_id: unit.unit_id,
        page_size: 1,
        scopeOrgId,
      });
      if (resp.items.length > 0) {
        onUnitSwitch(resp.items[0].id);
      }
    } catch (err) {
      console.error('Failed to fetch unit tickets:', err);
    } finally {
      setSwitching(false);
    }
  };

  return (
    <div
      className="rounded-xl border p-5"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.6s ease-out both',
        opacity: switching ? 0.6 : 1,
        transition: 'opacity 0.2s ease',
      }}
    >
      <h3
        className="text-sm font-semibold uppercase tracking-wider mb-4"
        style={{ color: 'var(--text-secondary)' }}
      >
        Structural Risk Analysis
      </h3>

      {/* Legend — above grid */}
      <div className="flex gap-4 mb-4 text-xs items-center flex-wrap" style={{ color: 'var(--text-muted)' }}>
        <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>
          Risk Levels:
        </span>
        {Object.entries(RISK_COLORS)
          .filter(([k]) => k !== 'none')
          .map(([label, color]) => (
            <div key={label} className="flex items-center gap-1.5">
              <span
                className="inline-block w-3.5 h-3.5 rounded"
                style={{ backgroundColor: color, opacity: 0.7 }}
              />
              <span className="capitalize">{label}</span>
            </div>
          ))}
        {gravityLines.length > 0 && (
          <div className="flex items-center gap-1.5 ml-2 pl-2" style={{ borderLeft: '1px solid var(--border)' }}>
            <svg width="16" height="14" viewBox="0 0 16 14">
              <line x1="8" y1="0" x2="8" y2="10" stroke="var(--accent)" strokeWidth="1.5" strokeDasharray="3 2" />
              <path d="M5 7 L8 11 L11 7" fill="none" stroke="var(--accent)" strokeWidth="1.5" />
            </svg>
            <span>Causal flow</span>
          </div>
        )}
      </div>

      <div className="overflow-x-auto">
        <svg
          width={svgW}
          height={svgH}
          viewBox={`0 0 ${svgW} ${svgH}`}
        >
          {/* Roof icon + label */}
          <g transform={`translate(${svgW / 2}, 0)`}>
            <g transform="translate(-9, 2)">
              <Triangle size={18} />
            </g>
            <text
              y={18}
              textAnchor="middle"
              style={{ fill: 'var(--text-muted)', fontSize: 9 }}
            >
              Roof
            </text>
          </g>
          {/* Lucide icons don't render in SVG — use inline path */}
          <path
            d={`M${svgW / 2 - 8} ${roofH - 10} l8 -12 l8 12z`}
            fill="none"
            stroke="var(--text-muted)"
            strokeWidth="1.5"
            opacity={0.6}
          />
          <text
            x={svgW / 2}
            y={roofH - 14}
            textAnchor="middle"
            style={{ fill: 'var(--text-muted)', fontSize: 9 }}
          >
            Roof
          </text>

          {/* Riser/Stack column headers + health scores */}
          {Array.from({ length: unitsPerFloor }, (_, i) => {
            const riserLabel = String.fromCharCode(65 + i);
            const x = labelW + i * (cellSize + gap) + cellSize / 2;
            const score = riserScores[i];
            const scoreColor =
              score.avg >= 3 ? RISK_COLORS.critical :
              score.avg >= 2 ? RISK_COLORS.high :
              score.avg >= 1 ? RISK_COLORS.medium :
              score.avg > 0 ? RISK_COLORS.low : 'var(--text-muted)';
            return (
              <g key={`riser-${i}`}>
                <text
                  x={x}
                  y={roofH + 14}
                  textAnchor="middle"
                  style={{
                    fill: 'var(--text-muted)',
                    fontSize: 10,
                    fontWeight: 600,
                  }}
                >
                  Riser {riserLabel}
                </text>
                {/* Riser health score badge */}
                <rect
                  x={x - 14}
                  y={roofH + 20}
                  width={28}
                  height={18}
                  rx={4}
                  fill={scoreColor}
                  opacity={0.2}
                />
                <text
                  x={x}
                  y={roofH + 33}
                  textAnchor="middle"
                  style={{
                    fill: scoreColor,
                    fontSize: 10,
                    fontWeight: 700,
                  }}
                >
                  {score.avg.toFixed(1)}
                </text>
                {score.avg >= 3 && (
                  <path
                    d={`M${x + 18} ${roofH + 23} l4 7h-8z`}
                    fill="none"
                    stroke={RISK_COLORS.critical}
                    strokeWidth="1.5"
                    opacity={0.8}
                  />
                )}
              </g>
            );
          })}

          {/* Floor rows */}
          {Array.from({ length: floorCount }, (_, fi) => {
            const floor = floorCount - fi;
            const y = gridTopY + fi * (cellSize + gap);

            return (
              <g key={floor}>
                {/* Floor label */}
                <text
                  x={labelW - 8}
                  y={y + cellSize / 2 + 4}
                  textAnchor="end"
                  style={{ fill: 'var(--text-muted)', fontSize: 11 }}
                >
                  Floor {floor}
                </text>

                {/* Unit cells */}
                {Array.from({ length: unitsPerFloor }, (_, pi) => {
                  const pos = pi + 1;
                  const unit = unitMap.get(`${floor}-${pos}`);
                  const riskLevel = unit?.risk_level ?? 'none';
                  const fill = RISK_COLORS[riskLevel] ?? RISK_COLORS.none;
                  const isHighlight = unit?.unit_id === highlightUnitId;
                  const isHovered = hoveredUnit?.unit_id === unit?.unit_id && unit != null;
                  const x = labelW + pi * (cellSize + gap);
                  const hasTickets = unit && unit.open_ticket_count > 0;

                  return (
                    <g key={`${floor}-${pos}`}>
                      <rect
                        x={x}
                        y={y}
                        width={cellSize}
                        height={cellSize}
                        rx={6}
                        fill={fill}
                        opacity={isHovered ? 0.9 : 0.7}
                        stroke={isHighlight ? 'var(--accent)' : 'transparent'}
                        strokeWidth={isHighlight ? 3 : 0}
                        style={{
                          cursor: hasTickets && onUnitSwitch ? 'pointer' : 'default',
                          transition: 'opacity 0.15s ease',
                        }}
                        onMouseEnter={(e) => {
                          if (unit && riskLevel !== 'none') {
                            setHoveredUnit(unit);
                            const rect = e.currentTarget.getBoundingClientRect();
                            const tooltipW = 200;
                            const tooltipX =
                              rect.right + 8 + tooltipW > window.innerWidth
                                ? rect.left - tooltipW - 8
                                : rect.right + 8;
                            setTooltipPos({ x: tooltipX, y: rect.top });
                          }
                        }}
                        onMouseLeave={() => {
                          setHoveredUnit(null);
                          setTooltipPos(null);
                        }}
                        onClick={() => handleCellClick(unit)}
                      >
                        {isHighlight && (
                          <animate
                            attributeName="stroke-opacity"
                            values="1;0.3;1"
                            dur="1.5s"
                            repeatCount="indefinite"
                          />
                        )}
                      </rect>
                      {unit && unit.open_ticket_count > 0 && (
                        <text
                          x={x + cellSize / 2}
                          y={y + cellSize / 2 + 4}
                          textAnchor="middle"
                          style={{
                            fill: '#fff',
                            fontSize: 12,
                            fontWeight: 600,
                            pointerEvents: 'none',
                          }}
                        >
                          {unit.open_ticket_count}
                        </text>
                      )}
                    </g>
                  );
                })}
              </g>
            );
          })}

          {/* Gravity lines connecting causally related units in same riser */}
          {gravityLines.map((line, idx) => {
            const cx = labelW + (line.pos - 1) * (cellSize + gap) + cellSize / 2;
            const sourceFi = floorCount - line.sourceFloor;
            const effectFi = floorCount - line.effectFloor;
            const y1 = gridTopY + sourceFi * (cellSize + gap) + cellSize;
            const y2 = gridTopY + effectFi * (cellSize + gap);
            const arrowSize = 5;
            return (
              <g key={`gravity-${idx}`} opacity={0.5}>
                <line
                  x1={cx}
                  y1={y1 + 2}
                  x2={cx}
                  y2={y2 - 2}
                  stroke="var(--accent)"
                  strokeWidth="1.5"
                  strokeDasharray="4 3"
                />
                {/* Downward arrow */}
                <path
                  d={`M${cx - arrowSize} ${y2 - arrowSize - 2} L${cx} ${y2 - 2} L${cx + arrowSize} ${y2 - arrowSize - 2}`}
                  fill="none"
                  stroke="var(--accent)"
                  strokeWidth="1.5"
                />
              </g>
            );
          })}

          {/* Basement icon + label */}
          <g transform={`translate(${svgW / 2}, ${gridTopY + gridH + 4})`}>
            <rect x={-12} y={0} width={24} height={4} rx={1} fill="var(--text-muted)" opacity={0.5} />
            <rect x={-9} y={6} width={18} height={3} rx={1} fill="var(--text-muted)" opacity={0.35} />
            <rect x={-6} y={11} width={12} height={3} rx={1} fill="var(--text-muted)" opacity={0.2} />
            <text
              x={0}
              y={24}
              textAnchor="middle"
              style={{ fill: 'var(--text-muted)', fontSize: 9 }}
            >
              Basement
            </text>
          </g>
        </svg>
      </div>

      {/* Hover tooltip (portal-style, fixed position) */}
      {hoveredUnit && tooltipPos && (
        <div
          style={{
            position: 'fixed',
            left: tooltipPos.x,
            top: tooltipPos.y,
            width: 200,
            backgroundColor: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            padding: '8px 12px',
            zIndex: 1000,
            pointerEvents: 'none',
            boxShadow: '0 4px 12px rgba(0,0,0,0.3)',
            animation: 'fadeIn 0.15s ease-out',
          }}
        >
          <div
            className="text-xs font-semibold mb-1"
            style={{ color: 'var(--text-primary)' }}
          >
            Unit {hoveredUnit.unit_id}
          </div>
          <div className="text-xs space-y-0.5" style={{ color: 'var(--text-secondary)' }}>
            <div>{hoveredUnit.open_ticket_count} open / {hoveredUnit.ticket_count} total tickets</div>
            {hoveredUnit.has_ghost && (
              <div style={{ color: 'var(--danger)' }}>Ghost detected</div>
            )}
            {hoveredUnit.categories.length > 0 && (
              <div className="flex gap-1 flex-wrap mt-1">
                {hoveredUnit.categories.map((cat) => (
                  <span
                    key={cat}
                    className="px-1.5 py-0.5 rounded text-xs"
                    style={{ backgroundColor: 'rgba(255,255,255,0.08)', color: 'var(--text-muted)' }}
                  >
                    {formatCategory(cat)}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
