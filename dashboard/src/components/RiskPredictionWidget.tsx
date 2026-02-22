import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { TrendingUp, TrendingDown, Minus, ChevronDown, ChevronUp } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { getRiskColor } from '@/lib/utils';
import type { RiskPredictionBuilding } from '@/types/api';

const TRAJECTORY_ICON = {
  rising: TrendingUp,
  declining: TrendingDown,
  stable: Minus,
};

const TRAJECTORY_COLOR = {
  rising: '#FF3B30',
  declining: '#00C853',
  stable: 'var(--text-muted)',
};

function BuildingRow({ b }: { b: RiskPredictionBuilding }) {
  const Icon = TRAJECTORY_ICON[b.trajectory];
  return (
    <div
      className="flex items-center justify-between px-4 py-2.5 border-b last:border-b-0"
      style={{ borderColor: 'var(--border)' }}
    >
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
          {b.address || b.erp_id || b.building_id.slice(0, 8)}
        </p>
      </div>
      <div className="flex items-center gap-3 shrink-0 ml-3">
        <span className="text-xs font-mono" style={{ color: getRiskColor(b.current_risk) }}>
          {b.current_risk.toFixed(0)}
        </span>
        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>&rarr;</span>
        <span className="text-xs font-mono font-semibold" style={{ color: getRiskColor(b.predicted_risk) }}>
          {b.predicted_risk.toFixed(0)}
        </span>
        <Icon size={14} style={{ color: TRAJECTORY_COLOR[b.trajectory] }} />
      </div>
    </div>
  );
}

export function RiskPredictionWidget() {
  const [expanded, setExpanded] = useState(false);
  const { scopeOrgId } = usePlatform();

  const { data, isLoading, isError } = useQuery({
    queryKey: ['risk-prediction', scopeOrgId],
    queryFn: () => api.getRiskPrediction(scopeOrgId),
  });

  if (isLoading) {
    return (
      <div
        className="rounded-xl border p-5"
        style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
      >
        <div className="h-5 w-40 rounded mb-4" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="space-y-2">
          {[1, 2, 3].map(i => (
            <div key={i} className="h-10 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
          ))}
        </div>
      </div>
    );
  }

  if (isError || !data) return null;

  const sorted = [...data.buildings].sort((a, b) => b.predicted_risk - a.predicted_risk);
  const displayed = expanded ? sorted : sorted.slice(0, 5);

  return (
    <div
      className="rounded-xl border overflow-hidden"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="px-5 pt-5 pb-3">
        <div className="flex items-center gap-2 mb-1">
          <TrendingUp size={16} style={{ color: 'var(--accent)' }} />
          <h3 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Risk Prediction</h3>
        </div>

        {/* Summary */}
        <div className="flex gap-4 mt-3">
          <div className="flex items-center gap-1.5">
            <TrendingUp size={12} style={{ color: '#FF3B30' }} />
            <span className="text-xs font-semibold" style={{ color: '#FF3B30' }}>{data.buildings_rising} rising</span>
          </div>
          <div className="flex items-center gap-1.5">
            <TrendingDown size={12} style={{ color: '#00C853' }} />
            <span className="text-xs font-semibold" style={{ color: '#00C853' }}>{data.buildings_declining} declining</span>
          </div>
          <div className="flex items-center gap-1.5">
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
              Avg: {data.portfolio_avg_predicted_risk.toFixed(0)}
            </span>
          </div>
        </div>
      </div>

      {/* Building list */}
      <div className="border-t" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center justify-between px-4 py-2 text-xs" style={{ color: 'var(--text-muted)' }}>
          <span>Building</span>
          <span>Current &rarr; Predicted</span>
        </div>
        {displayed.map(b => (
          <BuildingRow key={b.building_id} b={b} />
        ))}
      </div>

      {sorted.length > 5 && (
        <button
          onClick={() => setExpanded(!expanded)}
          className="w-full flex items-center justify-center gap-1 py-2.5 text-xs font-medium cursor-pointer border-t"
          style={{ color: 'var(--accent)', borderColor: 'var(--border)' }}
        >
          {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          {expanded ? 'Show less' : `Show all ${sorted.length} buildings`}
        </button>
      )}
    </div>
  );
}
