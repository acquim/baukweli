import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { X, CheckCircle, AlertTriangle, Download, Building2, ShieldAlert, Scale, Loader2, ThumbsUp, ThumbsDown } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { getHealthBadgeStyle, getReliabilityColor, getVendorRiskLevel, getVendorStatusStyle, formatCurrency, formatCategory, formatTimeAgo } from '@/lib/utils';
import { VendorGhostHeatmap } from './VendorGhostHeatmap';
import type { VendorAppealResponse } from '@/types/api';

interface VendorDeepDivePanelProps {
  vendorId: string;
  onClose: () => void;
}

export function VendorDeepDivePanel({ vendorId, onClose }: VendorDeepDivePanelProps) {
  const { scopeOrgId, isPlatformUser, profile } = usePlatform();
  const queryClient = useQueryClient();
  const [downloading, setDownloading] = useState(false);
  const [govAction, setGovAction] = useState<'probation' | 'blocked' | 'active' | null>(null);
  const [govReason, setGovReason] = useState('');
  const [blockedCats, setBlockedCats] = useState<string[]>([]);

  const isAdmin = profile?.role === 'admin';
  const canGovern = isAdmin && !isPlatformUser;

  const statusMutation = useMutation({
    mutationFn: (params: { status: string; reason?: string; blocked_categories?: string[] }) =>
      api.updateVendorStatus(vendorId, params, scopeOrgId),
    onSuccess: () => {
      setGovAction(null);
      setGovReason('');
      setBlockedCats([]);
      queryClient.invalidateQueries({ queryKey: ['vendor-deep-dive', vendorId] });
      queryClient.invalidateQueries({ queryKey: ['vendor-accountability'] });
      queryClient.invalidateQueries({ queryKey: ['vendor-sentinel'] });
    },
  });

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
              {/* Governance Status */}
              <div
                className="rounded-lg p-4"
                style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
              >
                <div className="flex items-center gap-2 mb-3">
                  <ShieldAlert size={16} style={{ color: 'var(--text-secondary)' }} />
                  <h3 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Governance</h3>
                </div>

                {/* Current status */}
                <div className="flex items-center gap-2 mb-2">
                  {(() => {
                    const st = getVendorStatusStyle(data.vendor_status);
                    return (
                      <span
                        className="px-2 py-0.5 rounded text-xs font-semibold"
                        style={{ color: st.color, backgroundColor: st.bgColor }}
                      >
                        {st.label}
                      </span>
                    );
                  })()}
                  {data.blocked_categories && data.blocked_categories.length > 0 && (
                    <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                      ({data.blocked_categories.map(formatCategory).join(', ')})
                    </span>
                  )}
                </div>
                {data.status_reason && (
                  <p className="text-xs mb-1" style={{ color: 'var(--text-secondary)' }}>
                    Reason: {data.status_reason}
                  </p>
                )}
                {data.status_changed_at && (
                  <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                    Changed {formatTimeAgo(data.status_changed_at)}
                    {data.status_changed_by_email && ` by ${data.status_changed_by_email}`}
                  </p>
                )}

                {/* Action buttons (admin only, not platform user) */}
                {canGovern && !govAction && (
                  <div className="flex flex-wrap gap-2 mt-3">
                    {data.vendor_status === 'active' && (
                      <>
                        <button
                          onClick={() => setGovAction('probation')}
                          className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                          style={{ color: '#FFAB00', border: '1px solid rgba(255,171,0,0.3)' }}
                        >
                          Put on Probation
                        </button>
                        <button
                          onClick={() => { setGovAction('blocked'); setBlockedCats(data.categories.map(c => c.category)); }}
                          className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                          style={{ color: '#FF3B30', border: '1px solid rgba(255,59,48,0.3)' }}
                        >
                          Block Vendor
                        </button>
                      </>
                    )}
                    {data.vendor_status === 'probation' && (
                      <>
                        <button
                          onClick={() => { setGovAction('blocked'); setBlockedCats(data.categories.map(c => c.category)); }}
                          className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                          style={{ color: '#FF3B30', border: '1px solid rgba(255,59,48,0.3)' }}
                        >
                          Block Vendor
                        </button>
                        <button
                          onClick={() => setGovAction('active')}
                          className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                          style={{ color: '#00C853', border: '1px solid rgba(0,200,83,0.3)' }}
                        >
                          Restore to Active
                        </button>
                      </>
                    )}
                    {data.vendor_status === 'blocked' && (
                      <button
                        onClick={() => setGovAction('active')}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                        style={{ color: '#00C853', border: '1px solid rgba(0,200,83,0.3)' }}
                      >
                        Restore to Active
                      </button>
                    )}
                  </div>
                )}

                {/* Inline action form */}
                {canGovern && govAction && (
                  <div className="mt-3 rounded-lg p-3 space-y-3" style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)' }}>
                    <p className="text-xs font-semibold" style={{ color: 'var(--text-primary)' }}>
                      {govAction === 'probation' && 'Put on Probation'}
                      {govAction === 'blocked' && 'Block Vendor'}
                      {govAction === 'active' && 'Restore to Active'}
                    </p>

                    {/* Category selection for block action */}
                    {govAction === 'blocked' && data.categories.length > 0 && (
                      <div>
                        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Block for categories:</label>
                        <div className="flex flex-wrap gap-2 mt-1">
                          {data.categories.map((c) => {
                            const checked = blockedCats.includes(c.category);
                            return (
                              <label
                                key={c.category}
                                className="inline-flex items-center gap-1.5 px-2 py-1 rounded text-xs cursor-pointer"
                                style={{
                                  backgroundColor: checked ? 'rgba(255,59,48,0.15)' : 'var(--bg-card)',
                                  color: checked ? '#FF3B30' : 'var(--text-secondary)',
                                  border: `1px solid ${checked ? 'rgba(255,59,48,0.3)' : 'var(--border)'}`,
                                }}
                              >
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  onChange={() => {
                                    setBlockedCats((prev) =>
                                      checked ? prev.filter((x) => x !== c.category) : [...prev, c.category]
                                    );
                                  }}
                                  className="sr-only"
                                />
                                {formatCategory(c.category)}
                              </label>
                            );
                          })}
                        </div>
                      </div>
                    )}

                    {/* Reason textarea */}
                    {govAction !== 'active' && (
                      <div>
                        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Reason</label>
                        <textarea
                          value={govReason}
                          onChange={(e) => setGovReason(e.target.value)}
                          rows={2}
                          placeholder="Why is this vendor being changed?"
                          className="mt-1 block w-full px-3 py-2 rounded-lg text-sm resize-none"
                          style={{
                            backgroundColor: 'var(--bg-card)',
                            border: '1px solid var(--border)',
                            color: 'var(--text-primary)',
                          }}
                        />
                      </div>
                    )}

                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => {
                          statusMutation.mutate({
                            status: govAction,
                            reason: govReason || undefined,
                            blocked_categories: govAction === 'blocked' && blockedCats.length > 0 ? blockedCats : undefined,
                          });
                        }}
                        disabled={statusMutation.isPending}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                        style={{
                          backgroundColor: govAction === 'active' ? '#00C853' : govAction === 'probation' ? '#FFAB00' : '#FF3B30',
                          color: '#fff',
                          opacity: statusMutation.isPending ? 0.6 : 1,
                        }}
                      >
                        {statusMutation.isPending ? 'Saving...' : 'Confirm'}
                      </button>
                      <button
                        onClick={() => { setGovAction(null); setGovReason(''); setBlockedCats([]); }}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                        style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
                      >
                        Cancel
                      </button>
                      {statusMutation.isError && (
                        <span className="text-xs" style={{ color: '#FF3B30' }}>Failed to update</span>
                      )}
                    </div>
                  </div>
                )}
              </div>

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

              {/* Appeals Section */}
              {(data.vendor_status === 'probation' || data.vendor_status === 'blocked') && (
                <AppealSection vendorId={vendorId} canGovern={canGovern} isAdmin={isAdmin} scopeOrgId={scopeOrgId} />
              )}
            </>
          )}
        </div>
      </div>
    </>
  );
}

/* ------------------------------------------------------------------ */
/*  Appeal Section (nested)                                            */
/* ------------------------------------------------------------------ */

function AppealSection({ vendorId, canGovern, isAdmin, scopeOrgId }: { vendorId: string; canGovern: boolean; isAdmin: boolean; scopeOrgId?: string | null }) {
  const queryClient = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [reason, setReason] = useState('');
  const [reviewNotes, setReviewNotes] = useState('');

  const { data: appealsData } = useQuery({
    queryKey: ['vendor-appeals', vendorId, scopeOrgId],
    queryFn: () => api.getVendorAppeals(vendorId, scopeOrgId),
  });

  const createMutation = useMutation({
    mutationFn: () => api.createVendorAppeal(vendorId, { reason }),
    onSuccess: () => {
      setShowForm(false);
      setReason('');
      queryClient.invalidateQueries({ queryKey: ['vendor-appeals', vendorId] });
    },
  });

  const reviewMutation = useMutation({
    mutationFn: ({ appealId, decision }: { appealId: string; decision: 'approved' | 'rejected' }) =>
      api.reviewVendorAppeal(appealId, { decision, notes: reviewNotes || undefined }),
    onSuccess: () => {
      setReviewNotes('');
      queryClient.invalidateQueries({ queryKey: ['vendor-appeals', vendorId] });
      queryClient.invalidateQueries({ queryKey: ['vendor-deep-dive', vendorId] });
      queryClient.invalidateQueries({ queryKey: ['vendor-accountability'] });
    },
  });

  const appeals = appealsData?.appeals ?? [];
  const statusBadge = (s: string) => {
    const styles: Record<string, { bg: string; color: string }> = {
      pending: { bg: 'rgba(255, 171, 0, 0.15)', color: '#FFAB00' },
      approved: { bg: 'rgba(0, 200, 83, 0.15)', color: '#00C853' },
      rejected: { bg: 'rgba(255, 59, 48, 0.15)', color: '#FF3B30' },
    };
    const st = styles[s] ?? styles.pending;
    return (
      <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase" style={{ backgroundColor: st.bg, color: st.color }}>
        {s}
      </span>
    );
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
          <Scale size={14} />
          Appeals
        </h3>
        {canGovern && !showForm && (
          <button
            onClick={() => setShowForm(true)}
            className="text-xs px-3 py-1 rounded-lg cursor-pointer"
            style={{ backgroundColor: 'rgba(0, 242, 255, 0.1)', color: 'var(--accent)' }}
          >
            File Appeal
          </button>
        )}
      </div>

      {/* File appeal form */}
      {showForm && (
        <div className="space-y-2 p-3 rounded-lg border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-main)' }}>
          <textarea
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Describe the grounds for this appeal..."
            rows={3}
            className="w-full rounded-lg border px-3 py-2 text-sm resize-none"
            style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)', color: 'var(--text-primary)' }}
          />
          <div className="flex gap-2">
            <button
              onClick={() => createMutation.mutate()}
              disabled={!reason.trim() || createMutation.isPending}
              className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer disabled:opacity-40"
              style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
            >
              {createMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : 'Submit'}
            </button>
            <button
              onClick={() => { setShowForm(false); setReason(''); }}
              className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer border"
              style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* Appeal list */}
      {appeals.length === 0 ? (
        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>No appeals filed yet</p>
      ) : (
        <div className="space-y-2">
          {appeals.map((a: VendorAppealResponse) => (
            <div key={a.id} className="p-3 rounded-lg border space-y-2" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-main)' }}>
              <div className="flex items-center justify-between">
                {statusBadge(a.status)}
                <span className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                  {new Date(a.created_at).toLocaleDateString()}
                </span>
              </div>
              <p className="text-xs" style={{ color: 'var(--text-primary)' }}>{a.appeal_reason}</p>
              {a.reviewer_notes && (
                <p className="text-xs italic" style={{ color: 'var(--text-muted)' }}>
                  Reviewer: {a.reviewer_notes}
                </p>
              )}
              {a.reviewer_email && (
                <p className="text-[10px]" style={{ color: 'var(--text-muted)' }}>
                  Reviewed by {a.reviewer_email}{a.reviewed_at ? ` on ${new Date(a.reviewed_at).toLocaleDateString()}` : ''}
                </p>
              )}

              {/* Admin review actions for pending appeals */}
              {a.status === 'pending' && isAdmin && canGovern && (
                <div className="space-y-2 pt-2 border-t" style={{ borderColor: 'var(--border)' }}>
                  <input
                    type="text"
                    placeholder="Review notes (optional)"
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                    className="w-full rounded-lg border px-2 py-1.5 text-xs"
                    style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)', color: 'var(--text-primary)' }}
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() => reviewMutation.mutate({ appealId: a.id, decision: 'approved' })}
                      disabled={reviewMutation.isPending}
                      className="flex items-center gap-1 px-2 py-1 rounded text-xs font-medium cursor-pointer disabled:opacity-40"
                      style={{ backgroundColor: 'rgba(0, 200, 83, 0.15)', color: '#00C853' }}
                    >
                      <ThumbsUp size={11} /> Approve
                    </button>
                    <button
                      onClick={() => reviewMutation.mutate({ appealId: a.id, decision: 'rejected' })}
                      disabled={reviewMutation.isPending}
                      className="flex items-center gap-1 px-2 py-1 rounded text-xs font-medium cursor-pointer disabled:opacity-40"
                      style={{ backgroundColor: 'rgba(255, 59, 48, 0.15)', color: '#FF3B30' }}
                    >
                      <ThumbsDown size={11} /> Reject
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
