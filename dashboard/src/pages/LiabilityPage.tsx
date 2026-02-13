import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { X } from 'lucide-react';
import { api } from '@/lib/api';
import { LiabilityShieldView } from '@/components/LiabilityShield';
import { ErrorFallback } from '@/components/ErrorFallback';
import { RingSkeleton, TableSkeleton } from '@/components/Skeleton';

function LiabilitySkeleton() {
  return (
    <div className="space-y-6">
      <div>
        <div className="h-7 w-40 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-4 w-80 rounded mt-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
      <div className="flex items-center gap-8">
        <RingSkeleton />
        <div className="space-y-3">
          <div className="h-5 w-56 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
          <div className="h-4 w-40 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        </div>
      </div>
      <TableSkeleton rows={3} cols={5} />
    </div>
  );
}

export function LiabilityPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const vendorId = searchParams.get('vendor_id') || undefined;

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['liability-shield', vendorId],
    queryFn: () => api.getLiabilityShield(vendorId),
  });

  function clearFilter() {
    setSearchParams({});
  }

  if (isLoading) {
    return <LiabilitySkeleton />;
  }

  if (isError) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Liability Shield</h1>
        </div>
        <ErrorFallback
          message="Could not load liability data. Please check your connection and try again."
          onRetry={() => refetch()}
        />
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Liability Shield</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Track evidence completeness for LEGAL_MOLD cases to reduce liability exposure
        </p>
      </div>

      {vendorId && (
        <div
          className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-secondary)' }}
        >
          <span>Filtered by vendor</span>
          <button
            onClick={clearFilter}
            className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-xs font-medium"
            style={{ color: 'var(--accent)', cursor: 'pointer' }}
          >
            Clear filter <X size={12} />
          </button>
        </div>
      )}

      <LiabilityShieldView cases={data.cases} avgCompletion={data.avg_evidence_completion} />
    </div>
  );
}
