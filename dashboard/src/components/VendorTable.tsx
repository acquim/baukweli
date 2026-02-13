import { useState } from 'react';
import { ArrowUpDown } from 'lucide-react';
import type { VendorAccountability } from '@/types/api';
import { getGhostRateColor, formatCategory } from '@/lib/utils';

interface VendorTableProps {
  vendors: VendorAccountability[];
}

type SortKey = 'vendor_name' | 'total_tickets' | 'ghost_rate_pct';

export function VendorTable({ vendors }: VendorTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>('ghost_rate_pct');
  const [sortDesc, setSortDesc] = useState(true);

  const sorted = [...vendors].sort((a, b) => {
    const av = a[sortKey];
    const bv = b[sortKey];
    if (typeof av === 'string' && typeof bv === 'string') {
      return sortDesc ? bv.localeCompare(av) : av.localeCompare(bv);
    }
    return sortDesc ? (bv as number) - (av as number) : (av as number) - (bv as number);
  });

  function toggleSort(key: SortKey) {
    if (sortKey === key) {
      setSortDesc(!sortDesc);
    } else {
      setSortKey(key);
      setSortDesc(true);
    }
  }

  function SortHeader({ label, col }: { label: string; col: SortKey }) {
    return (
      <th
        className="text-left px-4 py-3 font-medium cursor-pointer select-none"
        style={{ color: 'var(--text-secondary)' }}
        onClick={() => toggleSort(col)}
      >
        <span className="inline-flex items-center gap-1">
          {label}
          <ArrowUpDown size={12} style={{ opacity: sortKey === col ? 1 : 0.3 }} />
        </span>
      </th>
    );
  }

  return (
    <div className="rounded-xl border overflow-hidden" style={{ borderColor: 'var(--border)' }}>
      <table className="w-full text-sm">
        <thead>
          <tr style={{ backgroundColor: 'var(--bg-card)' }}>
            <SortHeader label="Vendor" col="vendor_name" />
            <SortHeader label="Total Tickets" col="total_tickets" />
            <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Ghost</th>
            <SortHeader label="Ghost Rate" col="ghost_rate_pct" />
            <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Categories</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((v) => (
            <tr key={v.vendor_id} className="border-t" style={{ borderColor: 'var(--border)' }}>
              <td className="px-4 py-3 font-medium" style={{ color: 'var(--text-primary)' }}>
                {v.vendor_name}
              </td>
              <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>
                {v.total_tickets}
              </td>
              <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>
                {v.ghost_count}
              </td>
              <td className="px-4 py-3">
                <div className="flex items-center gap-2">
                  {/* Ghost rate bar */}
                  <div className="w-20 h-2 rounded-full" style={{ backgroundColor: 'var(--border)' }}>
                    <div
                      className="h-2 rounded-full transition-all"
                      style={{
                        width: `${Math.min(v.ghost_rate_pct, 100)}%`,
                        backgroundColor: getGhostRateColor(v.ghost_rate_pct),
                      }}
                    />
                  </div>
                  <span className="text-sm font-semibold" style={{ color: getGhostRateColor(v.ghost_rate_pct) }}>
                    {v.ghost_rate_pct}%
                  </span>
                </div>
              </td>
              <td className="px-4 py-3">
                <div className="flex flex-wrap gap-1">
                  {v.categories.map((c) => (
                    <span
                      key={c.category}
                      className="px-2 py-0.5 rounded text-xs"
                      style={{ backgroundColor: 'var(--bg-card-hover)', color: 'var(--text-secondary)' }}
                    >
                      {formatCategory(c.category)} ({c.count})
                    </span>
                  ))}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
