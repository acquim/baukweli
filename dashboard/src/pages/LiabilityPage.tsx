import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { LiabilityShieldView } from '@/components/LiabilityShield';

export function LiabilityPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['liability-shield'],
    queryFn: api.getLiabilityShield,
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-sm" style={{ color: 'var(--text-muted)' }}>Loading liability data...</div>
      </div>
    );
  }

  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Liability Shield</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Track evidence completeness for LEGAL_MOLD cases to reduce liability exposure
        </p>
      </div>
      <LiabilityShieldView cases={data.cases} avgCompletion={data.avg_evidence_completion} />
    </div>
  );
}
