import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, ReferenceLine } from 'recharts';
import { Users } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { VendorTable } from '@/components/VendorTable';
import { VendorDeepDivePanel } from '@/components/VendorDeepDivePanel';
import { ErrorFallback } from '@/components/ErrorFallback';
import { EmptyState } from '@/components/EmptyState';
import { ChartSkeleton, TableSkeleton } from '@/components/Skeleton';
import { getGhostRateColor } from '@/lib/utils';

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
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Vendor Accountability</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Track vendor performance by ghost ticket recurrence rates
        </p>
      </div>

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
