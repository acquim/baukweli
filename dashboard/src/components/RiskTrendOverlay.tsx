import { useQuery } from '@tanstack/react-query';
import { X } from 'lucide-react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, Line, CartesianGrid } from 'recharts';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { ErrorFallback } from '@/components/ErrorFallback';
import { ChartSkeleton } from '@/components/Skeleton';

interface RiskTrendOverlayProps {
  onClose: () => void;
}

export function RiskTrendOverlay({ onClose }: RiskTrendOverlayProps) {
  const { scopeOrgId } = usePlatform();
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['risk-trend', scopeOrgId],
    queryFn: () => api.getRiskTrend(scopeOrgId),
  });

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ animation: 'fadeInBackdrop 0.2s ease-out' }}
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0"
        style={{ backgroundColor: 'rgba(0, 0, 0, 0.6)' }}
        onClick={onClose}
      />

      {/* Content */}
      <div
        className="relative rounded-xl border p-6 w-full max-w-2xl"
        style={{
          backgroundColor: 'var(--bg-card)',
          borderColor: 'var(--border)',
          animation: 'scaleIn 0.3s ease-out',
        }}
      >
        <div className="flex items-center justify-between mb-6">
          <h3 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
            Risk Trend (6 Months)
          </h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg cursor-pointer transition-colors"
            style={{ color: 'var(--text-muted)' }}
            onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--text-primary)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--text-muted)'; }}
          >
            <X size={18} />
          </button>
        </div>

        {isLoading && <ChartSkeleton />}

        {isError && (
          <ErrorFallback
            message="Could not load trend data."
            onRetry={() => refetch()}
          />
        )}

        {data && data.trend.length === 0 && (
          <div className="py-12 text-center">
            <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
              No trend data available yet
            </p>
          </div>
        )}

        {data && data.trend.length > 0 && (
          <ResponsiveContainer width="100%" height={300}>
            <AreaChart data={data.trend} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis
                dataKey="month"
                tick={{ fill: 'var(--text-secondary)', fontSize: 11 }}
                stroke="var(--border)"
              />
              <YAxis
                yAxisId="left"
                tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
                stroke="var(--border)"
              />
              <YAxis
                yAxisId="right"
                orientation="right"
                tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
                stroke="var(--border)"
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: 'var(--bg-card)',
                  border: '1px solid var(--border)',
                  borderRadius: 8,
                  color: 'var(--text-primary)',
                }}
              />
              <Area
                yAxisId="left"
                type="monotone"
                dataKey="new_tickets"
                name="New Tickets"
                stroke="#00F2FF"
                fill="rgba(0, 242, 255, 0.2)"
                strokeWidth={2}
              />
              <Area
                yAxisId="left"
                type="monotone"
                dataKey="ghost_tickets"
                name="Ghost Tickets"
                stroke="#FF3B30"
                fill="rgba(255, 59, 48, 0.2)"
                strokeWidth={2}
              />
              <Line
                yAxisId="right"
                type="monotone"
                dataKey="avg_risk"
                name="Avg Risk"
                stroke="#FFAB00"
                strokeWidth={2}
                dot={{ fill: '#FFAB00', r: 3 }}
              />
            </AreaChart>
          </ResponsiveContainer>
        )}

        <div className="flex gap-6 mt-4 justify-center">
          <span className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-muted)' }}>
            <span className="w-3 h-0.5 rounded" style={{ backgroundColor: '#00F2FF' }} /> New Tickets
          </span>
          <span className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-muted)' }}>
            <span className="w-3 h-0.5 rounded" style={{ backgroundColor: '#FF3B30' }} /> Ghost Tickets
          </span>
          <span className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-muted)' }}>
            <span className="w-3 h-0.5 rounded" style={{ backgroundColor: '#FFAB00' }} /> Avg Risk
          </span>
        </div>
      </div>
    </div>
  );
}
