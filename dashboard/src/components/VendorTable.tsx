import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpDown } from 'lucide-react';
import type { VendorAccountability } from '@/types/api';
import { getGhostRateColor, getVendorRiskLevel, formatCategory, formatCurrency } from '@/lib/utils';

interface VendorTableProps {
  vendors: VendorAccountability[];
  onVendorClick: (vendorId: string) => void;
}

type SortKey = 'vendor_name' | 'total_tickets' | 'ghost_rate_pct';

export function VendorTable({ vendors, onVendorClick }: VendorTableProps) {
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
    <div className="rounded-xl border overflow-x-auto" style={{ borderColor: 'var(--border)' }}>
      <table className="w-full text-sm min-w-[700px]">
        <thead>
          <tr style={{ backgroundColor: 'var(--bg-card)' }}>
            <SortHeader label="Vendor" col="vendor_name" />
            <SortHeader label="Total Tickets" col="total_tickets" />
            <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Ghost</th>
            <SortHeader label="Ghost Rate" col="ghost_rate_pct" />
            <th className="text-right px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Est. Leakage</th>
            <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Categories</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((v) => {
            const risk = getVendorRiskLevel(v.ghost_rate_pct);
            return (
              <tr
                key={v.vendor_id}
                className="border-t cursor-pointer"
                style={{ borderColor: 'var(--border)' }}
                onClick={() => onVendorClick(v.vendor_id)}
                onMouseEnter={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = 'var(--bg-card-hover)'; }}
                onMouseLeave={(e) => { (e.currentTarget as HTMLElement).style.backgroundColor = ''; }}
              >
                <td className="px-4 py-3 font-medium" style={{ color: 'var(--text-primary)' }}>
                  <span className="inline-flex items-center gap-2">
                    {v.vendor_name}
                    <span
                      className="px-1.5 py-0.5 rounded text-xs font-semibold"
                      style={{ color: risk.color, backgroundColor: risk.bgColor }}
                      data-testid="risk-badge"
                    >
                      {risk.label}
                    </span>
                  </span>
                </td>
                <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>
                  {v.total_tickets}
                </td>
                <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>
                  <Link
                    to={`/liability?vendor_id=${v.vendor_id}`}
                    className="underline"
                    style={{ color: 'var(--accent)' }}
                    onClick={(e) => e.stopPropagation()}
                  >
                    {v.ghost_count}
                  </Link>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2">
                    {/* Ghost rate bar */}
                    <div className="w-20 h-2 rounded-full" style={{ backgroundColor: 'var(--border)' }}>
                      <div
                        className="h-2 rounded-full transition-all duration-500"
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
                <td className="px-4 py-3 text-right font-mono text-sm" style={{ color: 'var(--text-secondary)' }}>
                  {formatCurrency(v.estimated_ghost_cost)}
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    {v.categories.map((c) => (
                      <span
                        key={c.category}
                        className="px-2 py-1 rounded text-xs"
                        style={{ backgroundColor: 'var(--bg-card-hover)', color: 'var(--text-secondary)' }}
                      >
                        {formatCategory(c.category)} ({c.count})
                      </span>
                    ))}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
