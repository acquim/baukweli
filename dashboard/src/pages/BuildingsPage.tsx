import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Building2, Pencil, Check, X, TrendingUp, TrendingDown, Minus, ShieldCheck } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { ErrorFallback } from '@/components/ErrorFallback';
import { EmptyState } from '@/components/EmptyState';
import { TableSkeleton } from '@/components/Skeleton';
import { getRiskColor } from '@/lib/utils';
import type { BuildingListItem } from '@/types/api';

function BuildingsSkeleton() {
  return (
    <div className="space-y-6">
      <div>
        <div className="h-7 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-4 w-72 rounded mt-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
      <TableSkeleton rows={5} cols={5} />
    </div>
  );
}

export function BuildingsPage() {
  const queryClient = useQueryClient();
  const [editingId, setEditingId] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const { scopeOrgId, isPlatformUser } = usePlatform();

  const buildingsQ = useQuery({
    queryKey: ['buildings', scopeOrgId],
    queryFn: () => api.getBuildings(scopeOrgId),
  });

  const riskQ = useQuery({
    queryKey: ['risk-prediction', scopeOrgId],
    queryFn: () => api.getRiskPrediction(scopeOrgId),
  });

  const caretakersQ = useQuery({
    queryKey: ['caretakers', scopeOrgId],
    queryFn: () => api.getCaretakers(scopeOrgId),
  });

  const warrantyQ = useQuery({
    queryKey: ['warranty-certificates', scopeOrgId],
    queryFn: () => api.getWarrantyCertificates({ status: 'active', scopeOrgId }),
  });

  const saveMutation = useMutation({
    mutationFn: ({ buildingId, userIds }: { buildingId: string; userIds: string[] }) =>
      api.setBuildingCaretakers(buildingId, userIds),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['buildings'] });
      setEditingId(null);
    },
  });

  function startEditing(building: BuildingListItem) {
    setEditingId(building.id);
    setSelectedIds(building.assigned_caretakers.map(c => c.id));
  }

  function toggleCaretaker(id: string) {
    setSelectedIds(prev =>
      prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]
    );
  }

  function handleSave() {
    if (editingId) {
      saveMutation.mutate({ buildingId: editingId, userIds: selectedIds });
    }
  }

  function handleCancel() {
    setEditingId(null);
    setSelectedIds([]);
  }

  if (buildingsQ.isLoading) {
    return <BuildingsSkeleton />;
  }

  if (buildingsQ.isError) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Buildings</h1>
        </div>
        <ErrorFallback
          message="Could not load buildings. Please check your connection and try again."
          onRetry={() => buildingsQ.refetch()}
        />
      </div>
    );
  }

  const buildings = buildingsQ.data?.items ?? [];
  const caretakers = caretakersQ.data?.caretakers ?? [];

  // Build trajectory map from risk prediction data
  const trajectoryMap = new Map<string, 'rising' | 'stable' | 'declining'>();
  if (riskQ.data) {
    for (const b of riskQ.data.buildings) {
      trajectoryMap.set(b.building_id, b.trajectory);
    }
  }

  // Build warranty map
  const warrantyMap = new Map<string, { certificate_number: string; expires_at: string }>();
  if (warrantyQ.data) {
    for (const c of warrantyQ.data.certificates) {
      warrantyMap.set(c.building_id, { certificate_number: c.certificate_number, expires_at: c.expires_at });
    }
  }

  if (buildings.length === 0) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Buildings</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            Manage properties and caretaker assignments
          </p>
        </div>
        <EmptyState
          icon={Building2}
          title="No buildings found"
          description="Buildings will appear here once they are imported from your ERP system."
        />
      </div>
    );
  }

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Buildings</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Manage properties and caretaker assignments
        </p>
      </div>

      <div
        className="rounded-xl border overflow-hidden"
        style={{ borderColor: 'var(--border)', animation: 'fadeIn 0.5s ease-out 0.1s both' }}
      >
        <table className="w-full text-sm">
          <thead>
            <tr style={{ backgroundColor: 'var(--bg-card)' }}>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Address</th>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>ERP ID</th>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Risk Score</th>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Trend</th>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Warranty</th>
              <th className="text-left px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Caretakers</th>
              {!isPlatformUser && <th className="text-right px-4 py-3 font-medium" style={{ color: 'var(--text-secondary)' }}>Actions</th>}
            </tr>
          </thead>
          <tbody>
            {buildings.map(b => (
              <tr
                key={b.id}
                className="border-t"
                style={{
                  borderColor: 'var(--border)',
                  backgroundColor: editingId === b.id ? 'var(--bg-card-hover)' : undefined,
                }}
              >
                <td className="px-4 py-3" style={{ color: 'var(--text-primary)' }}>
                  <span className="font-medium">{b.address}</span>
                </td>
                <td className="px-4 py-3" style={{ color: 'var(--text-muted)' }}>
                  {b.erp_id}
                </td>
                <td className="px-4 py-3">
                  <span
                    className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold"
                    style={{
                      color: getRiskColor(b.risk_score),
                      backgroundColor: `${getRiskColor(b.risk_score)}20`,
                    }}
                  >
                    {b.risk_score.toFixed(0)}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {(() => {
                    const traj = trajectoryMap.get(b.id);
                    if (!traj) return <span style={{ color: 'var(--text-muted)' }}><Minus size={14} /></span>;
                    const Icon = traj === 'rising' ? TrendingUp : traj === 'declining' ? TrendingDown : Minus;
                    const color = traj === 'rising' ? '#FF3B30' : traj === 'declining' ? '#00C853' : 'var(--text-muted)';
                    return <Icon size={14} style={{ color }} />;
                  })()}
                </td>
                <td className="px-4 py-3">
                  {(() => {
                    const w = warrantyMap.get(b.id);
                    if (!w) return <span className="text-xs" style={{ color: 'var(--text-muted)' }}>--</span>;
                    const exp = new Date(w.expires_at);
                    return (
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold"
                        style={{ color: '#00C853', backgroundColor: '#00C85318' }}
                        title={`${w.certificate_number} — Expires ${exp.toLocaleDateString()}`}
                      >
                        <ShieldCheck size={12} />
                        Certified
                      </span>
                    );
                  })()}
                </td>
                <td className="px-4 py-3">
                  {editingId === b.id ? (
                    <div className="flex flex-wrap gap-1.5 p-2 rounded-lg border" style={{ borderColor: 'var(--accent)', backgroundColor: 'var(--bg-card)' }}>
                      {caretakersQ.isLoading ? (
                        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>Loading caretakers...</span>
                      ) : caretakersQ.isError ? (
                        <span className="text-xs" style={{ color: 'var(--danger, #FF3B30)' }}>Failed to load caretakers</span>
                      ) : caretakers.length === 0 ? (
                        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>No caretakers in your org</span>
                      ) : (
                        caretakers.map(ct => {
                          const selected = selectedIds.includes(ct.id);
                          return (
                            <button
                              key={ct.id}
                              type="button"
                              onClick={() => toggleCaretaker(ct.id)}
                              className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium cursor-pointer transition-colors"
                              style={{
                                backgroundColor: selected ? 'var(--accent)' : 'var(--bg-card-hover)',
                                color: selected ? '#fff' : 'var(--text-secondary)',
                                border: `1px solid ${selected ? 'var(--accent)' : 'var(--border)'}`,
                              }}
                            >
                              {selected && <Check size={12} />}
                              {ct.name}
                            </button>
                          );
                        })
                      )}
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-1">
                      {b.assigned_caretakers.length > 0 ? (
                        b.assigned_caretakers.map(ct => (
                          <span
                            key={ct.id}
                            className="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium"
                            style={{ backgroundColor: 'var(--bg-card-hover)', color: 'var(--text-secondary)' }}
                          >
                            {ct.name}
                          </span>
                        ))
                      ) : (
                        <span className="text-xs" style={{ color: 'var(--text-muted)' }}>None</span>
                      )}
                    </div>
                  )}
                </td>
                {!isPlatformUser && (
                <td className="px-4 py-3 text-right">
                  {editingId === b.id ? (
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={handleSave}
                        disabled={saveMutation.isPending}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
                        style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
                      >
                        {saveMutation.isPending ? (
                          <div className="animate-spin rounded-full h-3 w-3 border border-t-transparent" style={{ borderColor: '#fff', borderTopColor: 'transparent' }} />
                        ) : (
                          <Check size={14} />
                        )}
                        Save
                      </button>
                      <button
                        onClick={handleCancel}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
                        style={{ backgroundColor: 'var(--bg-card-hover)', color: 'var(--text-secondary)' }}
                      >
                        <X size={14} />
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      onClick={() => startEditing(b)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
                      style={{ color: 'var(--text-secondary)' }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.backgroundColor = 'var(--bg-card-hover)';
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.backgroundColor = 'transparent';
                      }}
                    >
                      <Pencil size={14} />
                      Edit
                    </button>
                  )}
                </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
