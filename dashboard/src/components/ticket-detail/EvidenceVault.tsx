import { useState } from 'react';
import { Camera, Droplets, MessageSquare, X, Bell, ShieldCheck, MapPin, ArrowDown, CheckCircle, AlertTriangle } from 'lucide-react';
import { MapContainer, TileLayer, CircleMarker } from 'react-leaflet';
import type { InspectionEvidence } from '@/types/api';
import { parseUTC } from '@/lib/utils';
import { QuickTaskModal } from '@/components/QuickTaskModal';
import type { TicketContext } from '@/components/QuickTaskModal';

interface EvidenceVaultProps {
  inspections: InspectionEvidence[];
  buildingId: string;
  buildingAddress: string;
  ticketContext?: TicketContext;
  buildingLatitude?: number | null;
  buildingLongitude?: number | null;
  readOnly?: boolean;
}

function formatUTCTimestamp(iso: string): string {
  const d = parseUTC(iso);
  return d.toISOString().replace('T', ' ').slice(0, 19) + ' UTC';
}

function LastVerifiedBadge({ inspections }: { inspections: InspectionEvidence[] }) {
  if (inspections.length === 0) return null;
  const latest = inspections.reduce((a, b) =>
    parseUTC(a.created_at) > parseUTC(b.created_at) ? a : b
  );

  return (
    <div
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium"
      style={{ backgroundColor: 'rgba(0,200,83,0.15)', color: 'var(--success)' }}
    >
      <ShieldCheck size={12} />
      <span>Last Verified:</span>
      <span style={{ fontFamily: "'JetBrains Mono', monospace" }}>
        {formatUTCTimestamp(latest.created_at)}
      </span>
    </div>
  );
}

function BuildingGeotagSnippet({
  lat,
  lng,
  inspections,
}: {
  lat: number;
  lng: number;
  inspections: InspectionEvidence[];
}) {
  const geotaggedInspections = inspections.filter(
    (insp) => insp.latitude != null && insp.longitude != null
  );

  return (
    <div className="space-y-2">
      <h4
        className="text-sm font-medium flex items-center gap-2"
        style={{ color: 'var(--text-secondary)' }}
      >
        <MapPin size={14} /> Evidence Location
      </h4>
      <div
        className="rounded-lg border overflow-hidden"
        style={{ borderColor: 'var(--border)', height: 200 }}
      >
        <MapContainer
          center={[lat, lng]}
          zoom={16}
          scrollWheelZoom={false}
          dragging={false}
          zoomControl={false}
          attributionControl={false}
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          {/* Building marker */}
          <CircleMarker
            center={[lat, lng]}
            radius={8}
            pathOptions={{ color: '#00F2FF', fillColor: '#00F2FF', fillOpacity: 0.6, weight: 2 }}
          />
          {/* Inspection geotag markers */}
          {geotaggedInspections.map((insp) => (
            <CircleMarker
              key={insp.id}
              center={[insp.latitude!, insp.longitude!]}
              radius={5}
              pathOptions={{ color: '#00C853', fillColor: '#00C853', fillOpacity: 0.8, weight: 2 }}
            />
          ))}
        </MapContainer>
      </div>
      <div
        className="text-xs px-1 space-y-0.5"
        style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}
      >
        <div>Building: {lat.toFixed(6)}, {lng.toFixed(6)}</div>
        {geotaggedInspections.length > 0 && (
          <div style={{ color: 'var(--success)' }}>
            {geotaggedInspections.length} geotagged inspection{geotaggedInspections.length !== 1 ? 's' : ''}
          </div>
        )}
      </div>
    </div>
  );
}

function PhotoCarousel({
  inspections,
  buildingId,
  buildingAddress,
  ticketContext,
  readOnly,
}: {
  inspections: InspectionEvidence[];
  buildingId: string;
  buildingAddress: string;
  ticketContext?: TicketContext;
  readOnly?: boolean;
}) {
  const [selectedPhoto, setSelectedPhoto] = useState<string | null>(null);
  const [showTaskModal, setShowTaskModal] = useState(false);

  const allPhotos = inspections.flatMap((insp) =>
    (insp.photo_urls ?? []).map((url) => ({
      url,
      timestamp: formatUTCTimestamp(insp.created_at),
    }))
  );

  if (allPhotos.length === 0) {
    return (
      <>
        <div
          className="flex flex-col gap-3 px-4 py-6 rounded-lg"
          style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
        >
          <div className="flex items-center gap-3">
            <Camera size={20} style={{ color: 'var(--text-muted)' }} />
            <span className="text-sm" style={{ color: 'var(--text-muted)' }}>
              Awaiting Caretaker Upload
            </span>
          </div>
          {!readOnly && (
            <button
              onClick={() => setShowTaskModal(true)}
              className="self-start flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium cursor-pointer transition-colors"
              style={{
                backgroundColor: 'rgba(255,171,0,0.15)',
                color: 'var(--warning)',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.backgroundColor = 'rgba(255,171,0,0.25)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'rgba(255,171,0,0.15)';
              }}
            >
              <Bell size={14} />
              Send Reminder
            </button>
          )}
        </div>

        {!readOnly && showTaskModal && (
          <QuickTaskModal
            buildingId={buildingId}
            buildingAddress={buildingAddress}
            ticketContext={ticketContext}
            onClose={() => setShowTaskModal(false)}
            onSent={() => setShowTaskModal(false)}
          />
        )}
      </>
    );
  }

  const useGrid = allPhotos.length >= 4;

  return (
    <>
      <div className={useGrid ? 'grid grid-cols-2 gap-3' : 'flex gap-3 overflow-x-auto pb-2'}>
        {allPhotos.map((photo, i) => (
          <button
            key={i}
            onClick={() => setSelectedPhoto(photo.url)}
            className="rounded-lg overflow-hidden border transition-transform hover:scale-105"
            style={{ borderColor: 'var(--border)', ...(useGrid ? {} : { flexShrink: 0 }) }}
          >
            <img
              src={photo.url}
              alt={`Evidence ${i + 1}`}
              className={useGrid ? 'w-full h-32 object-cover' : 'w-28 h-20 object-cover'}
            />
            <div
              className="text-xs px-2 py-1"
              style={{ color: 'var(--text-muted)', backgroundColor: 'var(--bg-card)', fontFamily: "'JetBrains Mono', monospace", fontSize: 10 }}
            >
              {photo.timestamp}
            </div>
          </button>
        ))}
      </div>

      {/* Modal */}
      {selectedPhoto && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: 'rgba(0,0,0,0.8)', animation: 'fadeIn 0.2s ease-out' }}
          onClick={() => setSelectedPhoto(null)}
        >
          <button
            className="absolute top-4 right-4 p-2 rounded-full"
            style={{ backgroundColor: 'var(--bg-card)', color: 'var(--text-primary)' }}
            onClick={() => setSelectedPhoto(null)}
          >
            <X size={20} />
          </button>
          <img src={selectedPhoto} alt="Evidence full" className="max-w-full max-h-[80vh] rounded-lg" />
        </div>
      )}
    </>
  );
}

const ZONE_LABELS: Record<string, string> = {
  p1: 'Window area',
  p2: 'Ceiling corner',
  p3: 'Floor/baseboard',
};

function moistureColor(pct: number): string {
  if (pct >= 80) return 'var(--danger)';
  if (pct >= 60) return '#FF8C00';
  if (pct >= 40) return 'var(--warning)';
  return 'var(--success)';
}

function moistureBg(pct: number): string {
  if (pct >= 80) return 'rgba(248,113,113,0.15)';
  if (pct >= 60) return 'rgba(255,140,0,0.15)';
  if (pct >= 40) return 'rgba(255,171,0,0.15)';
  return 'rgba(0,200,83,0.15)';
}

function SensorLogsTable({ inspections }: { inspections: InspectionEvidence[] }) {
  // Extract moisture readings from survey metadata
  const moistureInspections = inspections.filter((insp) => {
    if (!insp.metadata_) return false;
    const r = insp.metadata_.readings ?? insp.metadata_.moisture_scan ?? insp.metadata_.moisture_reading;
    return r && typeof r === 'object';
  });

  // Also extract mold visual data
  const visualInspections = inspections.filter((insp) =>
    insp.metadata_?.mold_extent || insp.metadata_?.mold_color || insp.metadata_?.window_seal_condition
  );

  if (moistureInspections.length === 0 && visualInspections.length === 0) {
    return (
      <div
        className="flex items-center gap-3 px-4 py-6 rounded-lg"
        style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
      >
        <Droplets size={20} style={{ color: 'var(--text-muted)' }} />
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>
          Awaiting sensor data upload
        </span>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {/* Moisture Readings */}
      {moistureInspections.map((insp, idx) => {
        const readings = (insp.metadata_!.readings ?? insp.metadata_!.moisture_scan ?? insp.metadata_!.moisture_reading) as Record<string, number>;
        return (
          <div key={`m-${idx}`} className="rounded-lg border overflow-hidden" style={{ borderColor: 'var(--border)' }}>
            <div className="px-3 py-2 flex items-center justify-between" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
              <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Moisture Readings</span>
              <span className="text-xs" style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}>
                {formatUTCTimestamp(insp.created_at)}
              </span>
            </div>
            <div className="divide-y" style={{ borderColor: 'var(--border)' }}>
              {Object.entries(readings).map(([zone, value]) => {
                const pct = typeof value === 'number' ? value : parseFloat(String(value));
                if (isNaN(pct)) return null;
                const label = ZONE_LABELS[zone] || zone;
                return (
                  <div key={zone} className="flex items-center justify-between px-3 py-2">
                    <span className="text-sm" style={{ color: 'var(--text-secondary)' }}>{label}</span>
                    <div className="flex items-center gap-2">
                      <div className="w-24 h-2 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--border)' }}>
                        <div
                          className="h-full rounded-full transition-all"
                          style={{ width: `${Math.min(pct, 100)}%`, backgroundColor: moistureColor(pct) }}
                        />
                      </div>
                      <span
                        className="text-sm font-medium px-2 py-0.5 rounded"
                        style={{
                          backgroundColor: moistureBg(pct),
                          color: moistureColor(pct),
                          fontFamily: "'JetBrains Mono', monospace",
                          minWidth: 48,
                          textAlign: 'right',
                        }}
                      >
                        {pct}%
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}

      {/* Visual Inspection Summary */}
      {visualInspections.map((insp, idx) => {
        const extent = insp.metadata_?.mold_extent as string | undefined;
        const color = insp.metadata_?.mold_color as string | undefined;
        const sealCondition = insp.metadata_?.window_seal_condition as string | undefined;
        const ventilation = insp.metadata_?.ventilation_present;

        return (
          <div key={`v-${idx}`} className="rounded-lg border overflow-hidden" style={{ borderColor: 'var(--border)' }}>
            <div className="px-3 py-2 flex items-center justify-between" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
              <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Visual Assessment</span>
              <span className="text-xs" style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}>
                {formatUTCTimestamp(insp.created_at)}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-2 px-3 py-2.5 text-sm">
              {extent && (
                <>
                  <span style={{ color: 'var(--text-muted)' }}>Mold Extent</span>
                  <span className="capitalize font-medium" style={{ color: 'var(--text-primary)' }}>{extent.replace('_', ' ')}</span>
                </>
              )}
              {color && (
                <>
                  <span style={{ color: 'var(--text-muted)' }}>Mold Color</span>
                  <span className="capitalize font-medium" style={{ color: 'var(--text-primary)' }}>{color}</span>
                </>
              )}
              {sealCondition && (
                <>
                  <span style={{ color: 'var(--text-muted)' }}>Window Seal</span>
                  <span className="capitalize font-medium" style={{
                    color: sealCondition === 'good' ? 'var(--success)' :
                           sealCondition === 'worn' ? 'var(--warning)' : 'var(--danger)',
                  }}>{sealCondition.replace('_', ' ')}</span>
                </>
              )}
              {ventilation !== undefined && (
                <>
                  <span style={{ color: 'var(--text-muted)' }}>Ventilation</span>
                  <span style={{ color: ventilation ? 'var(--success)' : 'var(--danger)' }}>
                    {ventilation ? 'Present' : 'Not present'}
                  </span>
                </>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

const TENANT_METADATA_KEYS = ['tenant_statement', 'tenant_interview', 'tenant_notes'];

function getTenantEntries(inspections: InspectionEvidence[]): { timestamp: string; text: string }[] {
  const tenantKeywords = /mieter|bewohner|tenant|mieterin|interview|befragung|aussage|angabe/i;
  const entries: { timestamp: string; text: string }[] = [];

  for (const insp of inspections) {
    // Check notes for tenant keywords (legacy)
    if (insp.notes && tenantKeywords.test(insp.notes)) {
      entries.push({ timestamp: insp.created_at, text: insp.notes });
      continue; // Don't double-add from same inspection
    }
    // Check metadata for survey tenant fields
    if (insp.metadata_) {
      for (const key of TENANT_METADATA_KEYS) {
        const val = insp.metadata_[key];
        if (val && typeof val === 'string' && val.trim().length > 0) {
          entries.push({ timestamp: insp.created_at, text: val });
          break; // One entry per inspection
        }
      }
      // If tenant was marked as present but no statement text, show that
      if (insp.metadata_.tenant_present && !entries.some((e) => e.timestamp === insp.created_at)) {
        entries.push({ timestamp: insp.created_at, text: 'Tenant was present during inspection.' });
      }
    }
  }
  return entries;
}

function TenantSummary({ inspections }: { inspections: InspectionEvidence[] }) {
  const entries = getTenantEntries(inspections);

  if (entries.length === 0) {
    return (
      <div
        className="flex items-center gap-3 px-4 py-6 rounded-lg"
        style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
      >
        <MessageSquare size={20} style={{ color: 'var(--text-muted)' }} />
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>
          Awaiting tenant statement
        </span>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {entries.map((entry, i) => (
        <div key={i} className="px-4 py-3 rounded-lg" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
          <div className="text-xs mb-1" style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}>
            {formatUTCTimestamp(entry.timestamp)}
          </div>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
            {entry.text}
          </p>
        </div>
      ))}
    </div>
  );
}

function DeltaComparison({ inspections }: { inspections: InspectionEvidence[] }) {
  const baselines = inspections.filter(
    (i) => (i.inspection_type || 'baseline') === 'baseline'
  );
  const verifications = inspections.filter(
    (i) => i.inspection_type === 'verification'
  );

  if (verifications.length === 0) {
    if (baselines.length > 0) {
      return (
        <div
          className="flex items-center gap-3 px-4 py-4 rounded-lg"
          style={{ backgroundColor: 'rgba(255,214,0,0.08)', borderLeft: '3px solid #FFD600' }}
        >
          <AlertTriangle size={18} style={{ color: '#FFD600' }} />
          <span className="text-sm font-medium" style={{ color: '#FFD600' }}>
            Awaiting Post-Fix Verification
          </span>
        </div>
      );
    }
    return null;
  }

  // Extract moisture readings for comparison
  const getReadings = (insp: InspectionEvidence): Record<string, number> => {
    if (!insp.metadata_) return {};
    const raw = (insp.metadata_.readings ?? insp.metadata_.moisture_scan ?? insp.metadata_.moisture_reading) as Record<string, unknown> | undefined;
    if (!raw || typeof raw !== 'object') return {};
    const result: Record<string, number> = {};
    for (const [k, v] of Object.entries(raw)) {
      const n = typeof v === 'number' ? v : parseFloat(String(v));
      if (!isNaN(n)) result[k] = n;
    }
    return result;
  };

  const latestBaseline = baselines.length > 0 ? baselines[baselines.length - 1] : null;
  const latestVerification = verifications[verifications.length - 1];
  const preReadings = latestBaseline ? getReadings(latestBaseline) : {};
  const postReadings = getReadings(latestVerification);

  const allZones = [...new Set([...Object.keys(preReadings), ...Object.keys(postReadings)])];

  // Compute average delta
  let totalDelta = 0;
  let deltaCount = 0;
  for (const zone of allZones) {
    if (preReadings[zone] != null && postReadings[zone] != null) {
      totalDelta += postReadings[zone] - preReadings[zone];
      deltaCount++;
    }
  }
  const avgDelta = deltaCount > 0 ? totalDelta / deltaCount : null;
  const allBelowThreshold = Object.values(postReadings).every((v) => v <= 15);
  const verdict = avgDelta !== null && avgDelta < 0 && allBelowThreshold ? 'success' : avgDelta !== null && avgDelta < 0 ? 'improved' : 'critical';

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <h4 className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>
          Pre-Fix vs Post-Fix Delta
        </h4>
        <span
          className="px-2 py-0.5 rounded-full text-xs font-semibold"
          style={{
            backgroundColor: verdict === 'success' ? 'rgba(0,200,83,0.15)' : verdict === 'improved' ? 'rgba(255,171,0,0.15)' : 'rgba(255,59,48,0.15)',
            color: verdict === 'success' ? 'var(--success)' : verdict === 'improved' ? 'var(--warning)' : 'var(--danger)',
          }}
        >
          {verdict === 'success' ? 'Passed' : verdict === 'improved' ? 'Improved' : 'Critical'}
        </span>
      </div>

      <div className="rounded-lg border overflow-hidden" style={{ borderColor: 'var(--border)' }}>
        {/* Header */}
        <div className="grid grid-cols-4 px-3 py-2 text-xs font-medium" style={{ backgroundColor: 'rgba(255,255,255,0.03)', color: 'var(--text-muted)' }}>
          <span>Zone</span>
          <span className="text-right">Pre-Fix</span>
          <span className="text-right">Post-Fix</span>
          <span className="text-right">Delta</span>
        </div>

        {/* Rows */}
        {allZones.map((zone) => {
          const pre = preReadings[zone];
          const post = postReadings[zone];
          const delta = pre != null && post != null ? post - pre : null;
          const label = ZONE_LABELS[zone] || zone;

          return (
            <div key={zone} className="grid grid-cols-4 px-3 py-2 border-t text-sm" style={{ borderColor: 'var(--border)' }}>
              <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
              <span className="text-right font-mono" style={{ color: pre != null ? moistureColor(pre) : 'var(--text-muted)' }}>
                {pre != null ? `${pre}%` : '--'}
              </span>
              <span className="text-right font-mono" style={{ color: post != null ? moistureColor(post) : 'var(--text-muted)' }}>
                {post != null ? `${post}%` : '--'}
              </span>
              <span className="text-right font-mono font-semibold" style={{
                color: delta == null ? 'var(--text-muted)' : delta < 0 ? 'var(--success)' : 'var(--danger)',
              }}>
                {delta != null ? `${delta > 0 ? '+' : ''}${delta.toFixed(0)}%` : '--'}
              </span>
            </div>
          );
        })}

        {/* Summary row */}
        {avgDelta !== null && (
          <div className="grid grid-cols-4 px-3 py-2 border-t text-sm font-semibold" style={{ borderColor: 'var(--border)', backgroundColor: 'rgba(255,255,255,0.02)' }}>
            <span style={{ color: 'var(--text-secondary)' }}>Average</span>
            <span />
            <span />
            <span className="text-right flex items-center justify-end gap-1" style={{
              color: avgDelta < 0 ? 'var(--success)' : 'var(--danger)',
            }}>
              {avgDelta < 0 ? <CheckCircle size={12} /> : <AlertTriangle size={12} />}
              <ArrowDown size={12} style={{ transform: avgDelta > 0 ? 'rotate(180deg)' : undefined }} />
              {Math.abs(avgDelta).toFixed(0)}%
            </span>
          </div>
        )}
      </div>

      {/* Timestamps */}
      <div className="flex justify-between text-xs" style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}>
        {latestBaseline && <span>Baseline: {formatUTCTimestamp(latestBaseline.created_at)}</span>}
        <span>Verification: {formatUTCTimestamp(latestVerification.created_at)}</span>
      </div>
    </div>
  );
}

export function EvidenceVault({ inspections, buildingId, buildingAddress, ticketContext, buildingLatitude, buildingLongitude, readOnly }: EvidenceVaultProps) {
  return (
    <div
      id="evidence-vault"
      className="rounded-xl border p-5 space-y-6"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.3s ease-out both',
      }}
    >
      <div className="flex items-center justify-between flex-wrap gap-3">
        <h3 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
          Evidence Vault
        </h3>
        <LastVerifiedBadge inspections={inspections} />
      </div>

      <div id="photo-carousel" className="space-y-2">
        <h4
          className="text-sm font-medium flex items-center gap-2"
          style={{ color: 'var(--text-secondary)' }}
        >
          <Camera size={14} /> Photos
        </h4>
        <PhotoCarousel
          inspections={inspections}
          buildingId={buildingId}
          buildingAddress={buildingAddress}
          ticketContext={ticketContext}
          readOnly={readOnly}
        />
      </div>

      <div id="sensor-logs" className="space-y-2">
        <h4
          className="text-sm font-medium flex items-center gap-2"
          style={{ color: 'var(--text-secondary)' }}
        >
          <Droplets size={14} /> Sensor Logs
        </h4>
        <SensorLogsTable inspections={inspections} />
      </div>

      {/* Delta Comparison (shows when both baseline and verification exist) */}
      <DeltaComparison inspections={inspections} />

      <div id="tenant-statements" className="space-y-2">
        <h4
          className="text-sm font-medium flex items-center gap-2"
          style={{ color: 'var(--text-secondary)' }}
        >
          <MessageSquare size={14} /> Tenant Statements
        </h4>
        <TenantSummary inspections={inspections} />
      </div>

      {buildingLatitude != null && buildingLongitude != null && (
        <BuildingGeotagSnippet lat={buildingLatitude} lng={buildingLongitude} inspections={inspections} />
      )}
    </div>
  );
}
