import { useState } from 'react';
import { FileText, Gavel } from 'lucide-react';
import type { InspectionEvidence } from '@/types/api';
import { parseUTC } from '@/lib/utils';

interface DecisionLogProps {
  inspections: InspectionEvidence[];
}

const DECISION_KEYWORDS = /beauftrag|angeordnet|geplant|maßnahme|repair|replace|escalat|genehmig|beauftragt|sanierung|austausch|reparatur/i;

type Tab = 'observations' | 'decisions';

interface LogEntry {
  date: string;
  inspectorId: string | null;
  notes: string;
}

export function DecisionLog({ inspections }: DecisionLogProps) {
  const [activeTab, setActiveTab] = useState<Tab>('observations');

  const allNotes: LogEntry[] = inspections
    .filter((insp) => insp.notes)
    .map((insp) => ({
      date: parseUTC(insp.created_at).toISOString().replace('T', ' ').slice(0, 19) + ' UTC',
      inspectorId: insp.inspector_id,
      notes: insp.notes!,
    }));

  const observations = allNotes.filter((e) => !DECISION_KEYWORDS.test(e.notes));
  const decisions = allNotes.filter((e) => DECISION_KEYWORDS.test(e.notes));
  const entries = activeTab === 'observations' ? observations : decisions;

  if (allNotes.length === 0) {
    return null;
  }

  return (
    <div
      id="decision-log"
      className="rounded-xl border p-5 space-y-4"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'slideUp 0.4s ease-out both',
      }}
    >
      <h3 className="text-lg font-semibold flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
        <FileText size={18} style={{ color: 'var(--text-secondary)' }} />
        Decision Log
      </h3>

      {/* Tabs */}
      <div className="flex gap-1 p-1 rounded-lg" style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}>
        <button
          onClick={() => setActiveTab('observations')}
          className="flex-1 px-3 py-1.5 rounded-md text-xs font-medium transition-colors cursor-pointer"
          style={{
            backgroundColor: activeTab === 'observations' ? 'var(--accent)' : 'transparent',
            color: activeTab === 'observations' ? '#fff' : 'var(--text-secondary)',
          }}
        >
          Observations ({observations.length})
        </button>
        <button
          onClick={() => setActiveTab('decisions')}
          className="flex-1 px-3 py-1.5 rounded-md text-xs font-medium transition-colors cursor-pointer"
          style={{
            backgroundColor: activeTab === 'decisions' ? 'var(--warning)' : 'transparent',
            color: activeTab === 'decisions' ? '#fff' : 'var(--text-secondary)',
          }}
        >
          <Gavel size={10} className="inline mr-1" style={{ verticalAlign: '-1px' }} />
          Decisions ({decisions.length})
        </button>
      </div>

      {/* Entries */}
      <div className="space-y-3">
        {entries.length === 0 ? (
          <div
            className="px-4 py-6 rounded-lg text-center"
            style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
          >
            <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
              {activeTab === 'decisions'
                ? 'No mitigation decisions recorded'
                : 'No observations recorded'}
            </p>
          </div>
        ) : (
          entries.map((entry, i) => (
            <div
              key={i}
              className="px-4 py-3 rounded-lg"
              style={{ backgroundColor: 'rgba(255,255,255,0.03)' }}
            >
              <div className="flex items-center gap-3 mb-1.5">
                <span
                  className="text-xs"
                  style={{ color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}
                >
                  {entry.date}
                </span>
                {entry.inspectorId && (
                  <span
                    className="text-xs px-1.5 py-0.5 rounded"
                    style={{ backgroundColor: 'rgba(255,255,255,0.05)', color: 'var(--text-muted)', fontFamily: "'JetBrains Mono', monospace" }}
                  >
                    {entry.inspectorId.slice(0, 8)}
                  </span>
                )}
              </div>
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                {entry.notes}
              </p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
