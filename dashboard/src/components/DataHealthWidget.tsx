import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';
import { ShieldCheck, ChevronDown, ChevronUp, AlertCircle } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type { BuildingHealthItem } from '@/types/api';

const COLORS = {
  active: '#00C853',
  pending: '#FFAB00',
  inactive: '#FF3B30',
};

const LEVEL_LABELS = {
  active: 'Active',
  pending: 'Pending',
  inactive: 'Inactive',
};

function ScoreBadge({ score, level }: { score: number; level: string }) {
  const color = COLORS[level as keyof typeof COLORS] ?? '#888';
  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium"
      style={{ backgroundColor: `${color}20`, color }}
    >
      {score.toFixed(0)}
    </span>
  );
}

function ProgressBar({ value, color }: { value: number; color: string }) {
  return (
    <div className="h-1.5 rounded-full w-full" style={{ backgroundColor: 'var(--border)' }}>
      <div
        className="h-1.5 rounded-full transition-all"
        style={{ width: `${Math.min(value, 100)}%`, backgroundColor: color }}
      />
    </div>
  );
}

function BuildingRow({ building }: { building: BuildingHealthItem }) {
  const [expanded, setExpanded] = useState(false);
  const color = COLORS[building.shield_level] ?? '#888';

  const subScores = [
    { label: 'Metadata', value: building.metadata_score, color: '#6C63FF' },
    { label: 'Master Data', value: building.master_data_score, color: '#00B8D4' },
    { label: 'Evidence', value: building.evidence_score, color: '#FF6D00' },
    { label: 'Operational', value: building.operational_score, color: '#00C853' },
  ];

  return (
    <div className="border-b last:border-b-0" style={{ borderColor: 'var(--border)' }}>
      <button
        className="w-full flex items-center gap-3 py-2.5 px-3 text-left hover:bg-[var(--bg-primary)] transition-colors cursor-pointer"
        onClick={() => setExpanded(!expanded)}
      >
        <div
          className="w-2.5 h-2.5 rounded-full flex-shrink-0"
          style={{ backgroundColor: color }}
        />
        <div className="flex-1 min-w-0">
          <p className="text-sm truncate" style={{ color: 'var(--text-primary)' }}>
            {building.building_address}
          </p>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
            {building.erp_id}
            {building.action_items.length > 0 && (
              <span> — {building.action_items[0]}</span>
            )}
          </p>
        </div>
        <ScoreBadge score={building.overall_score} level={building.shield_level} />
        {expanded ? <ChevronUp size={14} style={{ color: 'var(--text-muted)' }} /> : <ChevronDown size={14} style={{ color: 'var(--text-muted)' }} />}
      </button>

      {expanded && (
        <div className="px-3 pb-3 space-y-2" style={{ animation: 'fadeIn 0.2s ease-out' }}>
          {/* Sub-scores */}
          <div className="grid grid-cols-2 gap-2">
            {subScores.map((s) => (
              <div key={s.label}>
                <div className="flex items-center justify-between mb-0.5">
                  <span className="text-xs" style={{ color: 'var(--text-muted)' }}>{s.label}</span>
                  <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>{s.value.toFixed(0)}%</span>
                </div>
                <ProgressBar value={s.value} color={s.color} />
              </div>
            ))}
          </div>

          {/* Action items */}
          {building.action_items.length > 0 && (
            <div className="mt-2 space-y-1">
              {building.action_items.map((item, i) => (
                <div key={i} className="flex items-start gap-1.5">
                  <AlertCircle size={12} className="mt-0.5 flex-shrink-0" style={{ color: 'var(--warning)' }} />
                  <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>{item}</span>
                </div>
              ))}
            </div>
          )}

          {/* Master data stats */}
          <div className="text-xs" style={{ color: 'var(--text-muted)' }}>
            {building.units_with_master_data}/{building.unit_count} units with master data
          </div>
        </div>
      )}
    </div>
  );
}

export function DataHealthWidget() {
  const { scopeOrgId } = usePlatform();

  const { data, isLoading, isError } = useQuery({
    queryKey: ['data-health', scopeOrgId],
    queryFn: () => api.getDataHealth(scopeOrgId),
  });

  if (isLoading) {
    return (
      <div
        className="rounded-xl border p-5"
        style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
      >
        <div className="h-5 w-32 rounded mb-4" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
    );
  }

  if (isError || !data) return null;

  const chartData = [
    { name: 'Active', value: data.active_count, color: COLORS.active },
    { name: 'Pending', value: data.pending_count, color: COLORS.pending },
    { name: 'Inactive', value: data.inactive_count, color: COLORS.inactive },
  ].filter((d) => d.value > 0);

  // Sort buildings: inactive first, then pending, then active
  const sortedBuildings = [...data.buildings].sort((a, b) => {
    const order = { inactive: 0, pending: 1, active: 2 };
    return (order[a.shield_level] ?? 3) - (order[b.shield_level] ?? 3);
  });

  return (
    <div
      className="rounded-xl border p-5"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="flex items-center gap-2 mb-4">
        <ShieldCheck size={16} style={{ color: 'var(--accent)' }} />
        <h3 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
          Data Health
        </h3>
      </div>

      {data.total_buildings === 0 ? (
        <div className="py-8 text-center">
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>No buildings in portfolio</p>
        </div>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie
                data={chartData}
                cx="50%"
                cy="50%"
                innerRadius={50}
                outerRadius={75}
                paddingAngle={3}
                dataKey="value"
              >
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={entry.color} />
                ))}
              </Pie>
            </PieChart>
          </ResponsiveContainer>

          {/* Center label */}
          <div className="text-center -mt-[108px] mb-[52px]">
            <p className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
              {data.portfolio_score.toFixed(0)}
            </p>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {LEVEL_LABELS[data.portfolio_level as keyof typeof LEVEL_LABELS] ?? data.portfolio_level}
            </p>
          </div>

          {/* Legend */}
          <div className="flex justify-center gap-4 mt-3">
            {chartData.map((d) => (
              <div key={d.name} className="flex items-center gap-1.5">
                <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: d.color }} />
                <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {d.name} ({d.value})
                </span>
              </div>
            ))}
          </div>

          {/* Building list */}
          <div className="mt-4 rounded-lg border overflow-hidden" style={{ borderColor: 'var(--border)', maxHeight: 280, overflowY: 'auto' }}>
            {sortedBuildings.map((b) => (
              <BuildingRow key={b.building_id} building={b} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
