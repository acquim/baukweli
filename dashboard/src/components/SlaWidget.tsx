import { useQuery } from '@tanstack/react-query';
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';
import { Clock } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';

const COLORS = {
  on_track: '#00C853',
  at_risk: '#FFAB00',
  breached: '#FF3B30',
};

export function SlaWidget() {
  const { scopeOrgId } = usePlatform();

  const { data, isLoading, isError } = useQuery({
    queryKey: ['sla-overview', scopeOrgId],
    queryFn: () => api.getSlaOverview(scopeOrgId),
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
    { name: 'On Track', value: data.on_track_count, color: COLORS.on_track },
    { name: 'At Risk', value: data.at_risk_count, color: COLORS.at_risk },
    { name: 'Breached', value: data.breached_count, color: COLORS.breached },
  ].filter(d => d.value > 0);

  return (
    <div
      className="rounded-xl border p-5"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="flex items-center gap-2 mb-4">
        <Clock size={16} style={{ color: 'var(--accent)' }} />
        <h3 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>SLA Compliance</h3>
      </div>

      {data.total_tracked === 0 ? (
        <div className="py-8 text-center">
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>No active SLA-tracked tickets</p>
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
              {data.compliance_pct.toFixed(0)}%
            </p>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>compliant</p>
          </div>

          {/* Legend */}
          <div className="flex justify-center gap-4 mt-3">
            {chartData.map(d => (
              <div key={d.name} className="flex items-center gap-1.5">
                <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: d.color }} />
                <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {d.name} ({d.value})
                </span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
