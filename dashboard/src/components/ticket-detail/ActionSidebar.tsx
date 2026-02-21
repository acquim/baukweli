import { useState } from 'react';
import { Wrench, ShieldCheck, Mail, Loader2 } from 'lucide-react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import type { VendorInfo, EvidenceReadiness } from '@/types/api';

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

  const statusMutation = useMutation({
    mutationFn: () => api.updateTicketStatus(ticketId, 'assigned'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ticket-evidence', ticketId] });
    },
  });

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
            <div>{vendor.name}</div>
            {vendor.contact_email && <div>{vendor.contact_email}</div>}
            {vendor.phone && <div>{vendor.phone}</div>}
          </div>
        </div>
      )}
    </div>
  );
}
