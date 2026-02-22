import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpDown, TrendingUp, TrendingDown, Minus } from 'lucide-react';
import type { VendorAccountability } from '@/types/api';
import { getGhostRateColor, getHealthBadgeStyle, getReliabilityColor, getVendorStatusStyle, formatCategory, formatCurrency } from '@/lib/utils';

function ConfidenceBadge({ total }: { total: number }) {
  if (total >= 30) return null;
  const isLow = total < 10;
  return (
    <span
      className="px-1.5 py-0.5 rounded text-xs"
      style={{
        color: isLow ? 'var(--text-muted)' : 'var(--text-secondary)',
        backgroundColor: isLow ? 'rgba(255,255,255,0.06)' : 'rgba(255,255,255,0.08)',
        opacity: isLow ? 0.6 : 0.8,
      }}
      title={`Based on ${total} ticket${total !== 1 ? 's' : ''} — ${isLow ? 'low' : 'moderate'} confidence`}
    >
      n={total}
    </span>
  );
}

function TrendArrow({ trend }: { trend: 'improving' | 'worsening' | 'stable' | null }) {
  if (!trend) return null;
  if (trend === 'improving') {
    return (
      <span title="Ghost rate improving (last 3 months vs prior)" style={{ color: '#00C853' }}>
        <TrendingDown size={14} />
      </span>
    );
  }
  if (trend === 'worsening') {
    return (
      <span title="Ghost rate worsening (last 3 months vs prior)" style={{ color: '#FF3B30' }}>
        <TrendingUp size={14} />
      </span>
    );
  }
  return (
    <span title="Ghost rate stable (last 3 months vs prior)" style={{ color: 'var(--text-muted)' }}>
      <Minus size={14} />
    </span>
  );
}

interface VendorTableProps {
  vendors: VendorAccountability[];
  onVendorClick: (vendorId: string) => void;
}

type SortKey = 'vendor_name' | 'total_tickets' | 'ghost_rate_pct' | 'reliability_index' | 'vendor_status';

const STATUS_SORT_ORDER: Record<string, number> = { active: 0, probation: 1, blocked: 2 };

export function VendorTable({ vendors, onVendorClick }: VendorTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>('ghost_rate_pct');
  const [sortDesc, setSortDesc] = useState(true);

  const sorted = [...vendors].sort((a, b) => {
    if (sortKey === 'vendor_status') {
      const av = STATUS_SORT_ORDER[a.vendor_status] ?? 0;
      const bv = STATUS_SORT_ORDER[b.vendor_status] ?? 0;
      return sortDesc ? bv - av : av - bv;
    }
    const av = a[sortKey];
    const bv = b[sortKey];
    if (typeof av === 'string' && typeof bv === 'string') {
      return sortDesc ? bv.localeCompare(av) : av.localeCompare(bv);
    }
    const numA = (av as number) ?? -1;
    const numB = (bv as number) ?? -1;
    return sortDesc ? numB - numA : numA - numB;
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
            <SortHeader label="Status" col="vendor_status" />
            <SortHeader label="Reliability" col="reliability_index" />
            <SortHeader label="Total Tickets" col="total_tickets" />
            <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Ghost</th>
            <SortHeader label="Ghost Rate" col="ghost_rate_pct" />
            <th className="text-right px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Est. Leakage</th>
            <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Categories</th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((v) => {
            const badge = getHealthBadgeStyle(v.vendor_health_badge);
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
                      style={{ color: badge.color, backgroundColor: badge.bgColor }}
                      data-testid="risk-badge"
                    >
                      {badge.label}
                    </span>
                  </span>
                </td>
                <td className="px-4 py-3">
                  {(() => {
                    const status = getVendorStatusStyle(v.vendor_status);
                    return (
                      <div>
                        <span
                          className="px-2 py-0.5 rounded text-xs font-semibold"
                          style={{ color: status.color, backgroundColor: status.bgColor }}
                        >
                          {status.label}
                        </span>
                        {v.vendor_status === 'blocked' && v.blocked_categories && v.blocked_categories.length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-1">
                            {v.blocked_categories.map((cat) => (
                              <span
                                key={cat}
                                className="px-1.5 py-0.5 rounded text-[10px]"
                                style={{ backgroundColor: 'rgba(255,59,48,0.1)', color: '#FF3B30' }}
                              >
                                {formatCategory(cat)}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })()}
                </td>
                <td className="px-4 py-3">
                  <span
                    className="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold"
                    style={{ color: getReliabilityColor(v.reliability_index), backgroundColor: 'rgba(255,255,255,0.06)' }}
                    title={`Reliability Index: ${v.reliability_index ?? '--'}/100`}
                  >
                    {v.reliability_index != null ? v.reliability_index : '--'}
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
                    <TrendArrow trend={v.ghost_rate_trend} />
                    <ConfidenceBadge total={v.total_tickets} />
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
