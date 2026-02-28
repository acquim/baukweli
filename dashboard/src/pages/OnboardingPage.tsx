import { useState, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Upload,
  Check,
  AlertTriangle,
  Loader2,
  ArrowRight,
  ArrowLeft,
  Building2,
  Users,
  ShieldCheck,
  FileText,
  AlertCircle,
  Rocket,
} from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type { CSVIngestResponse, MasterDataUploadResponse, DataHealthResponse } from '@/types/api';

const STEPS = [
  { key: 'blueprint', label: 'Blueprint', icon: Building2 },
  { key: 'occupancy', label: 'Occupancy', icon: Users },
  { key: 'verification', label: 'Verification', icon: ShieldCheck },
] as const;

const LEVEL_COLORS = {
  active: '#00C853',
  pending: '#FFAB00',
  inactive: '#FF3B30',
};

/* ------------------------------------------------------------------ */
/*  Step Indicator                                                     */
/* ------------------------------------------------------------------ */

function StepIndicator({ currentStep }: { currentStep: number }) {
  return (
    <div className="flex items-center gap-2">
      {STEPS.map((step, i) => {
        const done = i < currentStep;
        const active = i === currentStep;
        const Icon = step.icon;
        return (
          <div key={step.key} className="flex items-center gap-2">
            <div className="flex items-center gap-1.5">
              <div
                className="w-8 h-8 rounded-full flex items-center justify-center transition-all"
                style={{
                  backgroundColor: done
                    ? 'var(--accent)'
                    : active
                      ? 'rgba(0, 242, 255, 0.15)'
                      : 'var(--bg-primary)',
                  color: done ? '#fff' : active ? 'var(--accent)' : 'var(--text-muted)',
                  border: active ? '2px solid var(--accent)' : '1px solid var(--border)',
                }}
              >
                {done ? <Check size={14} /> : <Icon size={14} />}
              </div>
              <span
                className="text-sm font-medium hidden sm:inline"
                style={{ color: done || active ? 'var(--text-primary)' : 'var(--text-muted)' }}
              >
                {step.label}
              </span>
            </div>
            {i < STEPS.length - 1 && (
              <div
                className="w-10 h-px"
                style={{ backgroundColor: done ? 'var(--accent)' : 'var(--border)' }}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 1 — Blueprint (Buildings & Units)                             */
/* ------------------------------------------------------------------ */

function BlueprintStep({
  onNext,
}: {
  onNext: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<CSVIngestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { scopeOrgId } = usePlatform();

  const { data: status } = useQuery({
    queryKey: ['onboarding-status', scopeOrgId],
    queryFn: () => api.getOnboardingStatus(scopeOrgId),
  });

  const ingestMutation = useMutation({
    mutationFn: (f: File) => api.ingestCsv(f),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
      queryClient.invalidateQueries({ queryKey: ['onboarding-status'] });
    },
    onError: (err: Error) => {
      setError(err.message);
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
    setResult(null);
    setError(null);
  };

  const handleUpload = () => {
    if (file) ingestMutation.mutate(file);
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
          Step 1: Import Building Data
        </h2>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Upload a CSV from your ERP system containing building and ticket data. This creates your property portfolio foundation.
        </p>
      </div>

      {/* Current status */}
      {status && status.building_count > 0 && (
        <div className="rounded-lg border p-4" style={{ borderColor: 'var(--accent)', backgroundColor: 'rgba(0, 242, 255, 0.05)' }}>
          <div className="flex items-center gap-2 mb-1">
            <Check size={14} style={{ color: 'var(--accent)' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--accent)' }}>Buildings Already Imported</span>
          </div>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            {status.building_count} buildings in your portfolio. You can upload more or proceed to the next step.
          </p>
        </div>
      )}

      {/* Upload area */}
      <div
        className="border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors hover:border-[var(--accent)]"
        style={{ borderColor: 'var(--border)' }}
        onClick={() => fileInputRef.current?.click()}
      >
        <input ref={fileInputRef} type="file" accept=".csv" className="hidden" onChange={handleFileChange} />
        <Upload size={32} className="mx-auto mb-3" style={{ color: 'var(--text-muted)' }} />
        {file ? (
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
            <FileText size={14} className="inline mr-1" />{file.name}
          </p>
        ) : (
          <>
            <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>Drop CSV file here or click to browse</p>
            <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>Supports Immoware24, Haufe, Aareon, Domus, ix-Haus, Casavi formats</p>
          </>
        )}
      </div>

      {file && (
        <button
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer transition-opacity"
          style={{ backgroundColor: 'var(--accent)', color: '#fff', opacity: ingestMutation.isPending ? 0.7 : 1 }}
          onClick={handleUpload}
          disabled={ingestMutation.isPending}
        >
          {ingestMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
          {ingestMutation.isPending ? 'Importing...' : 'Import CSV'}
        </button>
      )}

      {error && (
        <div className="flex items-start gap-2 p-3 rounded-lg" style={{ backgroundColor: 'rgba(255, 59, 48, 0.1)' }}>
          <AlertTriangle size={14} className="mt-0.5" style={{ color: 'var(--danger)' }} />
          <span className="text-sm" style={{ color: 'var(--danger)' }}>{error}</span>
        </div>
      )}

      {result && (
        <div className="rounded-lg border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-card)' }}>
          <div className="flex items-center gap-2 mb-2">
            <Check size={14} style={{ color: 'var(--success)' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--success)' }}>Import Complete</span>
          </div>
          <div className="text-sm space-y-1" style={{ color: 'var(--text-secondary)' }}>
            <p>Processed {result.total_rows} rows</p>
            <p>{result.new_tickets} new tickets created, {result.duplicate_tickets} duplicates skipped</p>
            <p>{result.new_buildings} new buildings detected</p>
          </div>
        </div>
      )}

      <div className="flex justify-end pt-4">
        <button
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          onClick={onNext}
        >
          Next: Occupancy <ArrowRight size={14} />
        </button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 2 — Occupancy (Tenants)                                       */
/* ------------------------------------------------------------------ */

function OccupancyStep({
  onNext,
  onBack,
}: {
  onNext: () => void;
  onBack: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<MasterDataUploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { scopeOrgId } = usePlatform();

  const { data: status } = useQuery({
    queryKey: ['onboarding-status', scopeOrgId],
    queryFn: () => api.getOnboardingStatus(scopeOrgId),
  });

  const uploadMutation = useMutation({
    mutationFn: (f: File) => api.uploadMasterData(f),
    onSuccess: (data) => {
      setResult(data);
      setError(null);
      queryClient.invalidateQueries({ queryKey: ['onboarding-status'] });
    },
    onError: (err: Error) => {
      setError(err.message);
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    setFile(f);
    setResult(null);
    setError(null);
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
          Step 2: Import Tenant Data
        </h2>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Upload a master data CSV with unit-level tenant information. Required column: <code>unit_id</code>.
          Optional: <code>building_erp_id</code>, <code>tenant_name</code>, <code>tenant_email</code>, addresses.
        </p>
      </div>

      {status && status.unit_count > 0 && (
        <div className="rounded-lg border p-4" style={{ borderColor: 'var(--accent)', backgroundColor: 'rgba(0, 242, 255, 0.05)' }}>
          <div className="flex items-center gap-2 mb-1">
            <Check size={14} style={{ color: 'var(--accent)' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--accent)' }}>Master Data Exists</span>
          </div>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            {status.unit_count} units matched, {status.tenant_count} tenants linked. You can upload more or proceed.
          </p>
        </div>
      )}

      <div
        className="border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-colors hover:border-[var(--accent)]"
        style={{ borderColor: 'var(--border)' }}
        onClick={() => fileInputRef.current?.click()}
      >
        <input ref={fileInputRef} type="file" accept=".csv" className="hidden" onChange={handleFileChange} />
        <Users size={32} className="mx-auto mb-3" style={{ color: 'var(--text-muted)' }} />
        {file ? (
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
            <FileText size={14} className="inline mr-1" />{file.name}
          </p>
        ) : (
          <>
            <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>Drop master data CSV here</p>
            <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>Contains unit_id and tenant information</p>
          </>
        )}
      </div>

      {file && (
        <button
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer transition-opacity"
          style={{ backgroundColor: 'var(--accent)', color: '#fff', opacity: uploadMutation.isPending ? 0.7 : 1 }}
          onClick={() => uploadMutation.mutate(file)}
          disabled={uploadMutation.isPending}
        >
          {uploadMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
          {uploadMutation.isPending ? 'Uploading...' : 'Upload Master Data'}
        </button>
      )}

      {error && (
        <div className="flex items-start gap-2 p-3 rounded-lg" style={{ backgroundColor: 'rgba(255, 59, 48, 0.1)' }}>
          <AlertTriangle size={14} className="mt-0.5" style={{ color: 'var(--danger)' }} />
          <span className="text-sm" style={{ color: 'var(--danger)' }}>{error}</span>
        </div>
      )}

      {result && (
        <div className="rounded-lg border p-4" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-card)' }}>
          <div className="flex items-center gap-2 mb-2">
            <Check size={14} style={{ color: 'var(--success)' }} />
            <span className="text-sm font-medium" style={{ color: 'var(--success)' }}>Upload Complete</span>
          </div>
          <div className="text-sm space-y-1" style={{ color: 'var(--text-secondary)' }}>
            <p>{result.total_rows} rows processed</p>
            <p>{result.created} created, {result.updated} updated</p>
            {result.buildings_enriched > 0 && <p>{result.buildings_enriched} building addresses enriched</p>}
            {result.errors.length > 0 && (
              <div className="mt-2">
                <p className="font-medium" style={{ color: 'var(--warning)' }}>{result.errors.length} warnings:</p>
                <ul className="list-disc ml-5 mt-1 max-h-32 overflow-y-auto">
                  {result.errors.slice(0, 10).map((err, i) => (
                    <li key={i} className="text-xs" style={{ color: 'var(--text-muted)' }}>{err}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="flex justify-between pt-4">
        <button
          className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
          style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
          onClick={onBack}
        >
          <ArrowLeft size={14} /> Back
        </button>
        <button
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          onClick={onNext}
        >
          Next: Verification <ArrowRight size={14} />
        </button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 3 — Verification                                              */
/* ------------------------------------------------------------------ */

function VerificationStep({ onBack }: { onBack: () => void }) {
  const navigate = useNavigate();
  const { scopeOrgId } = usePlatform();
  const [completing, setCompleting] = useState(false);

  const { data: health, isLoading } = useQuery({
    queryKey: ['data-health', scopeOrgId],
    queryFn: () => api.getDataHealth(scopeOrgId),
  });

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="h-6 w-48 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-64 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
    );
  }

  if (!health) return null;

  const levelColor = LEVEL_COLORS[health.portfolio_level as keyof typeof LEVEL_COLORS] ?? '#888';

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
          Step 3: Review Data Health
        </h2>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Review your portfolio data quality. Address any issues to strengthen your data foundation.
        </p>
      </div>

      {/* Portfolio score summary */}
      <div className="rounded-xl border p-6 text-center" style={{ borderColor: levelColor, backgroundColor: 'var(--bg-card)' }}>
        <div className="text-4xl font-bold mb-1" style={{ color: levelColor }}>
          {health.portfolio_score.toFixed(0)}
        </div>
        <div className="text-sm font-medium mb-3" style={{ color: levelColor }}>
          Portfolio Health Score
        </div>
        <div className="flex justify-center gap-6 text-sm" style={{ color: 'var(--text-secondary)' }}>
          <span><span className="font-bold" style={{ color: LEVEL_COLORS.active }}>{health.active_count}</span> Active</span>
          <span><span className="font-bold" style={{ color: LEVEL_COLORS.pending }}>{health.pending_count}</span> Pending</span>
          <span><span className="font-bold" style={{ color: LEVEL_COLORS.inactive }}>{health.inactive_count}</span> Inactive</span>
        </div>
      </div>

      {/* Building list */}
      <div className="space-y-2">
        {health.buildings.map((b) => {
          const color = LEVEL_COLORS[b.shield_level as keyof typeof LEVEL_COLORS] ?? '#888';
          return (
            <div
              key={b.building_id}
              className="rounded-lg border p-4 flex items-start gap-3"
              style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-card)' }}
            >
              <div className="w-3 h-3 rounded-full mt-1 flex-shrink-0" style={{ backgroundColor: color }} />
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>{b.building_address}</p>
                  <span className="text-sm font-bold ml-2" style={{ color }}>{b.overall_score.toFixed(0)}</span>
                </div>
                <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
                  {b.erp_id} — {b.unit_count} unit(s), {b.units_with_master_data} with data
                </p>
                {b.action_items.length > 0 && (
                  <div className="mt-2 space-y-1">
                    {b.action_items.slice(0, 3).map((item, i) => (
                      <div key={i} className="flex items-center gap-1.5">
                        <AlertCircle size={11} style={{ color: 'var(--warning)' }} />
                        <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>{item}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Actions */}
      <div className="flex justify-between pt-4">
        <button
          className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
          style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
          onClick={onBack}
        >
          <ArrowLeft size={14} /> Back
        </button>
        {!completing ? (
          <button
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
            style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
            onClick={() => setCompleting(true)}
          >
            <Rocket size={14} /> Complete Setup
          </button>
        ) : (
          <button
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
            style={{ backgroundColor: 'var(--success)', color: '#fff' }}
            onClick={() => navigate('/')}
          >
            <Check size={14} /> Go to Dashboard
          </button>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main Onboarding Page                                               */
/* ------------------------------------------------------------------ */

export function OnboardingPage() {
  const [step, setStep] = useState(0);

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Data Onboarding</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Set up your Golden Record foundation in 3 steps
        </p>
      </div>

      <StepIndicator currentStep={step} />

      <div className="rounded-xl border p-6" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-card)' }}>
        {step === 0 && <BlueprintStep onNext={() => setStep(1)} />}
        {step === 1 && <OccupancyStep onNext={() => setStep(2)} onBack={() => setStep(0)} />}
        {step === 2 && <VerificationStep onBack={() => setStep(1)} />}
      </div>
    </div>
  );
}
