import { useState } from 'react';
import { useQuery, keepPreviousData } from '@tanstack/react-query';
import { Shield, Grid3X3, FileBarChart } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { RiskCommandOverview } from '@/components/RiskCommandOverview';
import { RiskHeatmapOverlay } from '@/components/RiskHeatmapOverlay';
import { CorrelationReportPanel } from '@/components/CorrelationReportPanel';
import { ErrorFallback } from '@/components/ErrorFallback';
import { RingSkeleton, TableSkeleton } from '@/components/Skeleton';

type Tab = 'overview' | 'heatmap' | 'report';

const TABS: { key: Tab; label: string; icon: typeof Shield }[] = [
  { key: 'overview', label: 'Consolidated View', icon: Shield },
  { key: 'heatmap', label: 'Heatmap Analysis', icon: Grid3X3 },
  { key: 'report', label: 'Correlation Report', icon: FileBarChart },
];

function LiabilitySkeleton() {
  return (
    <div className="space-y-6">
      <div>
        <div className="h-7 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-4 w-96 rounded mt-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
      <div className="flex items-center gap-8">
        <RingSkeleton />
        <div className="space-y-3">
          <div className="h-5 w-56 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
          <div className="h-4 w-40 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        </div>
      </div>
      <TableSkeleton rows={3} cols={5} />
    </div>
  );
}

export function LiabilityPage() {
  const { scopeOrgId } = usePlatform();
  const [activeTab, setActiveTab] = useState<Tab>('overview');

  // Risk Command filters
  const [vectorFilter, setVectorFilter] = useState<string | null>(null);
  const [strategicFilter, setStrategicFilter] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState('criticality');
  const [sortDesc, setSortDesc] = useState(false);

  // Reset page when filters change
  function handleVectorFilter(v: string | null) {
    setVectorFilter(v);
    setPage(1);
  }
  function handleStrategicFilter(v: string | null) {
    setStrategicFilter(v);
    setPage(1);
  }

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['risk-command', vectorFilter, strategicFilter, page, sortBy, sortDesc, scopeOrgId],
    queryFn: () =>
      api.getRiskCommand({
        vector: vectorFilter || undefined,
        strategic_filter: strategicFilter || undefined,
        page,
        page_size: 20,
        sort_by: sortBy,
        sort_desc: sortDesc,
        scopeOrgId,
      }),
    placeholderData: keepPreviousData,
  });

  // Buildings for heatmap & report tabs
  const { data: buildingsData } = useQuery({
    queryKey: ['buildings-list', scopeOrgId],
    queryFn: () => api.getBuildings(scopeOrgId),
    enabled: activeTab === 'heatmap' || activeTab === 'report',
  });

  if (isLoading && !data) {
    return <LiabilitySkeleton />;
  }

  if (isError) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Risk Command Center</h1>
        </div>
        <ErrorFallback
          message="Could not load risk command data. Please check your connection and try again."
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Risk Command Center</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Portfolio liability exposure across all risk categories
        </p>
      </div>

      {/* Tab Bar */}
      <div className="flex gap-1 rounded-lg p-1" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className="flex items-center gap-2 px-4 py-2 rounded-md text-sm font-medium transition-all"
              style={{
                backgroundColor: active ? 'var(--accent)' : 'transparent',
                color: active ? '#fff' : 'var(--text-secondary)',
                cursor: 'pointer',
                border: 'none',
              }}
            >
              <Icon size={14} />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      {activeTab === 'overview' && (
        <RiskCommandOverview
          data={data}
          vectorFilter={vectorFilter}
          setVectorFilter={handleVectorFilter}
          strategicFilter={strategicFilter}
          setStrategicFilter={handleStrategicFilter}
          page={page}
          setPage={setPage}
          sortBy={sortBy}
          setSortBy={setSortBy}
          sortDesc={sortDesc}
          setSortDesc={setSortDesc}
        />
      )}

      {activeTab === 'heatmap' && (
        <RiskHeatmapOverlay buildings={buildingsData?.items || []} />
      )}

      {activeTab === 'report' && (
        <CorrelationReportPanel
          buildings={buildingsData?.items || []}
          vectors={data.vectors}
          globalShieldScore={data.global_shield_score}
          criticalGapCount={data.critical_gap_count}
          totalCases={data.total_cases}
        />
      )}
    </div>
  );
}
