import { useState, useEffect } from 'react';
import { Wrench, ShieldCheck, Mail, Loader2, AlertTriangle, UserCheck } from 'lucide-react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { VendorInfo, EvidenceReadiness, Vendor } from '@/types/api';
import { getVendorStatusStyle } from '@/lib/utils';

interface ActionSidebarProps {
  ticketId: string;
  status: string;
  vendor: VendorInfo | null;
  category: string;
  evidenceReadiness: EvidenceReadiness;
  readOnly?: boolean;
  scopeOrgId?: string | null;
}

export function ActionSidebar({ ticketId, status, vendor, category, evidenceReadiness, readOnly, scopeOrgId }: ActionSidebarProps) {
  const queryClient = useQueryClient();
  const [reportLoading, setReportLoading] = useState(false);
  const [selectedVendorId, setSelectedVendorId] = useState<string>(vendor?.id ?? '');
  const [vendorWarning, setVendorWarning] = useState<string | null>(null);

  useEffect(() => {
    setSelectedVendorId(vendor?.id ?? '');
  }, [vendor?.id]);

  const statusMutation = useMutation({
    mutationFn: () => api.updateTicketStatus(ticketId, 'assigned'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ticket-evidence', ticketId] });
    },
  });

  const vendorsQuery = useQuery({
    queryKey: ['vendors', scopeOrgId],
    queryFn: () => api.getVendors(scopeOrgId),
    enabled: !readOnly,
  });

  const vendorAssignMutation = useMutation({
    mutationFn: (vendorId: string | null) => api.updateTicketVendor(ticketId, vendorId),
    onSuccess: (data) => {
      setVendorWarning(data.warning);
      queryClient.invalidateQueries({ queryKey: ['ticket-evidence', ticketId] });
    },
  });

  const handleVendorAssign = () => {
    const vid = selectedVendorId || null;
    vendorAssignMutation.mutate(vid);
  };

  const handleGenerateReport = async () => {
    setReportLoading(true);
    try {
      const blob = await api.generateTicketReport(ticketId, scopeOrgId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `bkw_${ticketId.slice(0, 8)}_evidence_dossier.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setReportLoading(false);
    }
  };

  const canApprove = status === 'detected';
  const canGenerateReport = evidenceReadiness.completion_pct >= 80;

  // Check if the selected vendor in the dropdown is blocked for this category
  const selectedVendorObj = vendorsQuery.data?.vendors.find((v: Vendor) => v.id === selectedVendorId);
  const isSelectedBlocked = selectedVendorObj?.vendor_status === 'blocked' && (
    !selectedVendorObj.blocked_categories?.length || selectedVendorObj.blocked_categories.includes(category)
  );

  return (
    <div
      className="rounded-xl border p-5 space-y-4"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.5s ease-out both',
      }}
    >
      <h3 className="text-sm font-semibold uppercase tracking-wider" style={{ color: 'var(--text-secondary)' }}>
        Actions
      </h3>

      {/* Approve Specialist Repair — hidden for platform read-only users */}
      {!readOnly && (
        <>
          <button
            onClick={() => statusMutation.mutate()}
            disabled={!canApprove || statusMutation.isPending}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-lg text-sm font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            style={{
              backgroundColor: canApprove ? 'rgba(0, 242, 255, 0.15)' : 'rgba(0, 242, 255, 0.05)',
              color: 'var(--accent)',
            }}
          >
            {statusMutation.isPending ? <Loader2 size={16} className="animate-spin" /> : <Wrench size={16} />}
            Approve Specialist Repair
          </button>
          {statusMutation.isSuccess && (
            <p className="text-xs" style={{ color: 'var(--success)' }}>Status updated to assigned</p>
          )}
        </>
      )}

      {/* Generate Truth PDF */}
      <button
        onClick={handleGenerateReport}
        disabled={reportLoading || !canGenerateReport}
        className="w-full flex items-center gap-3 px-4 py-3 rounded-lg text-sm font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
        style={{
          backgroundColor: canGenerateReport ? 'rgba(0, 242, 255, 0.2)' : 'rgba(255, 171, 0, 0.05)',
          color: canGenerateReport ? 'var(--accent)' : 'var(--warning)',
          boxShadow: canGenerateReport ? '0 0 12px rgba(0, 242, 255, 0.3)' : 'none',
          animation: canGenerateReport ? 'pdfGlow 2s ease-in-out infinite' : 'none',
        }}
      >
        {reportLoading ? <Loader2 size={16} className="animate-spin" /> : <ShieldCheck size={16} />}
        Generate Truth PDF
      </button>
      <style>{`
        @keyframes pdfGlow {
          0%, 100% { box-shadow: 0 0 12px rgba(0, 242, 255, 0.3); }
          50% { box-shadow: 0 0 20px rgba(0, 242, 255, 0.5), 0 0 4px rgba(0, 242, 255, 0.2); }
        }
      `}</style>
      {canGenerateReport ? (
        <p className="text-xs px-1" style={{ color: 'var(--text-muted)' }}>
          Exports evidence dossier with timestamps, photos, and ghost timeline
        </p>
      ) : (
        <p className="text-xs px-1" style={{ color: 'var(--text-muted)' }}>
          Evidence readiness must be &ge;80% to generate report
        </p>
      )}

      {/* Contact Vendor */}
      {vendor && (
        <div className="space-y-2">
          <a
            href={`mailto:${vendor.contact_email ?? ''}?subject=${encodeURIComponent(`[${category}] Ticket ${ticketId.slice(0, 8)}`)}`}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-lg text-sm font-medium transition-colors"
            style={{
              backgroundColor: 'rgba(0, 200, 83, 0.15)',
              color: 'var(--success)',
            }}
          >
            <Mail size={16} />
            Contact Vendor
          </a>
          <div className="px-3 text-xs space-y-1" style={{ color: 'var(--text-muted)' }}>
            <div className="flex items-center gap-2">
              <span>{vendor.name}</span>
              {vendor.vendor_status && vendor.vendor_status !== 'active' && (
                <span
                  className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase"
                  style={getVendorStatusStyle(vendor.vendor_status)}
                >
                  {vendor.vendor_status}
                </span>
              )}
            </div>
            {vendor.contact_email && <div>{vendor.contact_email}</div>}
            {vendor.phone && <div>{vendor.phone}</div>}
            {vendor.vendor_status === 'blocked' && vendor.blocked_categories?.length && (
              <div className="flex items-center gap-1 mt-1" style={{ color: 'var(--danger, #ef4444)' }}>
                <AlertTriangle size={12} />
                <span>Blocked for: {vendor.blocked_categories.join(', ')}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Assign Vendor */}
      {!readOnly && (
        <div className="space-y-2 pt-2 border-t" style={{ borderColor: 'var(--border)' }}>
          <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
            Assign Vendor
          </label>
          <select
            value={selectedVendorId}
            onChange={(e) => {
              setSelectedVendorId(e.target.value);
              setVendorWarning(null);
            }}
            className="w-full px-3 py-2 rounded-lg text-sm border"
            style={{
              backgroundColor: 'var(--bg-elevated, var(--bg-card))',
              borderColor: 'var(--border)',
              color: 'var(--text-primary)',
            }}
          >
            <option value="">-- No vendor --</option>
            {vendorsQuery.data?.vendors.map((v: Vendor) => (
              <option key={v.id} value={v.id}>
                {v.name} {v.vendor_status !== 'active' ? `(${v.vendor_status})` : ''}
              </option>
            ))}
          </select>
          {isSelectedBlocked && (
            <div className="flex items-center gap-1.5 text-xs px-1" style={{ color: 'var(--warning, #f59e0b)' }}>
              <AlertTriangle size={12} />
              <span>This vendor is blocked for {category}</span>
            </div>
          )}
          <button
            onClick={handleVendorAssign}
            disabled={vendorAssignMutation.isPending || selectedVendorId === (vendor?.id ?? '')}
            className="w-full flex items-center justify-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
            style={{
              backgroundColor: 'rgba(0, 200, 83, 0.1)',
              color: 'var(--success)',
            }}
          >
            {vendorAssignMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <UserCheck size={14} />}
            {selectedVendorId ? 'Assign' : 'Unassign'}
          </button>
          {vendorWarning && (
            <p className="text-xs px-1" style={{ color: 'var(--warning, #f59e0b)' }}>{vendorWarning}</p>
          )}
          {vendorAssignMutation.isSuccess && !vendorWarning && (
            <p className="text-xs px-1" style={{ color: 'var(--success)' }}>Vendor updated</p>
          )}
        </div>
      )}
    </div>
  );
}
