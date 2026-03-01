import { Fragment, useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Database,
  RefreshCw,
  Merge,
  Download,
  Search,
  ChevronRight,
  ChevronDown,
  GitBranch,
  Plus,
  Trash2,
  Loader2,
  Upload,
  AlertTriangle,
  Check,
  X,
  Columns,
  FileText,
} from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type {
  MasterDataUploadResponse,
  MasterDataAnalyzeResponse,
  PortfolioBuildingRecord,
  BuildingErpAliasRecord,
  MergeBuildingsResponse,
  SyncPortfolioResponse,
  AnalyzeResponse,
  CustomMappingResponse,
  FuzzyMatchItem,
} from '@/types/api';

/* ------------------------------------------------------------------ */
/*  Portfolio Master Data – helper components                          */
/* ------------------------------------------------------------------ */

function AliasRow({ alias, readOnly, onDelete }: { alias: BuildingErpAliasRecord; readOnly?: boolean; onDelete: (id: string) => void }) {
  return (
    <div className="flex items-center justify-between py-1 px-2 rounded" style={{ backgroundColor: 'var(--bg-secondary)' }}>
      <div className="flex items-center gap-2 text-xs">
        <GitBranch size={12} style={{ color: 'var(--text-muted)' }} />
        <span className="font-mono">{alias.erp_id}</span>
        {alias.erp_system && (
          <span className="text-[10px] px-1.5 py-0.5 rounded" style={{ backgroundColor: 'rgba(0, 242, 255, 0.1)', color: 'var(--accent)' }}>
            {alias.erp_system}
          </span>
        )}
      </div>
      {!readOnly && (
        <button onClick={() => onDelete(alias.id)} className="cursor-pointer p-0.5 rounded hover:opacity-80" style={{ color: 'var(--text-muted)' }}>
          <Trash2 size={12} />
        </button>
      )}
    </div>
  );
}

function ExpandedBuildingRow({ item, readOnly }: { item: PortfolioBuildingRecord; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [newErpId, setNewErpId] = useState('');
  const [newErpSystem, setNewErpSystem] = useState('');

  const createAliasMutation = useMutation({
    mutationFn: (data: { building_id: string; erp_id: string; erp_system?: string }) => api.createAlias(data),
    onSuccess: () => {
      setNewErpId('');
      setNewErpSystem('');
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
    },
  });

  const deleteAliasMutation = useMutation({
    mutationFn: api.deleteAlias,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
    },
  });

  const handleAddAlias = () => {
    if (!newErpId.trim()) return;
    createAliasMutation.mutate({
      building_id: item.building_id,
      erp_id: newErpId.trim(),
      erp_system: newErpSystem.trim() || undefined,
    });
  };

  return (
    <tr>
      <td colSpan={7} className="py-2 px-2">
        <div className="rounded-lg p-3 space-y-2" style={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)' }}>
          <div className="text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>
            ERP Aliases
          </div>
          <div className="space-y-1">
            {item.erp_aliases.length === 0 ? (
              <div className="text-xs py-1" style={{ color: 'var(--text-muted)' }}>No aliases registered.</div>
            ) : (
              item.erp_aliases.map((alias) => (
                <AliasRow key={alias.id} alias={alias} readOnly={readOnly} onDelete={(id) => deleteAliasMutation.mutate(id)} />
              ))
            )}
          </div>
          {!readOnly && (
            <div className="flex items-center gap-2 pt-1">
              <input
                type="text"
                placeholder="ERP ID"
                value={newErpId}
                onChange={(e) => setNewErpId(e.target.value)}
                className="px-2 py-1 text-xs rounded flex-1"
                style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-primary)', maxWidth: 160 }}
              />
              <input
                type="text"
                placeholder="ERP System (optional)"
                value={newErpSystem}
                onChange={(e) => setNewErpSystem(e.target.value)}
                className="px-2 py-1 text-xs rounded flex-1"
                style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)', color: 'var(--text-primary)', maxWidth: 160 }}
              />
              <button
                onClick={handleAddAlias}
                disabled={!newErpId.trim() || createAliasMutation.isPending}
                className="px-2 py-1 text-xs rounded font-medium cursor-pointer disabled:opacity-40 flex items-center gap-1"
                style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
              >
                <Plus size={12} />
                Add
              </button>
            </div>
          )}
          {createAliasMutation.isError && (
            <div className="text-xs" style={{ color: 'var(--danger)' }}>
              {(createAliasMutation.error as Error).message}
            </div>
          )}
        </div>
      </td>
    </tr>
  );
}

function MergeModal({ buildings, onClose }: { buildings: PortfolioBuildingRecord[]; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [canonical, setCanonical] = useState('');
  const [duplicate, setDuplicate] = useState('');
  const [result, setResult] = useState<MergeBuildingsResponse | null>(null);

  const mergeMutation = useMutation({
    mutationFn: () => api.mergeBuildings({ canonical_building_id: canonical, duplicate_building_id: duplicate }),
    onSuccess: (res) => {
      setResult(res);
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
      queryClient.invalidateQueries({ queryKey: ['buildings'] });
    },
  });

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,0.5)' }}>
      <div className="rounded-xl p-5 w-full max-w-md space-y-4" style={{ backgroundColor: 'var(--bg-card)', border: '1px solid var(--border)' }}>
        <div className="flex items-center gap-2">
          <Merge size={18} style={{ color: 'var(--accent)' }} />
          <h3 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Merge Buildings</h3>
        </div>

        {result ? (
          <div className="space-y-3">
            <div className="rounded-lg p-3 text-xs" style={{ backgroundColor: 'rgba(52, 199, 89, 0.1)', border: '1px solid rgba(52, 199, 89, 0.3)', color: '#34C759' }}>
              Merge complete: {result.tickets_moved} tickets, {result.aliases_moved} aliases, {result.units_moved} units moved.
            </div>
            <button onClick={onClose} className="w-full py-2 text-xs rounded-lg font-medium cursor-pointer" style={{ backgroundColor: 'var(--accent)', color: '#fff' }}>
              Close
            </button>
          </div>
        ) : (
          <>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              All tickets, aliases, and unit records from the duplicate building will be moved to the canonical building. The duplicate will be deleted.
            </p>
            <div className="space-y-2">
              <label className="block text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                Keep (canonical)
              </label>
              <select
                value={canonical}
                onChange={(e) => setCanonical(e.target.value)}
                className="w-full px-2 py-1.5 text-xs rounded-lg"
                style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
              >
                <option value="">Select building...</option>
                {buildings.filter((b) => b.building_id !== duplicate).map((b) => (
                  <option key={b.building_id} value={b.building_id}>{b.erp_id} — {b.address}</option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <label className="block text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                Remove (duplicate)
              </label>
              <select
                value={duplicate}
                onChange={(e) => setDuplicate(e.target.value)}
                className="w-full px-2 py-1.5 text-xs rounded-lg"
                style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
              >
                <option value="">Select building...</option>
                {buildings.filter((b) => b.building_id !== canonical).map((b) => (
                  <option key={b.building_id} value={b.building_id}>{b.erp_id} — {b.address}</option>
                ))}
              </select>
            </div>
            {mergeMutation.isError && (
              <div className="text-xs" style={{ color: 'var(--danger)' }}>
                {(mergeMutation.error as Error).message}
              </div>
            )}
            <div className="flex gap-2 pt-1">
              <button onClick={onClose} className="flex-1 py-2 text-xs rounded-lg font-medium cursor-pointer" style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-secondary)', border: '1px solid var(--border)' }}>
                Cancel
              </button>
              <button
                onClick={() => mergeMutation.mutate()}
                disabled={!canonical || !duplicate || canonical === duplicate || mergeMutation.isPending}
                className="flex-1 py-2 text-xs rounded-lg font-medium cursor-pointer disabled:opacity-40 flex items-center justify-center gap-1"
                style={{ backgroundColor: 'var(--danger)', color: '#fff' }}
              >
                {mergeMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Merge size={12} />}
                Merge & Delete Duplicate
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Section 1: Portfolio Master Data                                    */
/* ------------------------------------------------------------------ */

const MASTER_DATA_CANONICAL_OPTIONS = [
  '', 'unit_id', 'building_erp_id', 'street_address', 'city', 'zip_code',
  'tenant_id', 'tenant_name', 'tenant_email', 'tenant_phone',
  'floor_level', 'position', 'portfolio_id', 'unit_area_sqm', 'house_number',
];

type MasterDataDraft = { source_column: string; canonical_field: string; confidence: number };

function MasterDataSection({ readOnly }: { readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [uploadResult, setUploadResult] = useState<MasterDataUploadResponse | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [showMerge, setShowMerge] = useState(false);
  const [syncResult, setSyncResult] = useState<SyncPortfolioResponse | null>(null);

  // Schema Handshake state
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [analyzeResult, setAnalyzeResult] = useState<MasterDataAnalyzeResponse | null>(null);
  const [mappingDraft, setMappingDraft] = useState<MasterDataDraft[]>([]);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);

  // Debounce search
  useState(() => {
    const id = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(id);
  });

  const { data, isLoading } = useQuery({
    queryKey: ['portfolio-buildings', page, debouncedSearch],
    queryFn: () => api.getPortfolioBuildings({ page, page_size: 15, search: debouncedSearch || undefined }),
  });

  const analyzeMutation = useMutation({
    mutationFn: (file: File) => api.analyzeMasterDataColumns(file),
    onSuccess: (result, file) => {
      setAnalyzeResult(result);
      setAnalyzeError(null);
      // If all columns auto-mapped → upload directly
      if (result.needs_confirmation.length === 0 && result.unmatched.length === 0 && result.auto_mapped.length > 0) {
        const mapping: Record<string, string> = {};
        for (const m of result.auto_mapped) mapping[m.source_column] = m.canonical_field;
        uploadWithMappingMutation.mutate({ file, mapping });
        setAnalyzeResult(null);
        setMappingDraft([]);
        setPendingFile(null);
        return;
      }
      // Build editable draft
      const rows: MasterDataDraft[] = [
        ...result.auto_mapped.map((m) => ({ source_column: m.source_column, canonical_field: m.canonical_field, confidence: m.confidence })),
        ...result.needs_confirmation.map((m) => ({ source_column: m.source_column, canonical_field: m.canonical_field, confidence: m.confidence })),
        ...result.unmatched.map((col) => ({ source_column: col, canonical_field: '', confidence: 0 })),
      ];
      setMappingDraft(rows);
    },
    onError: (err: Error) => {
      setAnalyzeError(err.message);
      setAnalyzeResult(null);
      setMappingDraft([]);
    },
  });

  const uploadMutation = useMutation({
    mutationFn: api.uploadMasterData,
    onSuccess: (result) => {
      setUploadResult(result);
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
      queryClient.invalidateQueries({ queryKey: ['buildings'] });
      queryClient.invalidateQueries({ queryKey: ['summary'] });
      queryClient.invalidateQueries({ queryKey: ['master-data'] });
      queryClient.invalidateQueries({ queryKey: ['map'] });
    },
  });

  const uploadWithMappingMutation = useMutation({
    mutationFn: ({ file, mapping }: { file: File; mapping: Record<string, string> }) =>
      api.uploadMasterDataWithMapping(file, mapping),
    onSuccess: (result) => {
      setUploadResult(result);
      setAnalyzeResult(null);
      setMappingDraft([]);
      setPendingFile(null);
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
      queryClient.invalidateQueries({ queryKey: ['buildings'] });
      queryClient.invalidateQueries({ queryKey: ['summary'] });
      queryClient.invalidateQueries({ queryKey: ['master-data'] });
      queryClient.invalidateQueries({ queryKey: ['map'] });
    },
    onError: (err: Error) => {
      setAnalyzeError(err.message);
    },
  });

  const confirmAndUploadMutation = useMutation({
    mutationFn: async () => {
      if (!pendingFile) throw new Error('No file selected');
      const toSave = mappingDraft.filter((d) => d.canonical_field !== '');
      // Save mappings for future use
      if (toSave.length > 0) {
        await api.confirmMasterDataMappings({
          erp_system_hint: null,
          mappings: toSave.map((m) => ({ source_column: m.source_column, canonical_field: m.canonical_field })),
        });
      }
      // Build mapping and upload
      const mapping: Record<string, string> = {};
      for (const d of toSave) mapping[d.source_column] = d.canonical_field;
      return api.uploadMasterDataWithMapping(pendingFile, mapping);
    },
    onSuccess: (result) => {
      setUploadResult(result);
      setAnalyzeResult(null);
      setMappingDraft([]);
      setPendingFile(null);
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
      queryClient.invalidateQueries({ queryKey: ['buildings'] });
      queryClient.invalidateQueries({ queryKey: ['summary'] });
      queryClient.invalidateQueries({ queryKey: ['master-data'] });
      queryClient.invalidateQueries({ queryKey: ['map'] });
    },
    onError: (err: Error) => {
      setAnalyzeError(err.message);
    },
  });

  const syncMutation = useMutation({
    mutationFn: api.syncPortfolio,
    onSuccess: (result) => {
      setSyncResult(result);
      queryClient.invalidateQueries({ queryKey: ['portfolio-buildings'] });
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setPendingFile(file);
      setUploadResult(null);
      setAnalyzeError(null);
      analyzeMutation.mutate(file);
      e.target.value = '';
    }
  };

  const updateMappingDraft = (index: number, canonical: string) => {
    setMappingDraft((prev) => prev.map((d, i) => i === index ? { ...d, canonical_field: canonical, confidence: canonical ? 100 : 0 } : d));
  };

  const handleUploadWithoutSaving = () => {
    if (!pendingFile) return;
    const mapping: Record<string, string> = {};
    for (const d of mappingDraft) {
      if (d.canonical_field) mapping[d.source_column] = d.canonical_field;
    }
    uploadWithMappingMutation.mutate({ file: pendingFile, mapping });
  };

  const mdConfidenceColor = (c: number) => {
    if (c >= 85) return 'var(--success)';
    if (c >= 60) return 'var(--warning)';
    return 'var(--danger)';
  };

  const handleDownloadTemplate = () => {
    const header = 'unit_id;street_address;city;zip_code;tenant_id;tenant_name;tenant_email;tenant_phone\n';
    const blob = new Blob([header], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'master_data_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const totalPages = data ? Math.ceil(data.total / data.page_size) : 0;

  // Detect merge candidates: buildings with matching normalized addresses
  const mergeCandidates = (() => {
    if (!data?.items || data.items.length < 2) return [];
    const normalize = (addr: string) => addr.toLowerCase().replace(/\s+/g, ' ').trim();
    const byAddr = new Map<string, PortfolioBuildingRecord[]>();
    for (const b of data.items) {
      if (b.address.startsWith('Unknown')) continue;
      const key = normalize(b.address);
      const arr = byAddr.get(key) ?? [];
      arr.push(b);
      byAddr.set(key, arr);
    }
    return [...byAddr.values()].filter((arr) => arr.length > 1);
  })();

  return (
    <div
      className="rounded-xl border p-5"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Database size={18} style={{ color: 'var(--accent)' }} />
          <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
            Portfolio Master Data
          </h2>
          {data && (
            <span className="text-xs px-2 py-0.5 rounded-full" style={{ backgroundColor: 'rgba(0, 242, 255, 0.1)', color: 'var(--accent)' }}>
              {data.total} buildings
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {!readOnly && (
            <button
              onClick={() => syncMutation.mutate()}
              disabled={syncMutation.isPending}
              className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
            >
              <RefreshCw size={14} className={syncMutation.isPending ? 'animate-spin' : ''} />
              {syncMutation.isPending ? 'Syncing...' : 'Sync Portfolio'}
            </button>
          )}
          {!readOnly && (
            <button
              onClick={() => setShowMerge(true)}
              className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
              style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
            >
              <Merge size={14} />
              Merge
            </button>
          )}
          {!readOnly && (
            <>
              <button
                onClick={handleDownloadTemplate}
                className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
                style={{ backgroundColor: 'var(--bg-secondary)', color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
              >
                <Download size={14} />
                Template
              </button>
              <label
                className="px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
                style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
              >
                <Upload size={14} />
                {uploadMutation.isPending ? 'Uploading...' : 'Upload CSV'}
                <input
                  type="file"
                  accept=".csv,text/csv,text/plain,application/csv,application/vnd.ms-excel"
                  className="hidden"
                  onChange={handleFileChange}
                  disabled={uploadMutation.isPending}
                />
              </label>
            </>
          )}
        </div>
      </div>

      <p className="text-xs mb-4" style={{ color: 'var(--text-muted)' }}>
        Upload Stammdaten (Objekt-/Einheitenliste) to enrich buildings with real addresses and tenant information. Click a row to manage ERP aliases.
      </p>

      {/* Merge candidates banner */}
      {mergeCandidates.length > 0 && !readOnly && (
        <div
          className="rounded-lg p-3 mb-4 flex items-start gap-2"
          style={{ backgroundColor: 'rgba(255, 171, 0, 0.1)', border: '1px solid rgba(255, 171, 0, 0.3)' }}
        >
          <AlertTriangle size={14} style={{ color: '#FFAB00', flexShrink: 0, marginTop: 1 }} />
          <div className="text-xs" style={{ color: 'var(--text-primary)' }}>
            <span className="font-medium">{mergeCandidates.length} potential duplicate(s) detected</span> — buildings with matching addresses that may need merging:{' '}
            {mergeCandidates.map((group, i) => (
              <span key={i}>
                {i > 0 && '; '}
                {group.map((b) => b.erp_id).join(' + ')}
              </span>
            ))}
            <button
              onClick={() => setShowMerge(true)}
              className="ml-2 underline cursor-pointer"
              style={{ color: 'var(--accent)' }}
            >
              Review & Merge
            </button>
          </div>
        </div>
      )}

      {/* Upload result banner */}
      {uploadResult && (
        <div
          className="rounded-lg p-3 mb-4 flex items-start justify-between"
          style={{
            backgroundColor: uploadResult.errors.length > 0 ? 'rgba(255, 171, 0, 0.1)' : 'rgba(52, 199, 89, 0.1)',
            border: `1px solid ${uploadResult.errors.length > 0 ? 'rgba(255, 171, 0, 0.3)' : 'rgba(52, 199, 89, 0.3)'}`,
          }}
        >
          <div className="text-xs" style={{ color: 'var(--text-primary)' }}>
            <span className="font-medium">Upload complete:</span>{' '}
            {uploadResult.created} created, {uploadResult.updated} updated
            {uploadResult.buildings_created > 0 && <>, {uploadResult.buildings_created} buildings added</>}
            {uploadResult.buildings_enriched > 0 && <>, {uploadResult.buildings_enriched} buildings enriched</>}
            {uploadResult.errors.length > 0 && (
              <span style={{ color: 'var(--warning)' }}> — {uploadResult.errors.length} error(s)</span>
            )}
          </div>
          <button onClick={() => setUploadResult(null)} className="cursor-pointer" style={{ color: 'var(--text-muted)' }}>
            <X size={14} />
          </button>
        </div>
      )}

      {/* Sync result banner */}
      {syncResult && (
        <div
          className="rounded-lg p-3 mb-4 flex items-start justify-between"
          style={{
            backgroundColor: 'rgba(52, 199, 89, 0.1)',
            border: '1px solid rgba(52, 199, 89, 0.3)',
          }}
        >
          <div className="text-xs" style={{ color: 'var(--text-primary)' }}>
            <span className="font-medium">Portfolio synced:</span>{' '}
            {syncResult.buildings_synced} buildings updated, {syncResult.units_created} unit entries created
          </div>
          <button onClick={() => setSyncResult(null)} className="cursor-pointer" style={{ color: 'var(--text-muted)' }}>
            <X size={14} />
          </button>
        </div>
      )}

      {syncMutation.isError && (
        <div
          className="rounded-lg p-3 mb-4 text-xs"
          style={{ backgroundColor: 'rgba(255, 59, 48, 0.1)', border: '1px solid rgba(255, 59, 48, 0.3)', color: 'var(--danger)' }}
        >
          Sync failed: {(syncMutation.error as Error).message}
        </div>
      )}

      {uploadMutation.isError && (
        <div
          className="rounded-lg p-3 mb-4 text-xs"
          style={{ backgroundColor: 'rgba(255, 59, 48, 0.1)', border: '1px solid rgba(255, 59, 48, 0.3)', color: 'var(--danger)' }}
        >
          Upload failed: {(uploadMutation.error as Error).message}
        </div>
      )}

      {/* Schema Handshake — column mapping UI */}
      {analyzeResult && mappingDraft.length > 0 && (
        <div className="rounded-lg border p-4 mb-4" style={{ borderColor: 'var(--accent)', backgroundColor: 'rgba(0, 242, 255, 0.03)' }}>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Columns size={14} style={{ color: 'var(--accent)' }} />
              <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                Map Columns
              </span>
              {pendingFile && (
                <span className="text-xs px-1.5 py-0.5 rounded" style={{ backgroundColor: 'var(--bg-primary)', color: 'var(--text-muted)' }}>
                  {pendingFile.name}
                </span>
              )}
            </div>
            <button className="p-1 cursor-pointer" onClick={() => { setAnalyzeResult(null); setMappingDraft([]); setPendingFile(null); }}>
              <X size={14} style={{ color: 'var(--text-muted)' }} />
            </button>
          </div>
          <p className="text-xs mb-3" style={{ color: 'var(--text-secondary)' }}>
            Some columns could not be auto-detected. Review and adjust the mappings below, then upload.
          </p>
          <div className="space-y-1.5">
            {mappingDraft.map((d, i) => (
              <div key={i} className="flex items-center gap-2 text-sm py-1">
                <span className="w-36 truncate flex-shrink-0 font-mono text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {d.source_column}
                </span>
                <span style={{ color: 'var(--text-muted)' }}>→</span>
                <select
                  value={d.canonical_field}
                  onChange={(e) => updateMappingDraft(i, e.target.value)}
                  className="flex-1 text-xs py-1.5 px-2 rounded appearance-none"
                  style={{
                    backgroundColor: 'var(--bg-primary)',
                    border: `1px solid ${d.canonical_field ? 'var(--accent)' : 'var(--border)'}`,
                    color: d.canonical_field ? 'var(--text-primary)' : 'var(--text-muted)',
                    backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='none' stroke='%23888' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m3 5 3 3 3-3'/%3E%3C/svg%3E")`,
                    backgroundRepeat: 'no-repeat',
                    backgroundPosition: 'right 8px center',
                    paddingRight: '24px',
                  }}
                >
                  <option value="" style={{ backgroundColor: '#0A1018', color: '#888' }}>— skip —</option>
                  {MASTER_DATA_CANONICAL_OPTIONS.filter(Boolean).map((opt) => (
                    <option key={opt} value={opt} style={{ backgroundColor: '#0A1018', color: '#e0e0e0' }}>{opt}</option>
                  ))}
                </select>
                {d.confidence > 0 && (
                  <span className="text-[10px] font-medium w-8 text-right flex-shrink-0" style={{ color: mdConfidenceColor(d.confidence) }}>
                    {d.confidence.toFixed(0)}%
                  </span>
                )}
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between mt-3 pt-3" style={{ borderTop: '1px solid var(--border)' }}>
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {mappingDraft.filter((d) => d.canonical_field !== '').length} of {mappingDraft.length} columns mapped
            </span>
            <div className="flex items-center gap-2">
              <button
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-md cursor-pointer transition-opacity"
                style={{
                  backgroundColor: 'var(--bg-secondary)',
                  color: 'var(--text-secondary)',
                  border: '1px solid var(--border)',
                  opacity: uploadWithMappingMutation.isPending || mappingDraft.every((d) => !d.canonical_field) ? 0.5 : 1,
                }}
                onClick={handleUploadWithoutSaving}
                disabled={uploadWithMappingMutation.isPending || mappingDraft.every((d) => !d.canonical_field)}
              >
                {uploadWithMappingMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Upload size={12} />}
                Upload Without Saving
              </button>
              <button
                className="flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-md cursor-pointer transition-opacity"
                style={{
                  backgroundColor: 'var(--success)',
                  color: '#fff',
                  opacity: confirmAndUploadMutation.isPending || mappingDraft.every((d) => !d.canonical_field) ? 0.5 : 1,
                }}
                onClick={() => confirmAndUploadMutation.mutate()}
                disabled={confirmAndUploadMutation.isPending || mappingDraft.every((d) => !d.canonical_field)}
              >
                {confirmAndUploadMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Check size={12} />}
                Save Mappings & Upload
              </button>
            </div>
          </div>
        </div>
      )}

      {analyzeError && (
        <div className="rounded-lg p-3 mb-4 flex items-center gap-2" style={{ backgroundColor: 'rgba(255, 59, 48, 0.05)', border: '1px solid rgba(255, 59, 48, 0.2)' }}>
          <AlertTriangle size={14} style={{ color: 'var(--danger)' }} />
          <span className="text-xs" style={{ color: 'var(--danger)' }}>{analyzeError}</span>
        </div>
      )}

      {(analyzeMutation.isPending) && (
        <div className="rounded-lg p-3 mb-4 flex items-center gap-2" style={{ backgroundColor: 'rgba(0, 242, 255, 0.05)', border: '1px solid rgba(0, 242, 255, 0.2)' }}>
          <Loader2 size={14} className="animate-spin" style={{ color: 'var(--accent)' }} />
          <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>Analyzing CSV columns...</span>
        </div>
      )}

      {/* Search */}
      <div className="relative mb-3">
        <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-muted)' }} />
        <input
          type="text"
          placeholder="Search by ERP ID or address..."
          value={search}
          onChange={(e) => { setSearch(e.target.value); setPage(1); setDebouncedSearch(e.target.value); }}
          className="w-full pl-9 pr-3 py-2 text-xs rounded-lg"
          style={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
        />
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-xs" style={{ color: 'var(--text-primary)' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid var(--border)' }}>
              <th className="w-6"></th>
              <th className="text-left py-2 px-2 font-medium" style={{ color: 'var(--text-muted)' }}>ERP ID</th>
              <th className="text-left py-2 px-2 font-medium" style={{ color: 'var(--text-muted)' }}>ERP Aliases</th>
              <th className="text-left py-2 px-2 font-medium" style={{ color: 'var(--text-muted)' }}>Address</th>
              <th className="text-right py-2 px-2 font-medium" style={{ color: 'var(--text-muted)' }}>Units</th>
              <th className="text-right py-2 px-2 font-medium" style={{ color: 'var(--text-muted)' }}>Tenants</th>
              <th className="text-center py-2 px-2 font-medium" style={{ color: 'var(--text-muted)' }}>Stammdaten</th>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr><td colSpan={7} className="py-8 text-center" style={{ color: 'var(--text-muted)' }}>
                <Loader2 size={16} className="animate-spin inline-block" /> Loading...
              </td></tr>
            ) : !data?.items.length ? (
              <tr><td colSpan={7} className="py-8 text-center" style={{ color: 'var(--text-muted)' }}>
                No buildings found.
              </td></tr>
            ) : data.items.map((item) => {
              const isExpanded = expandedId === item.building_id;
              const aliasLabels = item.erp_aliases
                .map((a) => a.erp_id)
                .filter((id) => id !== item.erp_id);
              return (
                <Fragment key={item.building_id}>
                  <tr
                    onClick={() => setExpandedId(isExpanded ? null : item.building_id)}
                    className="cursor-pointer hover:opacity-80"
                    style={{ borderBottom: isExpanded ? undefined : '1px solid var(--border)' }}
                  >
                    <td className="py-2 pl-2" style={{ color: 'var(--text-muted)' }}>
                      {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    </td>
                    <td className="py-2 px-2 font-mono">{item.erp_id}</td>
                    <td className="py-2 px-2">
                      {aliasLabels.length > 0 ? (
                        <span className="font-mono text-[10px]" style={{ color: 'var(--text-secondary)' }}>
                          {aliasLabels.join(', ')}
                        </span>
                      ) : (
                        <span className="text-[10px]" style={{ color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                    <td className="py-2 px-2">{item.address}</td>
                    <td className="py-2 px-2 text-right">{item.unit_count || '—'}</td>
                    <td className="py-2 px-2 text-right">{item.units_with_tenant || '—'}</td>
                    <td className="py-2 px-2 text-center">
                      {item.has_master_data ? (
                        <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium"
                          style={{ backgroundColor: 'rgba(52, 199, 89, 0.15)', color: '#34C759' }}>
                          <Check size={10} /> Enriched
                        </span>
                      ) : (
                        <span className="text-[10px]" style={{ color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                  </tr>
                  {isExpanded && <ExpandedBuildingRow item={item} readOnly={readOnly} />}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between mt-3">
          <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
            {data?.total} buildings — page {page} of {totalPages}
          </span>
          <div className="flex gap-1">
            <button
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              className="px-2 py-1 text-xs rounded cursor-pointer disabled:opacity-40"
              style={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-secondary)' }}
            >
              Prev
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage(page + 1)}
              className="px-2 py-1 text-xs rounded cursor-pointer disabled:opacity-40"
              style={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)', color: 'var(--text-secondary)' }}
            >
              Next
            </button>
          </div>
        </div>
      )}

      {showMerge && data?.items && (
        <MergeModal buildings={data.items} onClose={() => setShowMerge(false)} />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Section 2: Column Mappings                                         */
/* ------------------------------------------------------------------ */

const CANONICAL_OPTIONS = [
  '', 'ticket_id', 'building_id', 'unit_id', 'description', 'category',
  'created_at', 'status', 'address', 'reporter_name', 'reporter_phone',
  'reporter_email', 'tenant_id', 'vendor_id', 'cost',
];

type DraftMapping = { source_column: string; canonical_field: string; confidence: number };

function ColumnMappingsSection() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [analyzeResult, setAnalyzeResult] = useState<AnalyzeResponse | null>(null);
  const [analyzeError, setAnalyzeError] = useState<string | null>(null);
  const [draft, setDraft] = useState<DraftMapping[]>([]);

  const { data: mappings, isLoading } = useQuery({
    queryKey: ['custom-mappings'],
    queryFn: () => api.getCustomMappings(),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteCustomMapping(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['custom-mappings'] }),
  });

  const analyzeMutation = useMutation({
    mutationFn: (file: File) => api.analyzeColumns(file),
    onSuccess: (data) => {
      setAnalyzeResult(data);
      setAnalyzeError(null);
      // Build editable draft from all columns
      const rows: DraftMapping[] = [
        ...data.auto_mapped.map((m) => ({ source_column: m.source_column, canonical_field: m.canonical_field, confidence: m.confidence })),
        ...data.needs_confirmation.map((m) => ({ source_column: m.source_column, canonical_field: m.canonical_field, confidence: m.confidence })),
        ...data.unmatched.map((col) => ({ source_column: col, canonical_field: '', confidence: 0 })),
      ];
      setDraft(rows);
    },
    onError: (err: Error) => {
      setAnalyzeError(err.message);
      setAnalyzeResult(null);
      setDraft([]);
    },
  });

  const confirmMutation = useMutation({
    mutationFn: () => {
      if (!analyzeResult) throw new Error('No analysis result');
      const toSave = draft.filter((d) => d.canonical_field !== '');
      if (toSave.length === 0) throw new Error('No mappings to save');
      return api.confirmMappings({
        erp_system_hint: analyzeResult.erp_system !== 'unknown' ? analyzeResult.erp_system : null,
        mappings: toSave.map((m) => ({ source_column: m.source_column, canonical_field: m.canonical_field })),
      });
    },
    onSuccess: () => {
      setAnalyzeResult(null);
      setDraft([]);
      queryClient.invalidateQueries({ queryKey: ['custom-mappings'] });
    },
    onError: (err: Error) => {
      setAnalyzeError(err.message);
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (f) analyzeMutation.mutate(f);
    if (e.target) e.target.value = '';
  };

  const updateDraft = (index: number, canonical: string) => {
    setDraft((prev) => prev.map((d, i) => i === index ? { ...d, canonical_field: canonical, confidence: canonical ? 100 : 0 } : d));
  };

  const confidenceColor = (c: number) => {
    if (c >= 85) return 'var(--success)';
    if (c >= 60) return 'var(--warning)';
    return 'var(--danger)';
  };

  return (
    <div className="rounded-xl border" style={{ borderColor: 'var(--border)', backgroundColor: 'var(--bg-card)' }}>
      <div className="p-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Columns size={16} style={{ color: 'var(--accent)' }} />
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Ticket CSV Column Mappings</h2>
          </div>
          <button
          className="flex items-center gap-1.5 px-3 py-1.5 text-sm rounded-md cursor-pointer"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          onClick={() => fileInputRef.current?.click()}
          disabled={analyzeMutation.isPending}
        >
          {analyzeMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
          Analyze New File
        </button>
        <input ref={fileInputRef} type="file" accept=".csv" className="hidden" onChange={handleFileChange} />
        </div>
        <p className="mt-2 text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
          For <strong>ticket &amp; maintenance CSVs</strong> from unrecognized ERP systems.<br />
          Upload a file to auto-detect column mappings (e.g. which column is the ticket ID, building, category, etc.).
          Tenant info is handled separately via <strong>Master Data</strong> above.
        </p>
      </div>

      {/* Analysis result — editable draft */}
      {analyzeResult && draft.length > 0 && (
        <div className="p-4 border-b" style={{ borderColor: 'var(--border)', backgroundColor: 'rgba(0, 242, 255, 0.03)' }}>
          <div className="flex items-center justify-between mb-3">
            <span className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
              Review Mappings
              {analyzeResult.erp_system && analyzeResult.erp_system !== 'unknown' && (
                <span className="text-xs ml-2 px-1.5 py-0.5 rounded" style={{ backgroundColor: 'var(--bg-primary)', color: 'var(--text-muted)' }}>
                  {analyzeResult.erp_system}
                </span>
              )}
            </span>
            <button className="p-1 cursor-pointer" onClick={() => { setAnalyzeResult(null); setDraft([]); }}>
              <X size={14} style={{ color: 'var(--text-muted)' }} />
            </button>
          </div>
          <div className="space-y-1.5">
            {draft.map((d, i) => (
              <div key={i} className="flex items-center gap-2 text-sm py-1">
                <span className="w-36 truncate flex-shrink-0 font-mono text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {d.source_column}
                </span>
                <span style={{ color: 'var(--text-muted)' }}>→</span>
                <select
                  value={d.canonical_field}
                  onChange={(e) => updateDraft(i, e.target.value)}
                  className="flex-1 text-xs py-1.5 px-2 rounded appearance-none"
                  style={{
                    backgroundColor: 'var(--bg-primary)',
                    border: `1px solid ${d.canonical_field ? 'var(--accent)' : 'var(--border)'}`,
                    color: d.canonical_field ? 'var(--text-primary)' : 'var(--text-muted)',
                    backgroundImage: `url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='none' stroke='%23888' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m3 5 3 3 3-3'/%3E%3C/svg%3E")`,
                    backgroundRepeat: 'no-repeat',
                    backgroundPosition: 'right 8px center',
                    paddingRight: '24px',
                  }}
                >
                  <option value="" style={{ backgroundColor: '#0A1018', color: '#888' }}>— skip —</option>
                  {CANONICAL_OPTIONS.filter(Boolean).map((opt) => (
                    <option key={opt} value={opt} style={{ backgroundColor: '#0A1018', color: '#e0e0e0' }}>{opt}</option>
                  ))}
                </select>
                {d.confidence > 0 && (
                  <span className="text-[10px] font-medium w-8 text-right flex-shrink-0" style={{ color: confidenceColor(d.confidence) }}>
                    {d.confidence.toFixed(0)}%
                  </span>
                )}
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between mt-3 pt-3" style={{ borderTop: '1px solid var(--border)' }}>
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {draft.filter((d) => d.canonical_field !== '').length} of {draft.length} columns mapped
            </span>
            <button
              className="flex items-center gap-1.5 px-3 py-1.5 text-sm rounded-md cursor-pointer transition-opacity"
              style={{
                backgroundColor: 'var(--success)',
                color: '#fff',
                opacity: confirmMutation.isPending || draft.every((d) => !d.canonical_field) ? 0.5 : 1,
                cursor: draft.every((d) => !d.canonical_field) ? 'not-allowed' : 'pointer',
              }}
              onClick={() => confirmMutation.mutate()}
              disabled={confirmMutation.isPending || draft.every((d) => !d.canonical_field)}
            >
              {confirmMutation.isPending ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />}
              Save Mappings
            </button>
          </div>
        </div>
      )}

      {analyzeError && (
        <div className="p-3 border-b" style={{ borderColor: 'var(--border)', backgroundColor: 'rgba(255, 59, 48, 0.05)' }}>
          <div className="flex items-center gap-2">
            <AlertTriangle size={14} style={{ color: 'var(--danger)' }} />
            <span className="text-sm" style={{ color: 'var(--danger)' }}>{analyzeError}</span>
          </div>
        </div>
      )}

      {/* Saved mappings table */}
      {isLoading ? (
        <div className="p-8 text-center">
          <Loader2 size={20} className="animate-spin mx-auto" style={{ color: 'var(--text-muted)' }} />
        </div>
      ) : !mappings || mappings.length === 0 ? (
        <div className="p-8 text-center">
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
            No saved column mappings. Use "Analyze New File" to detect mappings from a CSV.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border)' }}>
                <th className="text-left py-2 px-3 font-medium text-xs" style={{ color: 'var(--text-muted)' }}>ERP System</th>
                <th className="text-left py-2 px-3 font-medium text-xs" style={{ color: 'var(--text-muted)' }}>Source Column</th>
                <th className="text-left py-2 px-3 font-medium text-xs" style={{ color: 'var(--text-muted)' }}>Canonical Field</th>
                <th className="text-left py-2 px-3 font-medium text-xs" style={{ color: 'var(--text-muted)' }}>Confidence</th>
                <th className="w-10"></th>
              </tr>
            </thead>
            <tbody>
              {mappings.map((m) => (
                <tr key={m.id} className="border-b last:border-b-0" style={{ borderColor: 'var(--border)' }}>
                  <td className="py-2 px-3" style={{ color: 'var(--text-secondary)' }}>
                    {m.erp_system_hint ?? '-'}
                  </td>
                  <td className="py-2 px-3 font-mono text-xs" style={{ color: 'var(--text-primary)' }}>
                    {m.source_column}
                  </td>
                  <td className="py-2 px-3 font-medium" style={{ color: 'var(--text-primary)' }}>
                    {m.canonical_field}
                  </td>
                  <td className="py-2 px-3">
                    <span className="text-xs font-medium" style={{ color: confidenceColor(m.confidence) }}>
                      {m.confidence.toFixed(0)}%
                    </span>
                  </td>
                  <td className="py-2 px-3">
                    <button
                      className="p-1 rounded hover:bg-[var(--bg-primary)] transition-colors cursor-pointer"
                      onClick={() => deleteMutation.mutate(m.id)}
                      disabled={deleteMutation.isPending}
                    >
                      <Trash2 size={12} style={{ color: 'var(--danger)' }} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main ERP Mapping Page                                              */
/* ------------------------------------------------------------------ */

export function ERPMappingPage() {
  const { isPlatformUser } = usePlatform();

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>ERP Mapping Manager</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Manage portfolio master data, cross-ERP building aliases, and column mappings
        </p>
      </div>

      <MasterDataSection readOnly={isPlatformUser} />
      <ColumnMappingsSection />
    </div>
  );
}
