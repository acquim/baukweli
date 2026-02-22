import { AlertTriangle } from 'lucide-react';
import type { VendorGhostBuilding } from '@/types/api';

interface VendorGhostHeatmapProps {
  building: VendorGhostBuilding;
}

function getCellColor(ghostCount: number): string {
  if (ghostCount === 0) return 'var(--border)';
  if (ghostCount === 1) return '#FFAB00';
  return '#FF3B30';
}

export function VendorGhostHeatmap({ building }: VendorGhostHeatmapProps) {
  const { floor_count, units_per_floor, ghost_units, total_ghosts, riser_concentration } = building;

  // Build a lookup: "floor-position" -> ghost_count
  const ghostMap: Record<string, number> = {};
  for (const u of ghost_units) {
    ghostMap[`${u.floor}-${u.position}`] = u.ghost_count;
  }

  const cellSize = 28;
  const gap = 2;
  const labelW = 32;
  const headerH = 16;
  const svgW = labelW + units_per_floor * (cellSize + gap);
  const svgH = headerH + floor_count * (cellSize + gap);

  return (
    <div className="rounded-lg p-3" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs font-medium" style={{ color: 'var(--text-primary)' }}>
          {building.building_address}
        </span>
        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
          {total_ghosts} ghost{total_ghosts !== 1 ? 's' : ''}
        </span>
      </div>

      {riser_concentration && (
        <div
          className="flex items-center gap-1.5 px-2 py-1 rounded text-xs font-medium mb-2"
          style={{ backgroundColor: 'rgba(255,171,0,0.15)', color: '#FFAB00' }}
        >
          <AlertTriangle size={12} />
          Riser Concentration — likely building issue, not vendor
        </div>
      )}

      <svg width={svgW} height={svgH} viewBox={`0 0 ${svgW} ${svgH}`}>
        {/* Column headers (Riser A, B, ...) */}
        {Array.from({ length: units_per_floor }).map((_, ci) => (
          <text
            key={`col-${ci}`}
            x={labelW + ci * (cellSize + gap) + cellSize / 2}
            y={12}
            textAnchor="middle"
            fill="var(--text-muted)"
            fontSize={9}
            fontFamily="system-ui"
          >
            {String.fromCharCode(65 + ci)}
          </text>
        ))}

        {/* Floor rows (top = highest floor) */}
        {Array.from({ length: floor_count }).map((_, fi) => {
          const floor = floor_count - fi;
          const y = headerH + fi * (cellSize + gap);

          return (
            <g key={`floor-${floor}`}>
              {/* Floor label */}
              <text
                x={labelW - 4}
                y={y + cellSize / 2 + 3}
                textAnchor="end"
                fill="var(--text-muted)"
                fontSize={9}
                fontFamily="system-ui"
              >
                {floor}
              </text>

              {/* Unit cells */}
              {Array.from({ length: units_per_floor }).map((_, ci) => {
                const pos = ci + 1;
                const key = `${floor}-${pos}`;
                const count = ghostMap[key] || 0;
                const x = labelW + ci * (cellSize + gap);

                return (
                  <g key={key}>
                    <rect
                      x={x}
                      y={y}
                      width={cellSize}
                      height={cellSize}
                      rx={3}
                      fill={getCellColor(count)}
                      opacity={count === 0 ? 0.3 : 0.85}
                    />
                    {count > 0 && (
                      <text
                        x={x + cellSize / 2}
                        y={y + cellSize / 2 + 4}
                        textAnchor="middle"
                        fill="#fff"
                        fontSize={11}
                        fontWeight="bold"
                        fontFamily="system-ui"
                      >
                        {count}
                      </text>
                    )}
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>

      {/* Legend */}
      <div className="flex items-center gap-3 mt-2 text-xs" style={{ color: 'var(--text-muted)' }}>
        <span className="flex items-center gap-1">
          <span className="inline-block w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: 'var(--border)', opacity: 0.3 }} />
          0
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: '#FFAB00' }} />
          1
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block w-2.5 h-2.5 rounded-sm" style={{ backgroundColor: '#FF3B30' }} />
          2+
        </span>
      </div>
    </div>
  );
}
