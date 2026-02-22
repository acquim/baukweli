import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';
import { Shield, Download, ChevronLeft, ChevronRight } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { ErrorFallback } from '@/components/ErrorFallback';
import { formatCategory, formatRelativeTime } from '@/lib/utils';
import type { AuditActivityEntry } from '@/types/api';

const STATUS_COLORS: Record<string, string> = {
  active: '#00C853',
  warning: '#FFAB00',
  probation: '#FF9500',
  blocked: '#FF3B30',
};

function ComplianceSkeleton() {
  return (
    <div className="space-y-6">
      <div className="h-7 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {[1, 2, 3].map(i => (
          <div key={i} className="h-28 rounded-xl" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        ))}
      </div>
      <div className="h-64 rounded-xl" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
    </div>
  );
}

export function CompliancePage() {
  const { scopeOrgId } = usePlatform();
  const [activityPage, setActivityPage] = useState(1);

  const { data: overview, isLoading: overviewLoading, isError: overviewError, refetch } = useQuery({
    queryKey: ['compliance-overview', scopeOrgId],
    queryFn: () => api.getComplianceOverview(scopeOrgId),
  });

  const { data: activity, isLoading: activityLoading } = useQuery({
    queryKey: ['audit-activity', scopeOrgId, activityPage],
    queryFn: () => api.getAuditActivity({ page: activityPage, page_size: 10, scopeOrgId }),
  });

  const handleExport = async () => {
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
  };

  if (overviewLoading) return <ComplianceSkeleton />;

  if (overviewError || !overview) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Compliance</h1>
        <ErrorFallback message="Could not load compliance data." onRetry={() => refetch()} />
      </div>
    );
  }

  const evidenceData = overview.evidence_by_category.map(c => ({
    name: formatCategory(c.category),
    completion: c.completion_pct,
    total: c.total_tickets,
    inspected: c.with_inspection,
  }));

  const governanceData = Object.entries(overview.vendor_governance_summary)
    .filter(([, v]) => v > 0)
    .map(([key, value]) => ({
      name: key.charAt(0).toUpperCase() + key.slice(1),
      value,
      color: STATUS_COLORS[key] ?? 'var(--text-muted)',
    }));

  const activityPages = activity ? Math.ceil(activity.total / 10) : 1;

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
            <Shield size={22} className="inline-block mr-2 -mt-1" style={{ color: 'var(--accent)' }} />
            Compliance Dashboard
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            Read-only compliance and audit overview
          </p>
        </div>
        <button
          onClick={handleExport}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
          style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
        >
          <Download size={14} />
          Export CSV
        </button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-5 gap-4">
        <SummaryCard label="Buildings" value={overview.total_buildings} />
        <SummaryCard label="Tickets" value={overview.total_tickets} />
        <SummaryCard label="Inspections" value={overview.total_inspections} />
        <SummaryCard label="Evidence Avg" value={`${overview.evidence_completion_avg.toFixed(0)}%`} />
        <SummaryCard label="SLA Compliance" value={`${overview.sla_compliance_pct.toFixed(0)}%`} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Evidence by category */}
        <div className="rounded-xl border p-5" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-secondary)' }}>Evidence Completion by Category</h3>
          <div className="space-y-3">
            {evidenceData.map(c => (
              <div key={c.name}>
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs font-medium" style={{ color: 'var(--text-primary)' }}>{c.name}</span>
                  <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    {c.inspected}/{c.total} ({c.completion.toFixed(0)}%)
                  </span>
                </div>
                <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--border)' }}>
                  <div
                    className="h-full rounded-full transition-all"
                    style={{
                      width: `${c.completion}%`,
                      backgroundColor: c.completion >= 80 ? '#00C853' : c.completion >= 50 ? '#FFAB00' : '#FF3B30',
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Vendor governance */}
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

      {/* Audit activity */}
      <div className="rounded-xl border overflow-hidden" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
        <div className="px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
          <h3 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Recent Audit Activity</h3>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
            {activity?.total ?? 0} total entries
          </p>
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
              {activity.entries.map((entry: AuditActivityEntry) => (
                <tr key={entry.id} className="border-t" style={{ borderColor: 'var(--border)' }}>
                  <td className="px-4 py-3">
                    <span
                      className="inline-flex px-2 py-0.5 rounded text-xs font-medium"
                      style={{ backgroundColor: 'rgba(0,242,255,0.1)', color: 'var(--accent)' }}
                    >
                      {entry.action}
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
              ))}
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
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl border p-4" style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}>
      <p className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>{label}</p>
      <p className="text-xl font-bold mt-1" style={{ color: 'var(--text-primary)' }}>{value}</p>
    </div>
  );
}
