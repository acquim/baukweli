import { Activity } from 'lucide-react';

interface RiskScoreMeterProps {
  riskScore: number;
  ghostChainLength: number;
}

function getRiskLabel(score: number): string {
  if (score >= 75) return 'Critical';
  if (score >= 50) return 'High';
  if (score >= 25) return 'Moderate';
  return 'Low';
}

function getRiskColor(score: number): string {
  if (score >= 75) return 'var(--danger)';
  if (score >= 50) return 'var(--warning)';
  if (score >= 25) return '#00F2FF';
  return 'var(--success)';
}

export function RiskScoreMeter({ riskScore, ghostChainLength }: RiskScoreMeterProps) {
  const color = getRiskColor(riskScore);
  const label = getRiskLabel(riskScore);

  // SVG semicircular gauge
  const cx = 70;
  const cy = 65;
  const radius = 50;
  // Arc from 180deg to 0deg (left to right semicircle)
  const startAngle = Math.PI; // 180 deg
  const endAngle = 0; // 0 deg
  const totalArc = Math.PI; // 180 deg sweep
  const scoreAngle = startAngle - (riskScore / 100) * totalArc;

  // Path for background arc
  const arcPath = (start: number, end: number) => {
    const x1 = cx + radius * Math.cos(start);
    const y1 = cy - radius * Math.sin(start);
    const x2 = cx + radius * Math.cos(end);
    const y2 = cy - radius * Math.sin(end);
    const largeArc = Math.abs(start - end) > Math.PI ? 1 : 0;
    return `M ${x1} ${y1} A ${radius} ${radius} 0 ${largeArc} 1 ${x2} ${y2}`;
  };

  // Needle endpoint
  const needleX = cx + (radius - 8) * Math.cos(scoreAngle);
  const needleY = cy - (radius - 8) * Math.sin(scoreAngle);

  return (
    <div
      className="rounded-xl border p-5 space-y-3"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.35s ease-out both',
      }}
    >
      <h3 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
        Risk Score
      </h3>

      <div className="flex flex-col items-center">
        <svg width="140" height="85" viewBox="0 0 140 80">
          {/* Background arc */}
          <path
            d={arcPath(startAngle, endAngle)}
            fill="none"
            stroke="var(--border)"
            strokeWidth="10"
            strokeLinecap="round"
          />
          {/* Score arc */}
          <path
            d={arcPath(startAngle, scoreAngle)}
            fill="none"
            stroke={color}
            strokeWidth="10"
            strokeLinecap="round"
            style={{ transition: 'all 0.8s ease' }}
          />
          {/* Needle */}
          <line
            x1={cx}
            y1={cy}
            x2={needleX}
            y2={needleY}
            stroke={color}
            strokeWidth="2.5"
            strokeLinecap="round"
            style={{ transition: 'all 0.8s ease' }}
          />
          <circle cx={cx} cy={cy} r="4" fill={color} style={{ transition: 'fill 0.8s ease' }} />
          {/* Score text */}
          <text
            x={cx}
            y={cy + 2}
            textAnchor="middle"
            style={{ fill: color, fontSize: 10, fontWeight: 700, fontFamily: "'JetBrains Mono', monospace" }}
          >
            {Math.round(riskScore)}
          </text>
        </svg>

        <span className="text-sm font-semibold" style={{ color, marginTop: -4 }}>
          {label}
        </span>
      </div>

      {ghostChainLength > 0 && (
        <div
          className="flex items-center gap-2 px-3 py-2 rounded-lg text-xs"
          style={{ backgroundColor: 'rgba(255,171,0,0.1)', color: 'var(--warning)' }}
        >
          <Activity size={12} />
          Ghost Chain: {ghostChainLength} occurrence{ghostChainLength !== 1 ? 's' : ''}
        </div>
      )}
    </div>
  );
}
