import { useState } from 'react';
import { Camera, Droplets, MessageSquare, X } from 'lucide-react';
import type { InspectionEvidence } from '@/types/api';

interface EvidenceVaultProps {
  inspections: InspectionEvidence[];
}

function PhotoCarousel({ inspections }: { inspections: InspectionEvidence[] }) {
  const [selectedPhoto, setSelectedPhoto] = useState<string | null>(null);

  const allPhotos = inspections.flatMap(insp =>
    (insp.photo_urls ?? []).map(url => ({
      url,
      date: new Date(insp.created_at).toLocaleDateString('de-DE'),
    }))
  );

  if (allPhotos.length === 0) {
    return (
      <div className="flex items-center gap-3 px-4 py-6 rounded-lg" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
        <Camera size={20} style={{ color: 'var(--text-muted)' }} />
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>No photos available</span>
      </div>
    );
  }

  return (
    <>
      <div className="flex gap-3 overflow-x-auto pb-2">
        {allPhotos.map((photo, i) => (
          <button
            key={i}
            onClick={() => setSelectedPhoto(photo.url)}
            className="shrink-0 rounded-lg overflow-hidden border transition-transform hover:scale-105"
            style={{ borderColor: 'var(--border)' }}
          >
            <img src={photo.url} alt={`Evidence ${i + 1}`} className="w-28 h-20 object-cover" />
            <div className="text-xs px-2 py-1" style={{ color: 'var(--text-muted)', backgroundColor: 'var(--bg-card)' }}>
              {photo.date}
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

function SensorLogsTable({ inspections }: { inspections: InspectionEvidence[] }) {
  const rows = inspections
    .filter(insp => insp.metadata_)
    .map(insp => ({
      date: new Date(insp.created_at).toLocaleDateString('de-DE'),
      severity: (insp.metadata_?.severity as string) ?? '—',
      moisture: (insp.metadata_?.moisture_level as string) ?? '—',
      area: insp.metadata_?.area_sqm != null ? `${insp.metadata_.area_sqm} m²` : '—',
      type: (insp.metadata_?.mold_type as string) ?? '—',
      cost: insp.metadata_?.estimated_cost != null ? `€${insp.metadata_.estimated_cost}` : '—',
    }));

  if (rows.length === 0) {
    return (
      <div className="flex items-center gap-3 px-4 py-6 rounded-lg" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
        <Droplets size={20} style={{ color: 'var(--text-muted)' }} />
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>No sensor data recorded</span>
      </div>
    );
  }

  return (
    <div className="rounded-lg border overflow-x-auto" style={{ borderColor: 'var(--border)' }}>
      <table className="w-full text-sm min-w-[500px]">
        <thead>
          <tr style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
            {['Date', 'Severity', 'Moisture', 'Area', 'Type', 'Cost'].map(h => (
              <th key={h} className="text-left px-3 py-2 font-medium" style={{ color: 'var(--text-secondary)' }}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t" style={{ borderColor: 'var(--border)' }}>
              <td className="px-3 py-2" style={{ color: 'var(--text-primary)' }}>{row.date}</td>
              <td className="px-3 py-2">
                <span
                  className="px-2 py-0.5 rounded text-xs font-medium capitalize"
                  style={{
                    backgroundColor: row.severity === 'high' || row.severity === 'critical'
                      ? 'rgba(248,113,113,0.15)' : 'rgba(251,191,36,0.15)',
                    color: row.severity === 'high' || row.severity === 'critical'
                      ? 'var(--danger)' : 'var(--warning)',
                  }}
                >
                  {row.severity}
                </span>
              </td>
              <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{row.moisture}</td>
              <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{row.area}</td>
              <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{row.type}</td>
              <td className="px-3 py-2" style={{ color: 'var(--text-secondary)' }}>{row.cost}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TenantSummary({ inspections }: { inspections: InspectionEvidence[] }) {
  const tenantKeywords = /mieter|bewohner|tenant|mieterin|interview|befragung|aussage|angabe/i;
  const tenantNotes = inspections.filter(insp => insp.notes && tenantKeywords.test(insp.notes));

  if (tenantNotes.length === 0) {
    return (
      <div className="flex items-center gap-3 px-4 py-6 rounded-lg" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
        <MessageSquare size={20} style={{ color: 'var(--text-muted)' }} />
        <span className="text-sm" style={{ color: 'var(--text-muted)' }}>No tenant statements recorded</span>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      {tenantNotes.map((insp, i) => (
        <div key={i} className="px-4 py-3 rounded-lg" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
          <div className="text-xs mb-1" style={{ color: 'var(--text-muted)' }}>
            {new Date(insp.created_at).toLocaleDateString('de-DE')}
          </div>
          <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>{insp.notes}</p>
        </div>
      ))}
    </div>
  );
}

export function EvidenceVault({ inspections }: EvidenceVaultProps) {
  return (
    <div
      className="rounded-xl border p-5 space-y-6"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.3s ease-out both',
      }}
    >
      <h3 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>Evidence Vault</h3>

      <div className="space-y-2">
        <h4 className="text-sm font-medium flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
          <Camera size={14} /> Photos
        </h4>
        <PhotoCarousel inspections={inspections} />
      </div>

      <div className="space-y-2">
        <h4 className="text-sm font-medium flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
          <Droplets size={14} /> Sensor Logs
        </h4>
        <SensorLogsTable inspections={inspections} />
      </div>

      <div className="space-y-2">
        <h4 className="text-sm font-medium flex items-center gap-2" style={{ color: 'var(--text-secondary)' }}>
          <MessageSquare size={14} /> Tenant Statements
        </h4>
        <TenantSummary inspections={inspections} />
      </div>
    </div>
  );
}
