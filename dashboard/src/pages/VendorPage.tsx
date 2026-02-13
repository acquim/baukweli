import { useQuery } from '@tanstack/react-query';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { api } from '@/lib/api';
import { VendorTable } from '@/components/VendorTable';
import { getGhostRateColor } from '@/lib/utils';

export function VendorPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['vendor-accountability'],
    queryFn: api.getVendorAccountability,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-sm" style={{ color: 'var(--text-muted)' }}>Loading vendor data...</div>
      </div>
    );
  }

  if (!data) return null;

  const chartData = data.vendors.map((v) => ({
    name: v.vendor_name.length > 20 ? v.vendor_name.slice(0, 18) + '...' : v.vendor_name,
    ghost_rate: v.ghost_rate_pct,
    total: v.total_tickets,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Vendor Accountability</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Track vendor performance by ghost ticket recurrence rates
        </p>
      </div>

      {/* Ghost Rate Chart */}
      <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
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
            <Bar dataKey="ghost_rate" radius={[4, 4, 0, 0]}>
              {chartData.map((entry, i) => (
                <Cell key={i} fill={getGhostRateColor(entry.ghost_rate)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Vendor Table */}
      <VendorTable vendors={data.vendors} />
    </div>
  );
}
