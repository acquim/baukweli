import { useState, useCallback } from 'react';
import { useQuery, keepPreviousData } from '@tanstack/react-query';
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';
import { Shield, Download, ChevronLeft, ChevronRight, FileText, AlertTriangle, Search, Send } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { ErrorFallback } from '@/components/ErrorFallback';
import { formatCategory, formatRelativeTime } from '@/lib/utils';
import { QuickTaskModal, type TicketContext } from '@/components/QuickTaskModal';
import type { AuditActivityEntry, EvidenceGapItem } from '@/types/api';

const STATUS_COLORS: Record<string, string> = {
  active: '#00C853',
  warning: '#FFAB00',
  probation: '#FF9500',
  blocked: '#FF3B30',
};

const CRITICALITY_COLORS: Record<string, string> = {
  critical: '#FF3B30',
  high: '#FF9500',
  medium: '#FFAB00',
  low: '#00C853',
};

const ACTION_CATEGORY_COLORS: Record<string, { bg: string; color: string }> = {
  shield_event: { bg: 'rgba(0,242,255,0.12)', color: '#00F2FF' },
  status_change: { bg: 'rgba(255,171,0,0.12)', color: '#FFAB00' },
  dispatch: { bg: 'rgba(0,200,83,0.12)', color: '#00C853' },
  governance: { bg: 'rgba(255,59,48,0.12)', color: '#FF3B30' },
  view: { bg: 'rgba(128,128,128,0.12)', color: '#888' },
};

const EVIDENCE_TYPES = ['Inspection', 'Moisture', 'Photos', 'GPS', 'Tenant Stmt'] as const;
const CATEGORY_EVIDENCE_MAP: Record<string, string[]> = {
  LEGAL_MOLD: ['inspection', 'moisture_reading', 'photos', 'gps_geotag', 'tenant_statement'],
  SAFETY_FIRE: ['inspection', 'photos', 'gps_geotag', 'tenant_statement'],
  MEP_PLUMBING: ['inspection', 'moisture_reading', 'photos', 'gps_geotag'],
  MEP_HEATING: ['inspection', 'photos', 'gps_geotag', 'tenant_statement'],
  MEP_ELECTRIC: ['inspection', 'photos', 'gps_geotag', 'tenant_statement'],
};
const EVIDENCE_TYPE_KEYS = ['inspection', 'moisture_reading', 'photos', 'gps_geotag', 'tenant_statement'];
const HIGH_LIABILITY = new Set(['LEGAL_MOLD', 'SAFETY_FIRE']);

const GAP_FILTER_CHIPS = [
  { label: 'Critical Only', param: { criticality: 'critical' } },
  { label: 'Missing Moisture', param: { criticality: undefined } },
  { label: 'Missing Photos', param: { criticality: undefined } },
  { label: 'No GPS', param: { criticality: undefined } },
  { label: 'No Inspection', param: { criticality: undefined } },
] as const;

const ACTIVITY_TABS = [
  { label: 'All', value: '' },
  { label: 'Shield Events', value: 'shield_event' },
  { label: 'Status Changes', value: 'status_change' },
  { label: 'Governance', value: 'governance' },
  { label: 'Dispatches', value: 'dispatch' },
] as const;

function ComplianceSkeleton() {
  return (
    <div className="space-y-6">
      <div className="h-7 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[1, 2, 3, 4, 5].map(i => (
          <div key={i} className="h-28 rounded-xl" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        ))}
      </div>
      <div className="h-64 rounded-xl" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
    </div>
  );
}

export function CompliancePage() {
  const { scopeOrgId, isPlatformUser } = usePlatform();
  const [activityPage, setActivityPage] = useState(1);
  const [activityTab, setActivityTab] = useState('');
  const [gapFilter, setGapFilter] = useState<string | null>(null);
  const [gapPage, setGapPage] = useState(1);
  const [dispatchTarget, setDispatchTarget] = useState<{ gap: EvidenceGapItem } | null>(null);

  const { data: overview, isLoading: overviewLoading, isError: overviewError, refetch } = useQuery({
    queryKey: ['compliance-overview', scopeOrgId],
    queryFn: () => api.getComplianceOverview(scopeOrgId),
  });

  const { data: activity, isLoading: activityLoading } = useQuery({
    queryKey: ['audit-activity', scopeOrgId, activityPage, activityTab],
    queryFn: () => api.getAuditActivity({
      page: activityPage,
      page_size: 10,
      action_category: activityTab || undefined,
      scopeOrgId,
    }),
    placeholderData: keepPreviousData,
  });

  const { data: gaps, isLoading: gapsLoading } = useQuery({
    queryKey: ['compliance-gaps', scopeOrgId, gapFilter, gapPage],
    queryFn: () => {
      const params: Record<string, string | number | undefined> = {
        page: gapPage,
        page_size: 10,
        scopeOrgId: scopeOrgId ?? undefined,
      };
      if (gapFilter === 'Critical Only') {
        params.criticality = 'critical';
      }
      return api.getComplianceGaps(params as any);
    },
    placeholderData: keepPreviousData,
  });

  const handleExportCsv = useCallback(async () => {
    try {
      const blob = await api.exportCompliance(scopeOrgId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'compliance_report.csv';
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      // ignore
    }
  }, [scopeOrgId]);

  const handleExportPdf = useCallback(async () => {
    try {
      const blob = await api.exportCompliancePdf(scopeOrgId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `compliance_report_${new Date().toISOString().slice(0, 10)}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      // ignore
    }
  }, [scopeOrgId]);

  const handleDispatch = useCallback((gap: EvidenceGapItem) => {
    setDispatchTarget({ gap });
  }, []);

  const { data: warrantyCerts } = useQuery({
    queryKey: ['warranty-certificates-count', scopeOrgId],
    queryFn: () => api.getWarrantyCertificates({ status: 'active', page_size: 1, scopeOrgId }),
  });

  if (overviewLoading) return <ComplianceSkeleton />;

  if (overviewError || !overview) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Compliance</h1>
        <ErrorFallback message="Could not load compliance data." onRetry={() => refetch()} />
      </div>
    );
  }

  const governanceData = Object.entries(overview.vendor_governance_summary)
    .filter(([, v]) => v > 0)
    .map(([key, value]) => ({
      name: key.charAt(0).toUpperCase() + key.slice(1),
      value,
      color: STATUS_COLORS[key] ?? 'var(--text-muted)',
    }));

  const activityPages = activity ? Math.ceil(activity.total / 10) : 1;

  // Filter gaps by missing item type (client-side filter on fetched data)
  const filteredGaps = gaps?.gaps.filter(g => {
    if (!gapFilter) return true;
    if (gapFilter === 'Critical Only') return true; // Already filtered server-side
    if (gapFilter === 'Missing Moisture') return g.missing_items.includes('moisture_reading');
    if (gapFilter === 'Missing Photos') return g.missing_items.includes('photos');
    if (gapFilter === 'No GPS') return g.missing_items.includes('gps_geotag');
    if (gapFilter === 'No Inspection') return g.missing_items.includes('inspection');
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
            <Shield size={22} className="inline-block mr-2 -mt-1" style={{ color: 'var(--accent)' }} />
            Compliance Dashboard
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            Portfolio liability shield &amp; evidence monitoring
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleExportPdf}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
            style={{ backgroundColor: 'rgba(0,242,255,0.1)', color: 'var(--accent)', border: '1px solid rgba(0,242,255,0.2)' }}
          >
            <FileText size={14} />
            Export PDF
          </button>
          <button
            onClick={handleExportCsv}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
            style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
          >
            <Download size={14} />
            Export CSV
          </button>
        </div>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        <ShieldScoreCard
          label="Portfolio Shield Score"
          value={overview.weighted_evidence_avg}
        />
        <SummaryCard
          label="Critical Gaps"
          value={overview.critical_gap_count}
          highlight={overview.critical_gap_count > 0}
        />
        <SummaryCard
          label="SLA Compliance"
          value={`${overview.sla_compliance_pct.toFixed(0)}%`}
          subtext={`${overview.total_tickets} tracked`}
        />
        <SummaryCard
          label="Vendor Health"
          value={`${governanceData.find(d => d.name === 'Active')?.value ?? 0} active`}
          subtext={governanceData.filter(d => d.name !== 'Active').map(d => `${d.value} ${d.name.toLowerCase()}`).join(', ') || 'All clear'}
        />
        <SummaryCard
          label="High-Liability Gaps"
          value={overview.high_liability_gap_count}
          highlight={overview.high_liability_gap_count > 0}
          subtext={`${overview.buildings_below_threshold} buildings < 50%`}
        />
        <SummaryCard
          label="Warranted Buildings"
          value={warrantyCerts?.total ?? 0}
          highlight={false}
          subtext={(warrantyCerts?.total ?? 0) > 0 ? 'Active certificates' : 'No certificates yet'}
          color="#00C853"
        />
      </div>

      {/* Liability Gap Matrix */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>
            Liability Gap Matrix
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr>
                  <th className="text-left px-2 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Category</th>
                  {EVIDENCE_TYPES.map(et => (
                    <th key={et} className="text-center px-2 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>{et}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {overview.evidence_by_category.map(c => {
                  const reqs = CATEGORY_EVIDENCE_MAP[c.category] || ['inspection', 'photos', 'gps_geotag'];
                  const pct = c.completion_pct;
                  const isHighLiability = HIGH_LIABILITY.has(c.category);
                  return (
                    <tr key={c.category} className="border-t" style={{ borderColor: 'var(--border)' }}>
                      <td className="px-2 py-2 font-medium" style={{
                        color: 'var(--text-primary)',
                        borderLeft: isHighLiability ? '3px solid #FF3B30' : '3px solid transparent',
                      }}>
                        <span>{formatCategory(c.category)}</span>
                        {isHighLiability && (
                          <span className="ml-1.5 text-[10px] font-semibold px-1 py-0.5 rounded" style={{ backgroundColor: 'rgba(255,59,48,0.12)', color: '#FF3B30' }}>
                            HIGH
                          </span>
                        )}
                      </td>
                      {EVIDENCE_TYPE_KEYS.map((etk, i) => {
                        const isReq = reqs.includes(etk);
                        if (!isReq) {
                          return (
                            <td key={etk} className="text-center px-2 py-2" style={{ color: 'var(--text-muted)', opacity: 0.4 }}>
                              N/A
                            </td>
                          );
                        }
                        const cellColor = pct >= 75 ? '#00C853' : pct >= 33 ? '#FFAB00' : '#FF3B30';
                        return (
                          <td key={etk} className="text-center px-2 py-2">
                            <span
                              className="inline-block w-8 h-5 rounded text-[10px] font-medium leading-5"
                              style={{ backgroundColor: cellColor + '20', color: cellColor }}
                            >
                              {pct.toFixed(0)}%
                            </span>
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <div className="mt-3 flex items-center gap-4 text-[10px]" style={{ color: 'var(--text-muted)' }}>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full" style={{ backgroundColor: '#00C853' }} /> &ge;75%</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full" style={{ backgroundColor: '#FFAB00' }} /> 33-74%</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full" style={{ backgroundColor: '#FF3B30' }} /> &lt;33%</span>
          </div>
        </div>

        {/* Vendor governance donut */}
        <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>Vendor Governance</h3>
          {governanceData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <PieChart>
                <Pie
                  data={governanceData}
                  cx="50%"
                  cy="50%"
                  innerRadius={50}
                  outerRadius={75}
                  paddingAngle={3}
                  dataKey="value"
                >
                  {governanceData.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
          ) : (
            <div className="py-8 text-center">
              <p className="text-sm" style={{ color: 'var(--text-muted)' }}>No vendor data</p>
            </div>
          )}
          <div className="flex flex-wrap justify-center gap-3 mt-2">
            {governanceData.map(d => (
              <div key={d.name} className="flex items-center gap-1.5">
                <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: d.color }} />
                <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {d.name} ({d.value})
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Evidence Gap Scanner */}
      <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Search size={16} style={{ color: 'var(--accent)' }} />
            <h3 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Evidence Gap Scanner</h3>
          </div>
        </div>

        {/* Filter chips */}
        <div className="flex flex-wrap gap-2 mb-4">
          {GAP_FILTER_CHIPS.map(chip => (
            <button
              key={chip.label}
              onClick={() => {
                setGapFilter(gapFilter === chip.label ? null : chip.label);
                setGapPage(1);
              }}
              className="px-3 py-1.5 rounded-full text-xs font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor: gapFilter === chip.label ? 'rgba(0,242,255,0.15)' : 'transparent',
                color: gapFilter === chip.label ? 'var(--accent)' : 'var(--text-muted)',
                border: `1px solid ${gapFilter === chip.label ? 'rgba(0,242,255,0.3)' : 'var(--border)'}`,
              }}
            >
              {chip.label}
            </button>
          ))}
        </div>

        {/* Gap results */}
        <div>
          {gapsLoading ? (
            <div className="space-y-2">
              {[1, 2, 3].map(i => (
                <div key={i} className="h-10 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
              ))}
            </div>
          ) : filteredGaps && filteredGaps.length > 0 ? (
            <>
              <div className="text-xs mb-2" style={{ color: 'var(--text-muted)' }}>
                {gaps?.total ?? 0} tickets with gaps &middot; {gaps?.critical_count ?? 0} critical
              </div>
              <table className="w-full text-xs">
                <thead>
                  <tr>
                    <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Building</th>
                    <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Category</th>
                    <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Missing</th>
                    <th className="text-center px-3 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Score</th>
                    <th className="text-center px-3 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Criticality</th>
                    {!isPlatformUser && (
                      <th className="text-center px-3 py-2 font-medium" style={{ color: 'var(--text-muted)' }}>Action</th>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {filteredGaps.map(gap => (
                    <tr key={gap.ticket_id} className="border-t" style={{ borderColor: 'var(--border)' }}>
                      <td className="px-3 py-2 max-w-[180px] truncate" style={{ color: 'var(--text-primary)' }}>
                        {gap.building_address || '\u2014'}
                      </td>
                      <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>
                        {formatCategory(gap.category)}
                        {gap.is_ghost && (
                          <span className="ml-1 text-[10px] px-1 rounded" style={{ backgroundColor: 'rgba(255,59,48,0.1)', color: '#FF3B30' }}>ghost</span>
                        )}
                      </td>
                      <td className="px-3 py-2" style={{ color: 'var(--text-muted)' }}>
                        {gap.missing_items.map(m => m.replace(/_/g, ' ')).join(', ')}
                      </td>
                      <td className="px-3 py-2 text-center font-mono" style={{ color: 'var(--text-primary)' }}>
                        {gap.weighted_score.toFixed(0)}%
                      </td>
                      <td className="px-3 py-2 text-center">
                        <span
                          className="inline-flex px-2 py-0.5 rounded text-[10px] font-semibold"
                          style={{
                            backgroundColor: (CRITICALITY_COLORS[gap.criticality] ?? '#888') + '20',
                            color: CRITICALITY_COLORS[gap.criticality] ?? '#888',
                          }}
                        >
                          {gap.criticality}
                        </span>
                      </td>
                      {!isPlatformUser && (
                        <td className="px-3 py-2 text-center">
                          <button
                            onClick={() => handleDispatch(gap)}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded text-[10px] font-medium cursor-pointer"
                            style={{ backgroundColor: 'rgba(0,242,255,0.1)', color: 'var(--accent)', border: '1px solid rgba(0,242,255,0.2)' }}
                          >
                            <Send size={10} />
                            Re-inspect
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
              {(gaps?.total ?? 0) > 10 && (
                <div className="flex items-center justify-center gap-2 pt-3">
                  <button
                    onClick={() => setGapPage(p => Math.max(1, p - 1))}
                    disabled={gapPage === 1}
                    className="p-1 rounded cursor-pointer disabled:opacity-40"
                    style={{ color: 'var(--text-muted)' }}
                  >
                    <ChevronLeft size={14} />
                  </button>
                  <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    {gapPage} / {Math.ceil((gaps?.total ?? 0) / 10)}
                  </span>
                  <button
                    onClick={() => setGapPage(p => p + 1)}
                    disabled={gapPage >= Math.ceil((gaps?.total ?? 0) / 10)}
                    className="p-1 rounded cursor-pointer disabled:opacity-40"
                    style={{ color: 'var(--text-muted)' }}
                  >
                    <ChevronRight size={14} />
                  </button>
                </div>
              )}
            </>
          ) : (
            <div className="py-6 text-center">
              <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
                {gapsLoading ? '' : 'No evidence gaps found'}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Audit activity with filter tabs */}
      <div className="rounded-xl border overflow-hidden" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
        <div className="px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Audit Activity</h3>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
            {activity?.total ?? 0} total entries
          </p>
        </div>

        {/* Activity tabs */}
        <div className="flex gap-1 px-4 pt-3 pb-1 overflow-x-auto">
          {ACTIVITY_TABS.map(tab => (
            <button
              key={tab.value}
              onClick={() => { setActivityTab(tab.value); setActivityPage(1); }}
              className="px-3 py-1.5 rounded-full text-xs font-medium cursor-pointer whitespace-nowrap transition-colors"
              style={{
                backgroundColor: activityTab === tab.value ? 'rgba(0,242,255,0.12)' : 'transparent',
                color: activityTab === tab.value ? 'var(--accent)' : 'var(--text-muted)',
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {activityLoading ? (
          <div className="p-6">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-12 rounded mb-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
            ))}
          </div>
        ) : activity && activity.entries.length > 0 ? (
          <table className="w-full text-sm">
            <thead>
              <tr style={{ backgroundColor: 'var(--bg-card)' }}>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Action</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Ticket</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Building</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>User</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Time</th>
              </tr>
            </thead>
            <tbody>
              {activity.entries.map((entry: AuditActivityEntry) => {
                const catStyle = entry.action_category
                  ? ACTION_CATEGORY_COLORS[entry.action_category]
                  : { bg: 'rgba(128,128,128,0.1)', color: 'var(--text-muted)' };
                return (
                  <tr key={entry.id} className="border-t" style={{ borderColor: 'var(--border)' }}>
                    <td className="px-4 py-3">
                      <span
                        className="inline-flex px-2 py-0.5 rounded text-xs font-medium"
                        style={{ backgroundColor: catStyle.bg, color: catStyle.color }}
                      >
                        {entry.action.replace(/_/g, ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs max-w-[200px] truncate" style={{ color: 'var(--text-primary)' }}>
                      {entry.ticket_description || entry.ticket_id.slice(0, 8)}
                    </td>
                    <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {entry.building_address || '\u2014'}
                    </td>
                    <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {entry.user_email || '\u2014'}
                    </td>
                    <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {formatRelativeTime(entry.created_at)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        ) : (
          <div className="py-8 text-center">
            <p className="text-sm" style={{ color: 'var(--text-muted)' }}>No audit activity recorded</p>
          </div>
        )}

        {/* Pagination */}
        {activityPages > 1 && (
          <div className="flex items-center justify-center gap-2 py-3 border-t" style={{ borderColor: 'var(--border)' }}>
            <button
              onClick={() => setActivityPage(p => Math.max(1, p - 1))}
              disabled={activityPage === 1}
              className="p-1.5 rounded cursor-pointer disabled:opacity-40"
              style={{ color: 'var(--text-muted)' }}
            >
              <ChevronLeft size={16} />
            </button>
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {activityPage} / {activityPages}
            </span>
            <button
              onClick={() => setActivityPage(p => Math.min(activityPages, p + 1))}
              disabled={activityPage === activityPages}
              className="p-1.5 rounded cursor-pointer disabled:opacity-40"
              style={{ color: 'var(--text-muted)' }}
            >
              <ChevronRight size={16} />
            </button>
          </div>
        )}
      </div>

      {/* Dispatch modal */}
      {dispatchTarget && (
        <QuickTaskModal
          buildingId=""
          buildingAddress={dispatchTarget.gap.building_address || 'Unknown'}
          alertType="no_inspection"
          alertMessage={`Re-inspect: collect ${dispatchTarget.gap.missing_items.map(m => m.replace(/_/g, ' ')).join(', ')}`}
          ticketContext={{
            category: dispatchTarget.gap.category,
            description: `Collect ${dispatchTarget.gap.missing_items.map(m => m.replace(/_/g, ' ')).join(', ')} for ${formatCategory(dispatchTarget.gap.category)} ticket`,
            isGhost: dispatchTarget.gap.is_ghost,
          }}
          onClose={() => setDispatchTarget(null)}
          onSent={() => setDispatchTarget(null)}
        />
      )}
    </div>
  );
}

function ShieldScoreCard({ label, value }: { label: string; value: number }) {
  const color = value >= 75 ? '#00C853' : value >= 50 ? '#FFAB00' : '#FF3B30';
  return (
    <div className="rounded-xl border p-4" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
      <p className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>{label}</p>
      <div className="flex items-baseline gap-1.5 mt-1">
        <p className="text-xl font-bold" style={{ color }}>{value.toFixed(0)}%</p>
        <Shield size={14} style={{ color }} />
      </div>
      <div className="h-1.5 rounded-full mt-2 overflow-hidden" style={{ backgroundColor: 'var(--border)' }}>
        <div className="h-full rounded-full transition-all" style={{ width: `${value}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}

function SummaryCard({ label, value, highlight, subtext, color }: { label: string; value: string | number; highlight?: boolean; subtext?: string; color?: string }) {
  const borderColor = highlight ? '#FF3B30' : color ? `${color}40` : 'var(--border)';
  const textColor = highlight ? '#FF3B30' : color || 'var(--text-primary)';
  return (
    <div
      className="rounded-xl border p-4"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor,
        borderWidth: (highlight || color) ? '1.5px' : '1px',
      }}
    >
      <p className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>{label}</p>
      <p className="text-xl font-bold mt-1" style={{ color: textColor }}>
        {highlight && typeof value === 'number' && value > 0 && (
          <AlertTriangle size={14} className="inline-block mr-1 -mt-0.5" />
        )}
        {value}
      </p>
      {subtext && (
        <p className="text-[10px] mt-0.5" style={{ color: 'var(--text-muted)' }}>{subtext}</p>
      )}
    </div>
  );
}
