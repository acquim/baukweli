import { useState } from 'react';
import { AlertTriangle, Ghost, ClipboardCheck, ChevronDown, ChevronRight } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { MapBuilding } from '@/types/api';

interface AlertsFeedProps {
  buildings: MapBuilding[];
}

interface Alert {
  id: string;
  type: 'high_risk' | 'recurring' | 'no_inspection';
  icon: LucideIcon;
  message: string;
  color: string;
}

function computeAlerts(buildings: MapBuilding[]): Alert[] {
  const alerts: Alert[] = [];

  for (const b of buildings) {
    const shortAddr = b.address.split(',')[0];

    if (b.risk_score > 70) {
      alerts.push({
        id: `risk-${b.id}`,
        type: 'high_risk',
        icon: AlertTriangle,
        message: `High risk: ${shortAddr} (score ${b.risk_score})`,
        color: 'var(--danger)',
      });
    }

    if (b.ghost_ticket_count > 2) {
      alerts.push({
        id: `ghost-${b.id}`,
        type: 'recurring',
        icon: Ghost,
        message: `Recurring issues at ${shortAddr} (${b.ghost_ticket_count} ghost tickets)`,
        color: 'var(--warning)',
      });
    }

    if (!b.last_inspection_date) {
      alerts.push({
        id: `insp-${b.id}`,
        type: 'no_inspection',
        icon: ClipboardCheck,
        message: `No inspections recorded at ${shortAddr}`,
        color: 'var(--accent)',
      });
    } else {
      const daysSince = Math.floor(
        (Date.now() - new Date(b.last_inspection_date).getTime()) / (1000 * 60 * 60 * 24)
      );
      if (daysSince > 30) {
        alerts.push({
          id: `insp-${b.id}`,
          type: 'no_inspection',
          icon: ClipboardCheck,
          message: `No recent inspections at ${shortAddr} (${daysSince} days)`,
          color: 'var(--accent)',
        });
      }
    }
  }

  return alerts;
}

export function AlertsFeed({ buildings }: AlertsFeedProps) {
  const [expanded, setExpanded] = useState(true);
  const alerts = computeAlerts(buildings);

  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.5s both',
      }}
    >
      <button
        className="w-full flex items-center justify-between px-5 py-3 cursor-pointer"
        style={{ color: 'var(--text-primary)' }}
        onClick={() => setExpanded(!expanded)}
      >
        <span className="text-sm font-medium flex items-center gap-2">
          <AlertTriangle size={16} style={{ color: alerts.length > 0 ? 'var(--warning)' : 'var(--text-muted)' }} />
          Alerts ({alerts.length})
        </span>
        {expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
      </button>

      {expanded && alerts.length > 0 && (
        <div
          className="border-t px-5 py-3 space-y-2 overflow-y-auto"
          style={{ borderColor: 'var(--border)', maxHeight: 300 }}
        >
          {alerts.map((alert) => {
            const Icon = alert.icon;
            return (
              <div key={alert.id} className="flex items-start gap-3 py-1.5">
                <Icon size={14} className="mt-0.5 flex-shrink-0" style={{ color: alert.color }} />
                <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {alert.message}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {expanded && alerts.length === 0 && (
        <div className="border-t px-5 py-4" style={{ borderColor: 'var(--border)' }}>
          <p className="text-xs text-center" style={{ color: 'var(--text-muted)' }}>
            No alerts — portfolio is healthy
          </p>
        </div>
      )}
    </div>
  );
}
