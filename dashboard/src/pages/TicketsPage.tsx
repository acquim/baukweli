import { useState, useEffect } from 'react';
import { useQuery, keepPreviousData } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { Ticket, Download, Search } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { BulkActionBar } from '@/components/BulkActionBar';
import { ErrorFallback } from '@/components/ErrorFallback';
import { EmptyState } from '@/components/EmptyState';
import { TableSkeleton } from '@/components/Skeleton';
import { formatCategory } from '@/lib/utils';
import type { TicketListItem } from '@/types/api';

const STATUS_OPTIONS = ['', 'detected', 'assigned', 'inspected', 'resolved'];
const CATEGORY_OPTIONS = ['', 'LEGAL_MOLD', 'SAFETY_FIRE', 'MEP_ELECTRIC', 'MEP_PLUMBING', 'MEP_HEATING'];
const SOURCE_OPTIONS = [
  { value: '', label: 'All Sources' },
  { value: 'immoware24', label: 'Immoware24' },
  { value: 'haufe', label: 'Haufe' },
  { value: 'haufe_axera', label: 'Haufe Axera' },
  { value: 'aareon_wodis', label: 'Aareon Wodis' },
  { value: 'domus_4000', label: 'Domus 4000' },
  { value: 'ix_haus', label: 'iX-Haus' },
  { value: 'casavi', label: 'Casavi' },
  { value: 'casavi_tickets', label: 'Casavi Tickets' },
  { value: 'api', label: 'API' },
];

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, { bg: string; text: string }> = {
    detected: { bg: 'rgba(255,171,0,0.15)', text: '#FFAB00' },
    assigned: { bg: 'rgba(0,242,255,0.15)', text: '#00F2FF' },
    inspected: { bg: 'rgba(0,200,83,0.15)', text: '#00C853' },
    resolved: { bg: 'rgba(90,122,148,0.15)', text: '#5A7A94' },
  };
  const c = colors[status] ?? { bg: 'var(--border)', text: 'var(--text-muted)' };
  return (
    <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-medium" style={{ backgroundColor: c.bg, color: c.text }}>
      {status}
    </span>
  );
}

export function TicketsPage() {
  const navigate = useNavigate();
  const { scopeOrgId, isPlatformUser } = usePlatform();
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');
  const [searchText, setSearchText] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const pageSize = 25;

  // Debounce search input (300ms)
  useEffect(() => {
    const id = setTimeout(() => {
      setDebouncedSearch(searchText);
      setPage(1);
    }, 300);
    return () => clearTimeout(id);
  }, [searchText]);

  const { data, isLoading, isFetching, isError, refetch } = useQuery({
    queryKey: ['tickets', scopeOrgId, page, statusFilter, categoryFilter, sourceFilter, debouncedSearch],
    queryFn: () =>
      api.getTickets({
        page,
        page_size: pageSize,
        status: statusFilter || undefined,
        category: categoryFilter || undefined,
        source_system: sourceFilter || undefined,
        search: debouncedSearch || undefined,
        scopeOrgId,
      }),
    placeholderData: keepPreviousData,
  });

  const toggleSelect = (id: string) => {
    setSelectedIds(prev => prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]);
  };

  const toggleAll = () => {
    if (!data) return;
    const pageIds = data.items.map(t => t.id);
    const allSelected = pageIds.every(id => selectedIds.includes(id));
    if (allSelected) {
      setSelectedIds(prev => prev.filter(id => !pageIds.includes(id)));
    } else {
      setSelectedIds(prev => [...new Set([...prev, ...pageIds])]);
    }
  };

  const handleExport = async () => {
    try {
      const params: Record<string, string> = {};
      if (statusFilter) params.status = statusFilter;
      if (categoryFilter) params.category = categoryFilter;
      const blob = await api.exportTickets(params);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'tickets_export.csv';
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      // ignore export errors
    }
  };

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div>
          <div className="h-7 w-32 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        </div>
        <TableSkeleton rows={8} cols={6} />
      </div>
    );
  }

  if (isError) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Tickets</h1>
        <ErrorFallback message="Could not load tickets." onRetry={() => refetch()} />
      </div>
    );
  }

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = data?.total_pages ?? 1;

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
            <Ticket size={22} className="inline-block mr-2 -mt-1" style={{ color: 'var(--accent)' }} />
            Tickets
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {total} total tickets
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

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-muted)' }} />
          <input
            value={searchText}
            onChange={e => setSearchText(e.target.value)}
            placeholder="Search descriptions or ERP ID..."
            className="pl-8 pr-3 py-2 rounded-lg text-sm w-64"
            style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-primary)', opacity: isFetching ? 0.7 : 1 }}
          />
        </div>
        <select
          value={statusFilter}
          onChange={e => { setStatusFilter(e.target.value); setPage(1); }}
          className="px-3 py-2 rounded-lg text-sm"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
        >
          <option value="">All Statuses</option>
          {STATUS_OPTIONS.filter(Boolean).map(s => (
            <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1)}</option>
          ))}
        </select>
        <select
          value={categoryFilter}
          onChange={e => { setCategoryFilter(e.target.value); setPage(1); }}
          className="px-3 py-2 rounded-lg text-sm"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
        >
          <option value="">All Categories</option>
          {CATEGORY_OPTIONS.filter(Boolean).map(c => (
            <option key={c} value={c}>{formatCategory(c)}</option>
          ))}
        </select>
        <select
          value={sourceFilter}
          onChange={e => { setSourceFilter(e.target.value); setPage(1); }}
          className="px-3 py-2 rounded-lg text-sm"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
        >
          {SOURCE_OPTIONS.map(s => (
            <option key={s.value} value={s.value}>{s.label}</option>
          ))}
        </select>
      </div>

      {/* Table */}
      {items.length === 0 ? (
        <EmptyState icon={Ticket} title="No tickets found" description="Adjust filters or import data." />
      ) : (
        <div className="rounded-xl border overflow-hidden" style={{ borderColor: 'var(--border)' }}>
          <table className="w-full text-sm">
            <thead>
              <tr style={{ backgroundColor: 'var(--bg-card)' }}>
                {!isPlatformUser && (
                  <th className="w-10 px-4 py-3">
                    <input
                      type="checkbox"
                      checked={items.length > 0 && items.every(t => selectedIds.includes(t.id))}
                      onChange={toggleAll}
                      className="cursor-pointer"
                    />
                  </th>
                )}
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>ERP ID</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Description</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Category</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Status</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Ghost</th>
                <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Created</th>
              </tr>
            </thead>
            <tbody>
              {items.map((t: TicketListItem) => (
                <tr
                  key={t.id}
                  className="border-t cursor-pointer transition-colors"
                  style={{ borderColor: 'var(--border)' }}
                  onClick={() => navigate(`/ticket/${t.id}`)}
                >
                  {!isPlatformUser && (
                    <td className="px-4 py-3" onClick={e => e.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(t.id)}
                        onChange={() => toggleSelect(t.id)}
                        className="cursor-pointer"
                      />
                    </td>
                  )}
                  <td className="px-4 py-3 whitespace-nowrap font-mono text-xs" style={{ color: 'var(--text-muted)' }}>
                    {t.source_id || '—'}
                  </td>
                  <td className="px-4 py-3 max-w-xs truncate" style={{ color: 'var(--text-primary)' }}>
                    {t.description_clean}
                  </td>
                  <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-secondary)' }}>
                    {formatCategory(t.category)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={t.status} />
                  </td>
                  <td className="px-4 py-3">
                    {t.is_ghost && (
                      <span className="text-xs font-semibold" style={{ color: 'var(--danger, #FF3B30)' }}>Ghost</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                    {new Date(t.ticket_created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-2">
          <button
            onClick={() => setPage(p => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer disabled:opacity-40"
            style={{ border: '1px solid var(--border)', color: 'var(--text-secondary)' }}
          >
            Previous
          </button>
          <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
            Page {page} of {totalPages}
          </span>
          <button
            onClick={() => setPage(p => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer disabled:opacity-40"
            style={{ border: '1px solid var(--border)', color: 'var(--text-secondary)' }}
          >
            Next
          </button>
        </div>
      )}

      {/* Bulk action bar */}
      {!isPlatformUser && (
        <BulkActionBar selectedIds={selectedIds} onClear={() => setSelectedIds([])} />
      )}
    </div>
  );
}
