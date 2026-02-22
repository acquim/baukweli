import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts';
import { Users, ShieldAlert, ChevronDown, ChevronUp, Download } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { VendorTable } from '@/components/VendorTable';
import { VendorDeepDivePanel } from '@/components/VendorDeepDivePanel';
import { ErrorFallback } from '@/components/ErrorFallback';
import { EmptyState } from '@/components/EmptyState';
import { ChartSkeleton, TableSkeleton } from '@/components/Skeleton';
import { getGhostRateColor, getVendorStatusStyle, formatCategory } from '@/lib/utils';
import type { SentinelAlert } from '@/types/api';

function SentinelBanner({
  alerts,
  onAction,
}: {
  alerts: SentinelAlert[];
  onAction: (vendorId: string) => void;
}) {
  const [collapsed, setCollapsed] = useState(false);

  if (alerts.length === 0) return null;

  const hasBlock = alerts.some((a) => a.recommended_action === 'block');

  return (
    <div
      className="rounded-xl border overflow-hidden"
      style={{
        borderColor: hasBlock ? 'rgba(255,59,48,0.4)' : 'rgba(255,171,0,0.4)',
        backgroundColor: hasBlock ? 'rgba(255,59,48,0.06)' : 'rgba(255,171,0,0.06)',
        animation: 'fadeIn 0.3s ease-out both',
      }}
    >
      <button
        className="w-full flex items-center justify-between px-5 py-3 cursor-pointer"
        onClick={() => setCollapsed(!collapsed)}
      >
        <div className="flex items-center gap-2">
          <ShieldAlert size={18} style={{ color: hasBlock ? '#FF3B30' : '#FFAB00' }} />
          <span className="text-sm font-semibold" style={{ color: hasBlock ? '#FF3B30' : '#FFAB00' }}>
            {alerts.length} vendor{alerts.length !== 1 ? 's' : ''} require{alerts.length === 1 ? 's' : ''} attention
          </span>
        </div>
        {collapsed ? <ChevronDown size={16} style={{ color: 'var(--text-muted)' }} /> : <ChevronUp size={16} style={{ color: 'var(--text-muted)' }} />}
      </button>

      {!collapsed && (
        <div className="px-5 pb-4 space-y-2">
          {alerts.map((alert) => {
            const actionStyle = getVendorStatusStyle(
              alert.recommended_action === 'block' ? 'blocked' : alert.recommended_action
            );
            return (
              <div
                key={alert.vendor_id}
                className="flex items-center justify-between rounded-lg px-4 py-2.5"
                style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                    {alert.vendor_name}
                  </span>
                  <span className="text-xs font-mono" style={{ color: getGhostRateColor(alert.ghost_rate_pct) }}>
                    {alert.ghost_rate_pct}%
                  </span>
                  <span
                    className="px-1.5 py-0.5 rounded text-xs font-semibold shrink-0"
                    style={{ color: actionStyle.color, backgroundColor: actionStyle.bgColor }}
                  >
                    {alert.recommended_action === 'block' ? 'Block' : alert.recommended_action === 'probation' ? 'Probation' : 'Warning'}
                  </span>
                  {alert.is_high_liability && (
                    <span className="text-xs" style={{ color: '#FF3B30' }}>High liability</span>
                  )}
                </div>
                <button
                  onClick={() => onAction(alert.vendor_id)}
                  className="shrink-0 px-3 py-1 rounded-lg text-xs font-medium cursor-pointer"
                  style={{ color: 'var(--accent)', border: '1px solid var(--border)' }}
                >
                  Take Action
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function VendorSkeleton() {
  return (
    <div className="space-y-6">
      <div>
        <div className="h-7 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-4 w-72 rounded mt-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
      <ChartSkeleton />
      <TableSkeleton rows={4} cols={5} />
    </div>
  );
}

export function VendorPage() {
  const [selectedVendorId, setSelectedVendorId] = useState<string | null>(null);
  const { scopeOrgId } = usePlatform();

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['vendor-accountability', scopeOrgId],
    queryFn: () => api.getVendorAccountability(scopeOrgId),
  });

  const { data: sentinelData } = useQuery({
    queryKey: ['vendor-sentinel', scopeOrgId],
    queryFn: () => api.getVendorSentinel(scopeOrgId),
    enabled: !isLoading && !isError && !!data && data.vendors.length > 0,
  });

  if (isLoading) {
    return <VendorSkeleton />;
  }

  if (isError) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Vendor Accountability</h1>
        </div>
        <ErrorFallback
          message="Could not load vendor data. Please check your connection and try again."
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  if (!data) return null;

  if (data.vendors.length === 0) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Vendor Accountability</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            Track vendor performance by ghost ticket recurrence rates
          </p>
        </div>
        <EmptyState
          icon={Users}
          title="No vendors found"
          description="Vendor data will appear here once tickets are assigned to vendors."
        />
      </div>
    );
  }

  const chartData = data.vendors.map((v) => ({
    name: v.vendor_name.length > 20 ? v.vendor_name.slice(0, 18) + '...' : v.vendor_name,
    ghost_rate: v.ghost_rate_pct,
    total: v.total_tickets,
  }));

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Vendor Accountability</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            Track vendor performance by ghost ticket recurrence rates
          </p>
        </div>
        <button
          onClick={async () => {
            try {
              const blob = await api.exportVendorAccountability(scopeOrgId);
              const url = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = url;
              a.download = 'vendor_accountability.csv';
              a.click();
              URL.revokeObjectURL(url);
            } catch { /* ignore */ }
          }}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
          style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
        >
          <Download size={14} />
          Export CSV
        </button>
      </div>

      {/* Sentinel Alerts Banner */}
      {sentinelData && sentinelData.alerts.length > 0 && (
        <SentinelBanner alerts={sentinelData.alerts} onAction={setSelectedVendorId} />
      )}

      {/* Ghost Rate Chart */}
      <div
        className="rounded-xl border p-5"
        style={{
          backgroundColor: 'var(--bg-card)',
          borderColor: 'var(--border)',
          animation: 'fadeIn 0.5s ease-out 0.1s both',
        }}
      >
        <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>Ghost Rate by Vendor</h3>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={chartData}>
            <XAxis dataKey="name" tick={{ fill: 'var(--text-secondary)', fontSize: 11 }} />
            <YAxis
              tick={{ fill: 'var(--text-muted)', fontSize: 12 }}
              tickFormatter={(v: number) => `${v}%`}
            />
            <Tooltip
              contentStyle={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--text-primary)' }}
              formatter={(value: number | undefined) => [`${value ?? 0}%`, 'Ghost Rate']}
            />
            <ReferenceLine
              y={data.portfolio_avg_ghost_rate}
              stroke="var(--text-muted)"
              strokeDasharray="5 5"
              label={{ value: `Avg ${data.portfolio_avg_ghost_rate}%`, fill: 'var(--text-muted)', fontSize: 11, position: 'right' }}
            />
            <Bar dataKey="ghost_rate" radius={[4, 4, 0, 0]}>
              {chartData.map((entry, i) => (
                <Cell key={i} fill={getGhostRateColor(entry.ghost_rate)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Vendor Table */}
      <div style={{ animation: 'fadeIn 0.5s ease-out 0.2s both' }}>
        <VendorTable vendors={data.vendors} onVendorClick={setSelectedVendorId} />
      </div>

      {/* Deep-Dive Slide-Over */}
      {selectedVendorId && (
        <VendorDeepDivePanel
          vendorId={selectedVendorId}
          onClose={() => setSelectedVendorId(null)}
        />
      )}
    </div>
  );
}
