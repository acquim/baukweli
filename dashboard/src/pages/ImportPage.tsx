import { useState, useEffect, useCallback, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Upload,
  FileText,
  Check,
  AlertTriangle,
  Loader2,
  ChevronDown,
  ChevronUp,
  ArrowRight,
  RotateCcw,
  Database,
  X,
} from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type { AnalyzeResponse, CSVIngestResponse, ConfirmMappingRequest } from '@/types/api';

/* ------------------------------------------------------------------ */
/*  Constants                                                          */
/* ------------------------------------------------------------------ */

const STEPS = [
  { key: 'upload', label: 'Upload' },
  { key: 'mapping', label: 'Mapping' },
  { key: 'import', label: 'Import' },
  { key: 'results', label: 'Results' },
] as const;

const CANONICAL_FIELDS = [
  'ticket_id',
  'building_id',
  'unit_id',
  'description',
  'category',
  'created_at',
  'status',
  'address',
  'reporter_name',
  'reporter_phone',
  'reporter_email',
  'tenant_id',
  'vendor_id',
  'cost',
];

const KNOWN_ERP_SYSTEMS = [
  'immoware24',
  'haufe',
  'aareon_wodis',
  'domus_4000',
  'ix_haus',
  'casavi',
];

const ERP_LABELS: Record<string, string> = {
  immoware24: 'Immoware24',
  haufe: 'Haufe PowerHaus',
  aareon_wodis: 'Aareon Wodis',
  domus_4000: 'Domus 4000',
  ix_haus: 'ix-Haus',
  casavi: 'Casavi',
  unknown: 'Unknown',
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
        return (
          <div key={step.key} className="flex items-center gap-2">
            <div className="flex items-center gap-1.5">
              <div
                className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold transition-all"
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
                {done ? <Check size={12} /> : i + 1}
              </div>
              <span
                className="text-xs font-medium hidden sm:inline"
                style={{ color: done || active ? 'var(--text-primary)' : 'var(--text-muted)' }}
              >
                {step.label}
              </span>
            </div>
            {i < STEPS.length - 1 && (
              <div
                className="w-8 h-px"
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
/*  Step 0 — Upload                                                    */
/* ------------------------------------------------------------------ */

function UploadStep({
  file,
  onFileSelect,
  onAnalyze,
  isAnalyzing,
  error,
}: {
  file: File | null;
  onFileSelect: (f: File | null) => void;
  onAnalyze: () => void;
  isAnalyzing: boolean;
  error: string | null;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragOver(false);
      const f = e.dataTransfer.files[0];
      if (f && f.name.endsWith('.csv')) onFileSelect(f);
    },
    [onFileSelect],
  );

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    onFileSelect(f);
  };

  return (
    <div className="space-y-5">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        className="flex flex-col items-center justify-center gap-3 rounded-lg cursor-pointer transition-colors py-16"
        style={{
          border: `2px dashed ${dragOver ? 'var(--accent)' : 'var(--border)'}`,
          backgroundColor: dragOver ? 'rgba(0, 242, 255, 0.05)' : 'var(--bg-card)',
        }}
      >
        <Upload size={36} style={{ color: 'var(--text-muted)' }} />
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
          Drag & drop a CSV file here, or <span style={{ color: 'var(--accent)' }}>click to browse</span>
        </p>
        <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
          Supports Immoware24, Haufe, Aareon Wodis, Domus 4000, ix-Haus, Casavi, and unknown ERP formats
        </p>
        <input
          ref={inputRef}
          type="file"
          accept=".csv"
          className="hidden"
          onChange={handleChange}
        />
      </div>

      {file && (
        <div
          className="flex items-center gap-3 px-4 py-3 rounded-lg"
          style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}
        >
          <FileText size={20} style={{ color: 'var(--accent)' }} />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
              {file.name}
            </p>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {(file.size / 1024).toFixed(1)} KB
            </p>
          </div>
          <button
            onClick={(e) => {
              e.stopPropagation();
              onFileSelect(null);
            }}
            className="p-1 rounded cursor-pointer"
            style={{ color: 'var(--text-muted)' }}
          >
            <X size={16} />
          </button>
        </div>
      )}

      {error && (
        <div
          className="flex items-start gap-2 px-4 py-3 rounded-lg text-sm"
          style={{
            backgroundColor: 'rgba(255, 59, 48, 0.08)',
            border: '1px solid rgba(255, 59, 48, 0.2)',
            color: '#FF3B30',
          }}
        >
          <AlertTriangle size={16} className="flex-shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <button
        onClick={onAnalyze}
        disabled={!file || isAnalyzing}
        className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer transition-opacity disabled:cursor-not-allowed"
        style={{
          backgroundColor: 'var(--accent)',
          color: '#fff',
          opacity: !file || isAnalyzing ? 0.5 : 1,
        }}
      >
        {isAnalyzing ? (
          <>
            <Loader2 size={16} className="animate-spin" /> Analyzing...
          </>
        ) : (
          <>
            <Database size={16} /> Analyze Columns
          </>
        )}
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 1 — Schema Detection & Column Mapping                        */
/* ------------------------------------------------------------------ */

function MappingStep({
  analyzeResult,
  onProceed,
  forceErp,
  setForceErp,
  isConfirming,
  error,
}: {
  analyzeResult: AnalyzeResponse;
  onProceed: (mappings?: ConfirmMappingRequest) => void;
  forceErp: string | null;
  setForceErp: (v: string | null) => void;
  isConfirming: boolean;
  error: string | null;
}) {
  const isKnown = analyzeResult.erp_system !== 'unknown';
  const [showOverride, setShowOverride] = useState(false);

  // Editable mappings for needs_confirmation rows
  const [confirmMappings, setConfirmMappings] = useState<Record<string, string>>(() => {
    const m: Record<string, string> = {};
    for (const item of analyzeResult.needs_confirmation) {
      m[item.source_column] = item.canonical_field;
    }
    return m;
  });

  // Optional mappings for unmatched rows
  const [unmatchedMappings, setUnmatchedMappings] = useState<Record<string, string>>(() => {
    const m: Record<string, string> = {};
    for (const col of analyzeResult.unmatched) {
      m[col] = '';
    }
    return m;
  });

  // Collect all assigned canonical fields to prevent duplicates
  const assignedFields = new Set<string>();
  for (const item of analyzeResult.auto_mapped) assignedFields.add(item.canonical_field);
  for (const v of Object.values(confirmMappings)) if (v) assignedFields.add(v);
  for (const v of Object.values(unmatchedMappings)) if (v) assignedFields.add(v);

  const getAvailableFields = (currentValue: string) => {
    return CANONICAL_FIELDS.filter((f) => f === currentValue || !assignedFields.has(f));
  };

  const handleProceed = () => {
    if (isKnown && !forceErp) {
      // Known ERP — no confirmation needed
      onProceed();
    } else {
      // Build confirmation payload — include auto-mapped, confirmed, and unmatched
      const mappings: { source_column: string; canonical_field: string }[] = [];
      // Include auto-mapped columns so they're persisted for ingestion
      for (const item of analyzeResult.auto_mapped) {
        mappings.push({ source_column: item.source_column, canonical_field: item.canonical_field });
      }
      for (const [src, canon] of Object.entries(confirmMappings)) {
        if (canon) mappings.push({ source_column: src, canonical_field: canon });
      }
      for (const [src, canon] of Object.entries(unmatchedMappings)) {
        if (canon) mappings.push({ source_column: src, canonical_field: canon });
      }
      onProceed({
        erp_system_hint: forceErp || null,
        mappings,
      });
    }
  };

  return (
    <div className="space-y-5">
      {/* ERP detection banner */}
      <div
        className="flex items-center gap-3 px-4 py-3 rounded-lg"
        style={{
          backgroundColor: isKnown ? 'rgba(0, 200, 83, 0.08)' : 'rgba(245, 166, 35, 0.08)',
          border: `1px solid ${isKnown ? 'rgba(0, 200, 83, 0.25)' : 'rgba(245, 166, 35, 0.25)'}`,
        }}
      >
        <Database size={18} style={{ color: isKnown ? '#00C853' : '#F5A623' }} />
        <div>
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
            {isKnown
              ? `Detected ERP: ${ERP_LABELS[analyzeResult.erp_system] || analyzeResult.erp_system}`
              : 'Unknown ERP format — please confirm column mappings below'}
          </p>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
            {analyzeResult.headers.length} columns found
          </p>
        </div>
      </div>

      {/* Auto-mapped columns */}
      {analyzeResult.auto_mapped.length > 0 && (
        <div>
          <h3
            className="text-xs font-semibold uppercase tracking-wider mb-2"
            style={{ color: 'var(--text-muted)' }}
          >
            Auto-mapped
            <span
              className="ml-2 px-1.5 py-0.5 rounded text-[10px] normal-case"
              style={{ backgroundColor: 'rgba(0, 200, 83, 0.15)', color: '#00C853' }}
            >
              {analyzeResult.auto_mapped.length}
            </span>
          </h3>
          <div
            className="rounded-lg overflow-hidden"
            style={{ border: '1px solid var(--border)' }}
          >
            <table className="w-full text-sm">
              <thead>
                <tr style={{ backgroundColor: 'var(--bg-card)' }}>
                  <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Source Column
                  </th>
                  <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Maps To
                  </th>
                  <th className="text-right px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Confidence
                  </th>
                </tr>
              </thead>
              <tbody>
                {analyzeResult.auto_mapped.map((item) => (
                  <tr
                    key={item.source_column}
                    style={{ borderTop: '1px solid var(--border)' }}
                  >
                    <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>
                      {item.source_column}
                    </td>
                    <td className="px-3 py-2">
                      <span
                        className="inline-block px-2 py-0.5 rounded text-xs font-medium"
                        style={{ backgroundColor: 'rgba(0, 200, 83, 0.1)', color: '#00C853' }}
                      >
                        {item.canonical_field}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right" style={{ color: 'var(--text-muted)' }}>
                      {Math.round(item.confidence)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Needs confirmation */}
      {analyzeResult.needs_confirmation.length > 0 && (
        <div>
          <h3
            className="text-xs font-semibold uppercase tracking-wider mb-2"
            style={{ color: 'var(--text-muted)' }}
          >
            Needs Confirmation
            <span
              className="ml-2 px-1.5 py-0.5 rounded text-[10px] normal-case"
              style={{ backgroundColor: 'rgba(245, 166, 35, 0.15)', color: '#F5A623' }}
            >
              {analyzeResult.needs_confirmation.length}
            </span>
          </h3>
          <div
            className="rounded-lg overflow-hidden"
            style={{ border: '1px solid var(--border)' }}
          >
            <table className="w-full text-sm">
              <thead>
                <tr style={{ backgroundColor: 'var(--bg-card)' }}>
                  <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Source Column
                  </th>
                  <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Maps To
                  </th>
                  <th className="text-right px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Confidence
                  </th>
                </tr>
              </thead>
              <tbody>
                {analyzeResult.needs_confirmation.map((item) => (
                  <tr
                    key={item.source_column}
                    style={{ borderTop: '1px solid var(--border)' }}
                  >
                    <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>
                      {item.source_column}
                    </td>
                    <td className="px-3 py-2">
                      <select
                        value={confirmMappings[item.source_column] || ''}
                        onChange={(e) =>
                          setConfirmMappings((prev) => ({
                            ...prev,
                            [item.source_column]: e.target.value,
                          }))
                        }
                        className="text-xs px-2 py-1 rounded"
                        style={{
                          backgroundColor: 'var(--bg-primary)',
                          color: 'var(--text-primary)',
                          border: '1px solid var(--border)',
                        }}
                      >
                        <option value="">— skip —</option>
                        {getAvailableFields(confirmMappings[item.source_column] || '').map((f) => (
                          <option key={f} value={f}>
                            {f}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-3 py-2 text-right" style={{ color: 'var(--text-muted)' }}>
                      {Math.round(item.confidence)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Unmatched */}
      {analyzeResult.unmatched.length > 0 && (
        <div>
          <h3
            className="text-xs font-semibold uppercase tracking-wider mb-2"
            style={{ color: 'var(--text-muted)' }}
          >
            Unmatched
            <span
              className="ml-2 px-1.5 py-0.5 rounded text-[10px] normal-case"
              style={{ backgroundColor: 'rgba(255, 59, 48, 0.15)', color: '#FF3B30' }}
            >
              {analyzeResult.unmatched.length}
            </span>
          </h3>
          <div
            className="rounded-lg overflow-hidden"
            style={{ border: '1px solid var(--border)' }}
          >
            <table className="w-full text-sm">
              <thead>
                <tr style={{ backgroundColor: 'var(--bg-card)' }}>
                  <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Source Column
                  </th>
                  <th className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                    Map To (optional)
                  </th>
                </tr>
              </thead>
              <tbody>
                {analyzeResult.unmatched.map((col) => (
                  <tr key={col} style={{ borderTop: '1px solid var(--border)' }}>
                    <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>
                      {col}
                    </td>
                    <td className="px-3 py-2">
                      <select
                        value={unmatchedMappings[col] || ''}
                        onChange={(e) =>
                          setUnmatchedMappings((prev) => ({
                            ...prev,
                            [col]: e.target.value,
                          }))
                        }
                        className="text-xs px-2 py-1 rounded"
                        style={{
                          backgroundColor: 'var(--bg-primary)',
                          color: 'var(--text-primary)',
                          border: '1px solid var(--border)',
                        }}
                      >
                        <option value="">— skip —</option>
                        {getAvailableFields(unmatchedMappings[col] || '').map((f) => (
                          <option key={f} value={f}>
                            {f}
                          </option>
                        ))}
                      </select>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Override ERP dropdown */}
      <div>
        <button
          onClick={() => setShowOverride((v) => !v)}
          className="flex items-center gap-1.5 text-xs cursor-pointer"
          style={{ color: 'var(--text-muted)' }}
        >
          {showOverride ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          Override ERP detection
        </button>
        {showOverride && (
          <div className="mt-2">
            <select
              value={forceErp || ''}
              onChange={(e) => setForceErp(e.target.value || null)}
              className="text-sm px-3 py-2 rounded-lg"
              style={{
                backgroundColor: 'var(--bg-card)',
                color: 'var(--text-primary)',
                border: '1px solid var(--border)',
              }}
            >
              <option value="">Auto-detect</option>
              {KNOWN_ERP_SYSTEMS.map((sys) => (
                <option key={sys} value={sys}>
                  {ERP_LABELS[sys]}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && (
        <div
          className="flex items-start gap-2 px-4 py-3 rounded-lg text-sm"
          style={{
            backgroundColor: 'rgba(255, 59, 48, 0.08)',
            border: '1px solid rgba(255, 59, 48, 0.2)',
            color: '#FF3B30',
          }}
        >
          <AlertTriangle size={16} className="flex-shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <button
        onClick={handleProceed}
        disabled={isConfirming}
        className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer transition-opacity disabled:cursor-not-allowed"
        style={{
          backgroundColor: 'var(--accent)',
          color: '#fff',
          opacity: isConfirming ? 0.5 : 1,
        }}
      >
        {isConfirming ? (
          <>
            <Loader2 size={16} className="animate-spin" /> Confirming...
          </>
        ) : (
          <>
            <ArrowRight size={16} /> {isKnown && !forceErp ? 'Proceed to Import' : 'Confirm & Import'}
          </>
        )}
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 2 — Import (Processing)                                       */
/* ------------------------------------------------------------------ */

function ProcessingStep({
  error,
  onRetry,
}: {
  error: string | null;
  onRetry: () => void;
}) {
  return (
    <div className="flex flex-col items-center justify-center py-16 gap-4">
      {error ? (
        <>
          <div
            className="w-14 h-14 rounded-full flex items-center justify-center"
            style={{ backgroundColor: 'rgba(255, 59, 48, 0.1)' }}
          >
            <AlertTriangle size={28} style={{ color: '#FF3B30' }} />
          </div>
          <p className="text-sm font-medium" style={{ color: '#FF3B30' }}>
            Import failed
          </p>
          <p className="text-xs text-center max-w-md" style={{ color: 'var(--text-muted)' }}>
            {error}
          </p>
          <button
            onClick={onRetry}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer mt-2"
            style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          >
            <RotateCcw size={16} /> Retry
          </button>
        </>
      ) : (
        <>
          <Loader2
            size={40}
            className="animate-spin"
            style={{ color: 'var(--accent)' }}
          />
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
            Processing...
          </p>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
            This may take a moment for large files
          </p>
        </>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 3 — Results                                                   */
/* ------------------------------------------------------------------ */

function ResultsStep({
  result,
  onImportAnother,
}: {
  result: CSVIngestResponse;
  onImportAnother: () => void;
}) {
  const navigate = useNavigate();
  const [showErrors, setShowErrors] = useState(false);

  const kpis = [
    { label: 'Total Rows', value: result.total_rows },
    { label: 'New Tickets', value: result.new_tickets, accent: true },
    { label: 'Duplicates', value: result.duplicate_tickets },
    { label: 'Ghost Tickets', value: result.ghost_tickets, warn: result.ghost_tickets > 0 },
    { label: 'New Buildings', value: result.new_buildings },
    { label: 'ERP System', value: ERP_LABELS[result.erp_system] || result.erp_system, isText: true },
  ];

  return (
    <div className="space-y-5">
      {/* Success banner */}
      <div
        className="flex items-center gap-3 px-4 py-3 rounded-lg"
        style={{
          backgroundColor: 'rgba(0, 200, 83, 0.08)',
          border: '1px solid rgba(0, 200, 83, 0.25)',
        }}
      >
        <Check size={20} style={{ color: '#00C853' }} />
        <p className="text-sm font-medium" style={{ color: '#00C853' }}>
          Import completed successfully
        </p>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {kpis.map((kpi) => (
          <div
            key={kpi.label}
            className="px-4 py-3 rounded-lg"
            style={{
              backgroundColor: 'var(--bg-card)',
              border: '1px solid var(--border)',
            }}
          >
            <p className="text-xs mb-1" style={{ color: 'var(--text-muted)' }}>
              {kpi.label}
            </p>
            <p
              className="text-xl font-bold"
              style={{
                color: kpi.accent
                  ? 'var(--accent)'
                  : kpi.warn
                    ? '#F5A623'
                    : 'var(--text-primary)',
              }}
            >
              {kpi.isText ? kpi.value : Number(kpi.value).toLocaleString()}
            </p>
          </div>
        ))}
      </div>

      {/* Errors */}
      {result.errors.length > 0 && (
        <div>
          <button
            onClick={() => setShowErrors((v) => !v)}
            className="flex items-center gap-1.5 text-xs cursor-pointer"
            style={{ color: '#F5A623' }}
          >
            <AlertTriangle size={14} />
            {result.errors.length} warning{result.errors.length > 1 ? 's' : ''}
            {showErrors ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
          {showErrors && (
            <div
              className="mt-2 px-4 py-3 rounded-lg text-xs space-y-1 max-h-40 overflow-y-auto"
              style={{
                backgroundColor: 'rgba(245, 166, 35, 0.08)',
                border: '1px solid rgba(245, 166, 35, 0.2)',
                color: 'var(--text-secondary)',
              }}
            >
              {result.errors.map((err, i) => (
                <p key={i}>{err}</p>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Actions */}
      <div className="flex gap-3">
        <button
          onClick={onImportAnother}
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
          style={{
            backgroundColor: 'transparent',
            color: 'var(--text-secondary)',
            border: '1px solid var(--border)',
          }}
        >
          <RotateCcw size={16} /> Import Another
        </button>
        <button
          onClick={() => navigate('/tickets')}
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
        >
          Go to Tickets <ArrowRight size={16} />
        </button>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main Wizard                                                        */
/* ------------------------------------------------------------------ */

export function ImportPage() {
  const { isPlatformUser, scopeOrgId, profile } = usePlatform();
  const queryClient = useQueryClient();

  const [step, setStep] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [analyzeResult, setAnalyzeResult] = useState<AnalyzeResponse | null>(null);
  const [forceErp, setForceErp] = useState<string | null>(null);
  const [ingestResult, setIngestResult] = useState<CSVIngestResponse | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  // Platform read-only guard
  const isReadOnly = isPlatformUser && !!scopeOrgId && scopeOrgId !== profile?.org_id;

  // --- Mutations ---

  const analyzeMut = useMutation({
    mutationFn: (f: File) => api.analyzeColumns(f),
    onSuccess: (data) => {
      setAnalyzeResult(data);
      setStep(1);
    },
  });

  const confirmMut = useMutation({
    mutationFn: (data: ConfirmMappingRequest) => api.confirmMappings(data),
  });

  const ingestMut = useMutation({
    mutationFn: ({ f, erp }: { f: File; erp?: string }) => api.ingestCsv(f, erp),
    onSuccess: (data) => {
      setIngestResult(data);
      setStep(3);
      // Invalidate related caches
      queryClient.invalidateQueries({ queryKey: ['summary'] });
      queryClient.invalidateQueries({ queryKey: ['tickets'] });
      queryClient.invalidateQueries({ queryKey: ['buildings'] });
      queryClient.invalidateQueries({ queryKey: ['map'] });
    },
    onError: (err) => {
      setImportError(err instanceof Error ? err.message : 'Import failed');
    },
  });

  // Auto-fire import when step 2 is reached
  useEffect(() => {
    if (step === 2 && file && !ingestMut.isPending && !ingestResult && !importError) {
      ingestMut.mutate({ f: file, erp: forceErp || undefined });
    }
  }, [step]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleAnalyze = () => {
    if (!file) return;
    analyzeMut.mutate(file);
  };

  const handleMappingProceed = async (mappings?: ConfirmMappingRequest) => {
    if (mappings) {
      try {
        await confirmMut.mutateAsync(mappings);
      } catch {
        return; // confirmMut.error will show in UI
      }
    }
    setImportError(null);
    setStep(2);
  };

  const handleRetry = () => {
    setImportError(null);
    if (file) {
      ingestMut.mutate({ f: file, erp: forceErp || undefined });
    }
  };

  const handleReset = () => {
    setStep(0);
    setFile(null);
    setAnalyzeResult(null);
    setForceErp(null);
    setIngestResult(null);
    setImportError(null);
    analyzeMut.reset();
    confirmMut.reset();
    ingestMut.reset();
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold" style={{ color: 'var(--text-primary)' }}>
            Import ERP Data
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-muted)' }}>
            Upload a CSV file from your property management system
          </p>
        </div>
        <StepIndicator currentStep={step} />
      </div>

      {/* Read-only banner for platform users */}
      {isReadOnly && (
        <div
          className="flex items-center gap-2 px-4 py-3 rounded-lg text-sm"
          style={{
            backgroundColor: 'rgba(0, 242, 255, 0.08)',
            border: '1px solid rgba(0, 242, 255, 0.2)',
            color: 'var(--accent)',
          }}
        >
          <AlertTriangle size={16} />
          Imports are not available when viewing another organization. Switch to your own org to import data.
        </div>
      )}

      {/* Wizard content */}
      {!isReadOnly && (
        <div
          className="rounded-lg p-6"
          style={{
            backgroundColor: 'var(--bg-card)',
            border: '1px solid var(--border)',
          }}
        >
          {step === 0 && (
            <UploadStep
              file={file}
              onFileSelect={setFile}
              onAnalyze={handleAnalyze}
              isAnalyzing={analyzeMut.isPending}
              error={analyzeMut.error ? (analyzeMut.error instanceof Error ? analyzeMut.error.message : 'Analysis failed') : null}
            />
          )}
          {step === 1 && analyzeResult && (
            <MappingStep
              analyzeResult={analyzeResult}
              onProceed={handleMappingProceed}
              forceErp={forceErp}
              setForceErp={setForceErp}
              isConfirming={confirmMut.isPending}
              error={confirmMut.error ? (confirmMut.error instanceof Error ? confirmMut.error.message : 'Confirmation failed') : null}
            />
          )}
          {step === 2 && (
            <ProcessingStep error={importError} onRetry={handleRetry} />
          )}
          {step === 3 && ingestResult && (
            <ResultsStep result={ingestResult} onImportAnother={handleReset} />
          )}
        </div>
      )}
    </div>
  );
}
