import { useQuery } from '@tanstack/react-query';
import { Building2, Ticket, Ghost, AlertTriangle } from 'lucide-react';
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { api } from '@/lib/api';
import { KpiCard } from '@/components/KpiCard';
import { PortfolioMap } from '@/components/PortfolioMap';
import { formatCategory } from '@/lib/utils';

const STATUS_COLORS: Record<string, string> = {
  detected: '#4f8cff',
  assigned: '#fbbf24',
  inspected: '#a78bfa',
  resolved: '#34d399',
};

const CATEGORY_COLORS = ['#4f8cff', '#f87171', '#fbbf24', '#34d399', '#a78bfa', '#fb923c', '#67e8f9', '#f472b6'];

export function DashboardPage() {
  const { data: summary, isLoading: summaryLoading } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: api.getSummary,
  });

  const { data: mapData, isLoading: mapLoading } = useQuery({
    queryKey: ['dashboard-map'],
    queryFn: api.getMap,
  });

  if (summaryLoading || mapLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-sm" style={{ color: 'var(--text-muted)' }}>Loading dashboard...</div>
      </div>
    );
  }

  if (!summary || !mapData) return null;

  const statusData = Object.entries(summary.tickets_by_status)
    .filter(([, v]) => v > 0)
    .map(([key, value]) => ({ name: key, value }));

  const categoryData = summary.tickets_by_category.map((c) => ({
    name: formatCategory(c.category),
    count: c.count,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Portfolio Overview</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Real-time property maintenance command center
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Buildings"
          value={summary.total_buildings}
          subtitle={`${summary.high_risk_building_count} high risk`}
          icon={Building2}
        />
        <KpiCard
          title="Open Tickets"
          value={summary.open_tickets}
          subtitle={`of ${summary.total_tickets} total`}
          icon={Ticket}
          accentColor="var(--warning)"
        />
        <KpiCard
          title="Ghost Tickets"
          value={summary.ghost_tickets}
          subtitle="Recurring issues"
          icon={Ghost}
          accentColor="var(--danger)"
        />
        <KpiCard
          title="Avg Risk Score"
          value={summary.avg_risk_score}
          subtitle="Across portfolio"
          icon={AlertTriangle}
          accentColor={summary.avg_risk_score > 60 ? 'var(--danger)' : summary.avg_risk_score > 40 ? 'var(--warning)' : 'var(--success)'}
        />
      </div>

      {/* Map */}
      <div>
        <h2 className="text-lg font-semibold mb-3" style={{ color: 'var(--text-primary)' }}>Portfolio Map</h2>
        <PortfolioMap buildings={mapData.buildings} />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Status Pie Chart */}
        <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>Tickets by Status</h3>
          <ResponsiveContainer width="100%" height={250}>
            <PieChart>
              <Pie
                data={statusData}
                cx="50%"
                cy="50%"
                innerRadius={60}
                outerRadius={90}
                paddingAngle={3}
                dataKey="value"
              >
                {statusData.map((entry) => (
                  <Cell key={entry.name} fill={STATUS_COLORS[entry.name] ?? '#4f8cff'} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--text-primary)' }}
              />
              <Legend
                formatter={(value: string) => <span style={{ color: 'var(--text-secondary)', fontSize: 12 }}>{value}</span>}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Category Bar Chart */}
        <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>Tickets by Category</h3>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={categoryData} layout="vertical" margin={{ left: 20 }}>
              <XAxis type="number" tick={{ fill: 'var(--text-muted)', fontSize: 12 }} />
              <YAxis
                dataKey="name"
                type="category"
                width={130}
                tick={{ fill: 'var(--text-secondary)', fontSize: 11 }}
              />
              <Tooltip
                contentStyle={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--text-primary)' }}
              />
              <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                {categoryData.map((_, i) => (
                  <Cell key={i} fill={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
