import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X, CheckCircle, AlertTriangle, Download, Building2 } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { getHealthBadgeStyle, getReliabilityColor, getVendorRiskLevel, formatCurrency, formatCategory } from '@/lib/utils';
import { VendorGhostHeatmap } from './VendorGhostHeatmap';

interface VendorDeepDivePanelProps {
  vendorId: string;
  onClose: () => void;
}

export function VendorDeepDivePanel({ vendorId, onClose }: VendorDeepDivePanelProps) {
  const { scopeOrgId } = usePlatform();
  const [downloading, setDownloading] = useState(false);
  const { data, isLoading, isError } = useQuery({
    queryKey: ['vendor-deep-dive', vendorId, scopeOrgId],
    queryFn: () => api.getVendorDeepDive(vendorId, scopeOrgId),
  });

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-40"
        style={{ backgroundColor: 'rgba(0,0,0,0.5)', animation: 'fadeInBackdrop 0.2s ease-out both' }}
        onClick={onClose}
      />

      {/* Panel */}
      <div
        className="fixed top-0 right-0 h-full z-50 overflow-y-auto"
        style={{
          width: 'min(460px, 90vw)',
          backgroundColor: 'var(--bg-primary)',
          borderLeft: '1px solid var(--border)',
          animation: 'slideInRight 0.3s ease-out both',
        }}
      >
        {/* Header */}
        <div
          className="sticky top-0 z-10 flex items-center justify-between p-5 border-b"
          style={{ backgroundColor: 'var(--bg-primary)', borderColor: 'var(--border)' }}
        >
          <div className="flex items-center gap-3">
            <h2 className="text-lg font-bold" style={{ color: 'var(--text-primary)' }}>
              {data?.vendor_name ?? 'Vendor Details'}
            </h2>
            {data && (() => {
              const badge = getHealthBadgeStyle(data.vendor_health_badge);
              return (
                <span
                  className="px-2 py-0.5 rounded text-xs font-semibold"
                  style={{ color: badge.color, backgroundColor: badge.bgColor }}
                >
                  {badge.label}
                </span>
              );
            })()}
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={async () => {
                setDownloading(true);
                try {
                  const blob = await api.generateVendorReport(vendorId, scopeOrgId);
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement('a');
                  a.href = url;
                  a.download = `vendor_${vendorId.slice(0, 8)}_report.pdf`;
                  a.click();
                  URL.revokeObjectURL(url);
                } catch (err) {
                  console.error('Failed to generate vendor report:', err);
                } finally {
                  setDownloading(false);
                }
              }}
              disabled={downloading || !data}
              className="p-1.5 rounded-lg transition-colors"
              style={{ color: 'var(--accent)', opacity: downloading || !data ? 0.4 : 1 }}
              title="Download vendor performance report"
            >
              <Download size={18} className={downloading ? 'animate-pulse' : ''} />
            </button>
            <button
              onClick={onClose}
              className="p-1 rounded-lg"
              style={{ color: 'var(--text-muted)' }}
            >
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="p-5 space-y-6">
          {isLoading && (
            <div className="space-y-4">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-20 rounded-lg" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
              ))}
            </div>
          )}

          {isError && (
            <div className="rounded-lg p-4 text-center" style={{ backgroundColor: 'var(--bg-card)', color: 'var(--danger)' }}>
              Failed to load vendor details.
            </div>
          )}

          {data && (
            <>
              {/* Key Metrics */}
              <div className="grid grid-cols-3 gap-3">
                <div className="rounded-lg p-4" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
                  <div className="text-xs font-medium mb-1" style={{ color: 'var(--text-muted)' }}>Reliability</div>
                  <div className="text-2xl font-bold" style={{ color: getReliabilityColor(data.reliability_index) }}>
                    {data.reliability_index != null ? data.reliability_index : '\u2014'}
                  </div>
                  <div className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>index (0-100)</div>
                </div>
                <div className="rounded-lg p-4" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
                  <div className="text-xs font-medium mb-1" style={{ color: 'var(--text-muted)' }}>Avg Recurrence</div>
                  <div className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
                    {data.avg_recurrence_gap_days != null ? `${data.avg_recurrence_gap_days}d` : '\u2014'}
                  </div>
                  <div className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>days between ghosts</div>
                </div>
                <div className="rounded-lg p-4" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
                  <div className="text-xs font-medium mb-1" style={{ color: 'var(--text-muted)' }}>Est. Ghost Cost</div>
                  <div className="text-2xl font-bold" style={{ color: data.estimated_ghost_cost != null ? 'var(--danger)' : 'var(--text-primary)' }}>
                    {formatCurrency(data.estimated_ghost_cost)}
                  </div>
                  <div className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>from inspections</div>
                </div>
              </div>

              {/* Stats Row */}
              <div className="flex items-center gap-4 text-sm" style={{ color: 'var(--text-secondary)' }}>
                <span>{data.total_tickets} tickets</span>
                <span>{data.ghost_count} ghost ({data.ghost_rate_pct}%)</span>
              </div>

              {/* Category Benchmarks */}
              {data.category_benchmarks && data.category_benchmarks.length > 0 && (
                <div>
                  <h3 className="text-sm font-medium mb-2" style={{ color: 'var(--text-secondary)' }}>Category Benchmarks</h3>
                  <div className="space-y-2">
                    {data.category_benchmarks.map((bm) => {
                      const delta = bm.vendor_ghost_rate_pct - bm.category_avg_ghost_rate_pct;
                      const isAbove = delta > 0;
                      const barMax = Math.max(bm.vendor_ghost_rate_pct, bm.category_avg_ghost_rate_pct, 1);
                      return (
                        <div key={bm.category} className="rounded-lg p-3" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-xs font-medium" style={{ color: 'var(--text-primary)' }}>
                              {formatCategory(bm.category)}
                            </span>
                            <span className="text-xs font-semibold" style={{ color: isAbove ? '#FF3B30' : '#00C853' }}>
                              {isAbove ? '+' : ''}{delta.toFixed(1)}%
                            </span>
                          </div>
                          {/* Vendor rate bar */}
                          <div className="flex items-center gap-2 mb-1">
                            <span className="text-xs w-12" style={{ color: 'var(--text-muted)' }}>Vendor</span>
                            <div className="flex-1 h-1.5 rounded-full" style={{ backgroundColor: 'var(--border)' }}>
                              <div
                                className="h-1.5 rounded-full"
                                style={{
                                  width: `${(bm.vendor_ghost_rate_pct / barMax) * 100}%`,
                                  backgroundColor: isAbove ? '#FF3B30' : '#00C853',
                                }}
                              />
                            </div>
                            <span className="text-xs w-10 text-right" style={{ color: 'var(--text-secondary)' }}>
                              {bm.vendor_ghost_rate_pct}%
                            </span>
                          </div>
                          {/* Category avg bar */}
                          <div className="flex items-center gap-2">
                            <span className="text-xs w-12" style={{ color: 'var(--text-muted)' }}>Avg</span>
                            <div className="flex-1 h-1.5 rounded-full" style={{ backgroundColor: 'var(--border)' }}>
                              <div
                                className="h-1.5 rounded-full"
                                style={{
                                  width: `${(bm.category_avg_ghost_rate_pct / barMax) * 100}%`,
                                  backgroundColor: 'var(--text-muted)',
                                  opacity: 0.5,
                                }}
                              />
                            </div>
                            <span className="text-xs w-10 text-right" style={{ color: 'var(--text-muted)' }}>
                              {bm.category_avg_ghost_rate_pct}%
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Category Strengths */}
              <div>
                <h3 className="text-sm font-medium mb-2" style={{ color: 'var(--text-secondary)' }}>Category Strengths</h3>
                {data.category_strengths.length > 0 ? (
                  <div className="flex flex-wrap gap-2">
                    {data.category_strengths.map((s) => (
                      <span
                        key={s.category}
                        className="inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium"
                        style={{ backgroundColor: 'rgba(0,200,83,0.15)', color: '#00C853' }}
                      >
                        <CheckCircle size={12} />
                        {formatCategory(s.category)} ({s.count})
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs" style={{ color: 'var(--text-muted)' }}>No clean categories</p>
                )}
              </div>

              {/* Ghost Distribution Heatmap */}
              {data.ghost_buildings && data.ghost_buildings.length > 0 && (
                <div>
                  <h3 className="text-sm font-medium mb-2 flex items-center gap-1.5" style={{ color: 'var(--text-secondary)' }}>
                    <Building2 size={14} />
                    Ghost Distribution
                  </h3>
                  <div className="space-y-3">
                    {data.ghost_buildings.map((gb) => (
                      <VendorGhostHeatmap key={gb.building_id} building={gb} />
                    ))}
                  </div>
                </div>
              )}

              {/* Alternative Vendors */}
              <div>
                <h3 className="text-sm font-medium mb-2" style={{ color: 'var(--text-secondary)' }}>Alternative Vendors</h3>
                {data.alternative_vendors.length > 0 ? (
                  <div className="space-y-2">
                    {data.alternative_vendors.map((av) => {
                      const risk = getVendorRiskLevel(av.ghost_rate_pct);
                      return (
                        <div
                          key={av.vendor_id}
                          className="rounded-lg p-3"
                          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
                        >
                          <div className="flex items-center justify-between mb-1">
                            <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{av.vendor_name}</span>
                            <span className="text-xs font-semibold" style={{ color: risk.color }}>{av.ghost_rate_pct}%</span>
                          </div>
                          {/* Ghost rate bar */}
                          <div className="w-full h-1.5 rounded-full mb-2" style={{ backgroundColor: 'var(--border)' }}>
                            <div
                              className="h-1.5 rounded-full"
                              style={{ width: `${Math.min(av.ghost_rate_pct, 100)}%`, backgroundColor: risk.color }}
                            />
                          </div>
                          <div className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-muted)' }}>
                            <span>{av.total_tickets_in_categories} tickets</span>
                            <span>in {av.shared_categories.map(formatCategory).join(', ')}</span>
                          </div>
                          {/* Savings + shared buildings */}
                          <div className="flex items-center gap-2 mt-1.5">
                            {av.estimated_annual_savings != null && av.estimated_annual_savings > 0 && (
                              <span
                                className="px-1.5 py-0.5 rounded text-xs font-semibold"
                                style={{ backgroundColor: 'rgba(0,200,83,0.15)', color: '#00C853' }}
                              >
                                ~{formatCurrency(av.estimated_annual_savings)}/yr savings
                              </span>
                            )}
                            {av.shared_building_count > 0 && (
                              <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                                {av.shared_building_count} shared building{av.shared_building_count !== 1 ? 's' : ''}
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="flex items-center gap-2 text-xs rounded-lg p-3" style={{ backgroundColor: 'var(--bg-card)', color: 'var(--text-muted)' }}>
                    <AlertTriangle size={14} />
                    No alternative vendors found in same categories
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}
