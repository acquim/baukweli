import { useState } from 'react';
import { FileDown, Building2, Filter, AlertTriangle, Shield } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type { BuildingListItem, VectorSummary } from '@/types/api';

const VECTOR_OPTIONS = [
  { key: '', label: 'All Vectors' },
  { key: 'legal_health', label: 'Legal / Health' },
  { key: 'structural', label: 'Structural Integrity' },
  { key: 'life_safety', label: 'Life Safety' },
  { key: 'habitability', label: 'Habitability' },
];

interface Props {
  buildings: BuildingListItem[];
  vectors: VectorSummary[];
  globalShieldScore: number;
  criticalGapCount: number;
  totalCases: number;
}

export function CorrelationReportPanel({ buildings, vectors, globalShieldScore, criticalGapCount, totalCases }: Props) {
  const { scopeOrgId } = usePlatform();
  const [selectedBuildingId, setSelectedBuildingId] = useState<string>('');
  const [selectedVector, setSelectedVector] = useState<string>('');
  const [generating, setGenerating] = useState(false);

  async function handleGenerate() {
    setGenerating(true);
    try {
      const blob = await api.generateCorrelationReport({
        building_id: selectedBuildingId || undefined,
        vector: selectedVector || undefined,
        scopeOrgId,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `risk_correlation_report.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error('Failed to generate report:', err);
    } finally {
      setGenerating(false);
    }
  }

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      {/* Preview Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div
          className="rounded-xl p-5"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
        >
          <div className="flex items-center gap-2 mb-3">
            <Shield size={16} style={{ color: 'var(--accent)' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Global Shield</span>
          </div>
          <div
            className="text-3xl font-bold"
            style={{
              color: globalShieldScore >= 80 ? 'var(--success)'
                : globalShieldScore >= 40 ? 'var(--warning)'
                : 'var(--danger)',
            }}
          >
            {Math.round(globalShieldScore)}%
          </div>
          <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
            portfolio-wide evidence coverage
          </div>
        </div>

        <div
          className="rounded-xl p-5"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
        >
          <div className="flex items-center gap-2 mb-3">
            <AlertTriangle size={16} style={{ color: '#FF3B30' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Critical Gaps</span>
          </div>
          <div className="text-3xl font-bold" style={{ color: '#FF3B30' }}>
            {criticalGapCount}
          </div>
          <div className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
            of {totalCases} total open cases
          </div>
        </div>

        <div
          className="rounded-xl p-5"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
        >
          <div className="flex items-center gap-2 mb-3">
            <Filter size={16} style={{ color: 'var(--accent)' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>Vector Breakdown</span>
          </div>
          <div className="space-y-1">
            {vectors.map((v) => (
              <div key={v.vector} className="flex items-center justify-between text-xs">
                <span style={{ color: 'var(--text-secondary)' }}>{v.label}</span>
                <span style={{ color: 'var(--text-primary)' }}>
                  {v.total_cases} cases ({v.critical_count} crit)
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Report Configuration */}
      <div
        className="rounded-xl p-6"
        style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
      >
        <h3 className="text-sm font-medium mb-4" style={{ color: 'var(--text-primary)' }}>
          Generate Correlation Report
        </h3>
        <p className="text-xs mb-4" style={{ color: 'var(--text-muted)' }}>
          Generate a branded PDF analyzing cross-category liability correlations,
          causal chains, riser deep dives, and algorithmic recommendations.
        </p>

        <div className="flex flex-wrap gap-4 mb-6">
          <div>
            <label className="text-xs block mb-1" style={{ color: 'var(--text-secondary)' }}>Building (optional)</label>
            <select
              value={selectedBuildingId}
              onChange={(e) => setSelectedBuildingId(e.target.value)}
              className="rounded-lg px-3 py-2 text-sm"
              style={{
                backgroundColor: 'var(--bg-primary)',
                border: '1px solid var(--border)',
                color: 'var(--text-primary)',
                minWidth: 200,
              }}
            >
              <option value="">All Buildings (Portfolio-wide)</option>
              {buildings.map((b) => (
                <option key={b.id} value={b.id}>{b.address}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-xs block mb-1" style={{ color: 'var(--text-secondary)' }}>Vector (optional)</label>
            <select
              value={selectedVector}
              onChange={(e) => setSelectedVector(e.target.value)}
              className="rounded-lg px-3 py-2 text-sm"
              style={{
                backgroundColor: 'var(--bg-primary)',
                border: '1px solid var(--border)',
                color: 'var(--text-primary)',
                minWidth: 200,
              }}
            >
              {VECTOR_OPTIONS.map((v) => (
                <option key={v.key} value={v.key}>{v.label}</option>
              ))}
            </select>
          </div>
        </div>

        <button
          onClick={handleGenerate}
          disabled={generating}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium transition-opacity"
          style={{
            backgroundColor: 'var(--accent)',
            color: '#fff',
            cursor: generating ? 'wait' : 'pointer',
            opacity: generating ? 0.7 : 1,
            border: 'none',
          }}
        >
          <FileDown size={16} />
          {generating ? 'Generating...' : 'Generate PDF Report'}
        </button>
      </div>
    </div>
  );
}
