import type { UnitRiskData } from '@/types/api';

interface HeatmapCorrelationProps {
  units: UnitRiskData[];
  floorCount: number;
  unitsPerFloor: number;
  highlightUnitId: string | null;
}

const RISK_COLORS: Record<string, string> = {
  critical: '#f87171',
  high: '#fb923c',
  medium: '#fbbf24',
  low: '#34d399',
  none: 'var(--border)',
};

export function HeatmapCorrelation({ units, floorCount, unitsPerFloor, highlightUnitId }: HeatmapCorrelationProps) {
  const unitMap = new Map(units.map(u => [`${u.floor}-${u.position}`, u]));
  const cellSize = 48;
  const gap = 4;
  const labelW = 36;
  const svgW = labelW + unitsPerFloor * (cellSize + gap);
  const svgH = floorCount * (cellSize + gap) + 20;

  return (
    <div
      className="rounded-xl border p-5"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.6s ease-out both',
      }}
    >
      <h3 className="text-sm font-semibold uppercase tracking-wider mb-4" style={{ color: 'var(--text-secondary)' }}>
        Building Heatmap
      </h3>

      <div className="overflow-x-auto">
        <svg width={svgW} height={svgH} viewBox={`0 0 ${svgW} ${svgH}`}>
          {Array.from({ length: floorCount }, (_, fi) => {
            const floor = floorCount - fi;
            const y = fi * (cellSize + gap);

            return (
              <g key={floor}>
                <text
                  x={labelW - 8}
                  y={y + cellSize / 2 + 4}
                  textAnchor="end"
                  style={{ fill: 'var(--text-muted)', fontSize: 11 }}
                >
                  F{floor}
                </text>
                {Array.from({ length: unitsPerFloor }, (_, pi) => {
                  const pos = pi + 1;
                  const unit = unitMap.get(`${floor}-${pos}`);
                  const riskLevel = unit?.risk_level ?? 'none';
                  const fill = RISK_COLORS[riskLevel] ?? RISK_COLORS.none;
                  const isHighlight = unit?.unit_id === highlightUnitId;
                  const x = labelW + pi * (cellSize + gap);

                  return (
                    <g key={`${floor}-${pos}`}>
                      <rect
                        x={x} y={y}
                        width={cellSize} height={cellSize}
                        rx={6}
                        fill={fill}
                        opacity={0.7}
                        stroke={isHighlight ? 'var(--accent)' : 'transparent'}
                        strokeWidth={isHighlight ? 3 : 0}
                      >
                        {isHighlight && (
                          <animate attributeName="stroke-opacity" values="1;0.3;1" dur="1.5s" repeatCount="indefinite" />
                        )}
                      </rect>
                      {unit && unit.open_tickets > 0 && (
                        <text
                          x={x + cellSize / 2}
                          y={y + cellSize / 2 + 4}
                          textAnchor="middle"
                          style={{ fill: '#fff', fontSize: 12, fontWeight: 600 }}
                        >
                          {unit.open_tickets}
                        </text>
                      )}
                    </g>
                  );
                })}
              </g>
            );
          })}
        </svg>
      </div>

      <div className="flex gap-4 mt-3 text-xs" style={{ color: 'var(--text-muted)' }}>
        {Object.entries(RISK_COLORS).filter(([k]) => k !== 'none').map(([label, color]) => (
          <div key={label} className="flex items-center gap-1">
            <span className="inline-block w-3 h-3 rounded" style={{ backgroundColor: color, opacity: 0.7 }} />
            <span className="capitalize">{label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
