import { useCallback, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Building2, Ticket, Ghost, AlertTriangle, Shield } from 'lucide-react';
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { KpiCard } from '@/components/KpiCard';
import { PortfolioMap, type ActiveFilter } from '@/components/PortfolioMap';
import { ErrorFallback } from '@/components/ErrorFallback';
import { AlertsFeed, type Alert } from '@/components/AlertsFeed';
import { QuickTaskModal } from '@/components/QuickTaskModal';
import { RiskTrendOverlay } from '@/components/RiskTrendOverlay';
import { KpiCardSkeleton, MapSkeleton, ChartSkeleton } from '@/components/Skeleton';
import { SlaWidget } from '@/components/SlaWidget';
import { RiskPredictionWidget } from '@/components/RiskPredictionWidget';
import { DataHealthWidget } from '@/components/DataHealthWidget';
import { formatCategory, STATUS_COLORS, CATEGORY_COLORS } from '@/lib/utils';

function DashboardSkeleton() {
  return (
    <div className="space-y-6">
      <div>
        <div className="h-7 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-4 w-72 rounded mt-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map((i) => <KpiCardSkeleton key={i} />)}
      </div>
      <MapSkeleton />
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <ChartSkeleton />
        <ChartSkeleton />
      </div>
    </div>
  );
}

/** Custom Y-axis tick that highlights LEGAL_MOLD with a shield indicator */
function CategoryTick({ x, y, payload }: { x: number; y: number; payload: { value: string } }) {
  const isLegalMold = payload.value === 'LEGAL MOLD';
  return (
    <text
      x={x}
      y={y}
      dy={4}
      textAnchor="end"
      fill={isLegalMold ? 'var(--danger)' : 'var(--text-secondary)'}
      fontSize={11}
      fontWeight={isLegalMold ? 700 : 400}
    >
      {isLegalMold ? `\u{1F6E1} ${payload.value}` : payload.value}
    </text>
  );
}

export function DashboardPage() {
  const [activeFilter, setActiveFilter] = useState<ActiveFilter>(null);
  const [focusBuildingId, setFocusBuildingId] = useState<string | null>(null);
  const [quickTaskBuilding, setQuickTaskBuilding] = useState<{ id: string; address: string; alertType?: Alert['type']; alertMessage?: string } | null>(null);
  const mapRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  const { scopeOrgId, isPlatformUser } = usePlatform();

  const handleAlertClick = useCallback((alert: Alert) => {
    // Always open the Quick Task modal for dispatch
    setQuickTaskBuilding({ id: alert.buildingId, address: alert.buildingAddress, alertType: alert.type, alertMessage: alert.message });

    switch (alert.type) {
      case 'high_risk':
      case 'no_inspection':
        setFocusBuildingId(alert.buildingId);
        mapRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        break;
      case 'recurring':
        // Modal opens above; no extra navigation needed
        break;
    }
  }, []);

  const handleFocusComplete = useCallback(() => {
    setFocusBuildingId(null);
  }, []);

  const { data: summary, isLoading: summaryLoading, isError: summaryError, refetch: refetchSummary } = useQuery({
    queryKey: ['dashboard-summary', scopeOrgId],
    queryFn: () => api.getSummary(scopeOrgId),
  });

  const { data: mapData, isLoading: mapLoading, isError: mapError, refetch: refetchMap } = useQuery({
    queryKey: ['dashboard-map', scopeOrgId],
    queryFn: () => api.getMap(scopeOrgId),
  });

  const handleFilterClick = (filter: ActiveFilter) => {
    setActiveFilter((prev) => (prev === filter ? null : filter));
  };

  if (summaryLoading || mapLoading) {
    return <DashboardSkeleton />;
  }

  if (summaryError || mapError) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Portfolio Overview</h1>
        </div>
        <ErrorFallback
          message="Could not load dashboard data. Please check your connection and try again."
          onRetry={() => { refetchSummary(); refetchMap(); }}
        />
      </div>
    );
  }

  if (!summary || !mapData) return null;

  // Pie chart data
  const statusData = Object.entries(summary.tickets_by_status)
    .filter(([, v]) => v > 0)
    .map(([key, value]) => ({ name: key, value }));

  // Category bar chart data (with ghost split for hatching)
  const categoryData = summary.tickets_by_category.map((c) => ({
    name: formatCategory(c.category),
    normalCount: c.count - c.ghost_count,
    ghostCount: c.ghost_count,
    total: c.count,
  }));

  // Status bar chart data (for when Open Tickets filter is active)
  const statusBarData = Object.entries(summary.tickets_by_status)
    .filter(([, v]) => v > 0)
    .map(([key, value]) => ({ name: key, count: value }));

  return (
    <div className="space-y-6">
      <div style={{ animation: 'fadeIn 0.3s ease-out both' }}>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Portfolio Overview</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Real-time property maintenance command center
          {activeFilter && (
            <span style={{ color: 'var(--accent)' }}> — filtered</span>
          )}
        </p>
      </div>

      {/* KPI Cards — click to filter */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          title="Buildings"
          value={summary.total_buildings}
          subtitle={`${summary.high_risk_building_count} high risk`}
          icon={Building2}
          animationDelay="0ms"
          isActive={activeFilter === 'buildings'}
          onClick={() => handleFilterClick('buildings')}
        />
        <KpiCard
          title="Open Tickets"
          value={summary.open_tickets}
          subtitle={`of ${summary.total_tickets} total`}
          icon={Ticket}
          accentColor="var(--warning)"
          animationDelay="60ms"
          isActive={activeFilter === 'open_tickets'}
          onClick={() => handleFilterClick('open_tickets')}
        />
        <KpiCard
          title="Ghost Tickets"
          value={summary.ghost_tickets}
          subtitle="Recurring issues"
          icon={Ghost}
          accentColor="var(--danger)"
          animationDelay="120ms"
          isActive={activeFilter === 'ghost_tickets'}
          onClick={() => handleFilterClick('ghost_tickets')}
        />
        <KpiCard
          title="Avg Risk Score"
          value={summary.avg_risk_score}
          subtitle="Across portfolio"
          icon={AlertTriangle}
          accentColor={summary.avg_risk_score > 60 ? 'var(--danger)' : summary.avg_risk_score > 40 ? 'var(--warning)' : 'var(--success)'}
          animationDelay="180ms"
          isActive={activeFilter === 'avg_risk'}
          onClick={() => handleFilterClick('avg_risk')}
        />
      </div>

      {/* Map */}
      <div ref={mapRef} style={{ animation: 'fadeIn 0.5s ease-out 0.2s both' }}>
        <h2 className="text-lg font-semibold mb-3" style={{ color: 'var(--text-primary)' }}>
          Portfolio Map
          {activeFilter === 'buildings' && <span className="text-sm font-normal ml-2" style={{ color: 'var(--text-muted)' }}>showing high-risk only</span>}
          {activeFilter === 'ghost_tickets' && <span className="text-sm font-normal ml-2" style={{ color: 'var(--text-muted)' }}>highlighting ghost buildings</span>}
        </h2>
        <PortfolioMap
          buildings={mapData.buildings}
          activeFilter={activeFilter}
          focusBuildingId={focusBuildingId}
          onFocusComplete={handleFocusComplete}
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6" style={{ animation: 'fadeIn 0.5s ease-out 0.4s both' }}>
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
                  <Cell key={entry.name} fill={STATUS_COLORS[entry.name] ?? '#00F2FF'} />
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

        {/* Category Bar Chart OR Status Bar Chart */}
        <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
          {activeFilter === 'open_tickets' ? (
            <>
              <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>Tickets by Status</h3>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={statusBarData} layout="vertical" margin={{ left: 20 }}>
                  <XAxis type="number" tick={{ fill: 'var(--text-muted)', fontSize: 12 }} />
                  <YAxis
                    dataKey="name"
                    type="category"
                    width={90}
                    tick={{ fill: 'var(--text-secondary)', fontSize: 11 }}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--text-primary)' }}
                  />
                  <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                    {statusBarData.map((entry) => (
                      <Cell key={entry.name} fill={STATUS_COLORS[entry.name] ?? '#00F2FF'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </>
          ) : (
            <>
              <h3 className="text-sm font-medium mb-4 flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
                Tickets by Category
                <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                  (hatched = ghost)
                </span>
              </h3>
              <ResponsiveContainer width="100%" height={250}>
                <BarChart data={categoryData} layout="vertical" margin={{ left: 20 }}>
                  <defs>
                    <pattern id="ghost-hatch" patternUnits="userSpaceOnUse" width="6" height="6" patternTransform="rotate(45)">
                      <line x1="0" y1="0" x2="0" y2="6" stroke="rgba(255,255,255,0.4)" strokeWidth="2" />
                    </pattern>
                  </defs>
                  <XAxis type="number" tick={{ fill: 'var(--text-muted)', fontSize: 12 }} />
                  <YAxis
                    dataKey="name"
                    type="category"
                    width={130}
                    tick={(props: { x: number; y: number; payload: { value: string } }) => <CategoryTick {...props} />}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', borderRadius: 8, color: 'var(--text-primary)' }}
                    formatter={(value: number, name: string) => [value, name === 'normalCount' ? 'Normal' : 'Ghost']}
                  />
                  <Bar dataKey="normalCount" stackId="cat" radius={[0, 0, 0, 0]} name="normalCount">
                    {categoryData.map((_, i) => (
                      <Cell key={i} fill={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} />
                    ))}
                  </Bar>
                  <Bar dataKey="ghostCount" stackId="cat" radius={[0, 4, 4, 0]} name="ghostCount">
                    {categoryData.map((_, i) => (
                      <Cell key={i} fill="url(#ghost-hatch)" stroke={CATEGORY_COLORS[i % CATEGORY_COLORS.length]} strokeWidth={1} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </>
          )}
        </div>
      </div>

      {/* Data Health + SLA + Risk Prediction widgets */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6" style={{ animation: 'fadeIn 0.5s ease-out 0.5s both' }}>
        <DataHealthWidget />
        <SlaWidget />
        <RiskPredictionWidget />
      </div>

      {/* Alerts Feed */}
      <AlertsFeed buildings={mapData.buildings} onAlertClick={handleAlertClick} />

      {/* Risk Trend Overlay */}
      {activeFilter === 'avg_risk' && (
        <RiskTrendOverlay onClose={() => setActiveFilter(null)} />
      )}

      {/* Quick Task Modal — hidden for platform read-only users */}
      {quickTaskBuilding && !isPlatformUser && (
        <QuickTaskModal
          buildingId={quickTaskBuilding.id}
          buildingAddress={quickTaskBuilding.address}
          alertType={quickTaskBuilding.alertType}
          alertMessage={quickTaskBuilding.alertMessage}
          onClose={() => setQuickTaskBuilding(null)}
          onSent={() => setQuickTaskBuilding(null)}
        />
      )}
    </div>
  );
}
