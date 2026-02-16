import { useState, useRef, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Ghost, ClipboardCheck, ChevronDown, ChevronRight, ExternalLink } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { MapBuilding } from '@/types/api';
import { parseUTC } from '@/lib/utils';

export interface Alert {
  id: string;
  type: 'high_risk' | 'recurring' | 'no_inspection';
  icon: LucideIcon;
  message: string;
  color: string;
  buildingId: string;
  buildingAddress: string;
  badgeLabel: string | null;
  badgeNavigateTo: string | null;
}

interface AlertsFeedProps {
  buildings: MapBuilding[];
  onAlertClick?: (alert: Alert) => void;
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
        buildingId: b.id,
        buildingAddress: b.address,
        badgeLabel: `${b.open_ticket_count} open`,
        badgeNavigateTo: `/liability?building_id=${b.id}`,
      });
    }

    if (b.ghost_ticket_count > 2) {
      alerts.push({
        id: `ghost-${b.id}`,
        type: 'recurring',
        icon: Ghost,
        message: `Recurring issues at ${shortAddr} (${b.ghost_ticket_count} ghost tickets)`,
        color: 'var(--warning)',
        buildingId: b.id,
        buildingAddress: b.address,
        badgeLabel: `${b.ghost_ticket_count} ghost`,
        badgeNavigateTo: `/liability?building_id=${b.id}`,
      });
    }

    if (!b.last_inspection_date) {
      alerts.push({
        id: `insp-${b.id}`,
        type: 'no_inspection',
        icon: ClipboardCheck,
        message: `No inspections recorded at ${shortAddr}`,
        color: 'var(--accent)',
        buildingId: b.id,
        buildingAddress: b.address,
        badgeLabel: 'never',
        badgeNavigateTo: null,
      });
    } else {
      const daysSince = Math.floor(
        (Date.now() - parseUTC(b.last_inspection_date).getTime()) / (1000 * 60 * 60 * 24)
      );
      if (daysSince > 30) {
        alerts.push({
          id: `insp-${b.id}`,
          type: 'no_inspection',
          icon: ClipboardCheck,
          message: `No recent inspections at ${shortAddr} (${daysSince} days)`,
          color: 'var(--accent)',
          buildingId: b.id,
          buildingAddress: b.address,
          badgeLabel: `${daysSince}d ago`,
          badgeNavigateTo: null,
        });
      }
    }
  }

  return alerts;
}

export function AlertsFeed({ buildings, onAlertClick }: AlertsFeedProps) {
  const [expanded, setExpanded] = useState(true);
  const [resolvingAlerts, setResolvingAlerts] = useState<Alert[]>([]);
  const prevAlertIdsRef = useRef<Set<string>>(new Set());
  const prevAlertsMapRef = useRef<Map<string, Alert>>(new Map());
  const navigate = useNavigate();

  const alerts = computeAlerts(buildings);

  // Track resolved alerts for exit animation
  useEffect(() => {
    const currentIds = new Set(alerts.map((a) => a.id));
    const prevIds = prevAlertIdsRef.current;

    if (prevIds.size > 0) {
      const exiting: Alert[] = [];
      for (const prevId of prevIds) {
        if (!currentIds.has(prevId)) {
          const prevAlert = prevAlertsMapRef.current.get(prevId);
          if (prevAlert) exiting.push(prevAlert);
        }
      }
      if (exiting.length > 0) {
        setResolvingAlerts((prev) => [...prev, ...exiting]);
      }
    }

    prevAlertIdsRef.current = currentIds;
    prevAlertsMapRef.current = new Map(alerts.map((a) => [a.id, a]));
  }, [alerts]);

  const handleAnimationEnd = useCallback((alertId: string) => {
    setResolvingAlerts((prev) => prev.filter((a) => a.id !== alertId));
  }, []);

  const handleBadgeClick = useCallback(
    (e: React.MouseEvent, alert: Alert) => {
      e.stopPropagation();
      if (alert.badgeNavigateTo) {
        navigate(alert.badgeNavigateTo);
      }
    },
    [navigate]
  );

  const allAlerts = [...alerts, ...resolvingAlerts];
  const resolvingIds = new Set(resolvingAlerts.map((a) => a.id));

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

      {expanded && allAlerts.length > 0 && (
        <div
          className="border-t px-2 py-2 space-y-1 overflow-y-auto"
          style={{ borderColor: 'var(--border)', maxHeight: 300 }}
        >
          {allAlerts.map((alert, index) => {
            const Icon = alert.icon;
            const isResolving = resolvingIds.has(alert.id);
            return (
              <button
                key={alert.id}
                onClick={() => !isResolving && onAlertClick?.(alert)}
                className="w-full flex items-center gap-3 py-2 px-3 rounded-lg text-left transition-all"
                style={{
                  borderLeft: `4px solid ${alert.color}`,
                  cursor: isResolving ? 'default' : 'pointer',
                  background: 'transparent',
                  color: 'var(--text-secondary)',
                  animation: isResolving
                    ? 'alertSlideOut 0.3s ease-in forwards'
                    : `slideInLeft 0.3s ease-out ${index * 50}ms both`,
                  overflow: 'hidden',
                  transition: 'border-left 0.15s ease, background 0.15s ease, transform 0.15s ease',
                }}
                onAnimationEnd={isResolving ? () => handleAnimationEnd(alert.id) : undefined}
                onMouseEnter={(e) => {
                  if (isResolving) return;
                  e.currentTarget.style.background = 'var(--bg-card-hover)';
                  e.currentTarget.style.transform = 'translateX(2px)';
                  e.currentTarget.style.borderLeft = '5px solid var(--accent)';
                  const goIcon = e.currentTarget.querySelector<HTMLElement>('[data-goto]');
                  if (goIcon) goIcon.style.opacity = '1';
                }}
                onMouseLeave={(e) => {
                  if (isResolving) return;
                  e.currentTarget.style.background = 'transparent';
                  e.currentTarget.style.transform = 'translateX(0)';
                  e.currentTarget.style.borderLeft = `4px solid ${alert.color}`;
                  const goIcon = e.currentTarget.querySelector<HTMLElement>('[data-goto]');
                  if (goIcon) goIcon.style.opacity = '0';
                }}
              >
                <Icon size={14} className="flex-shrink-0" style={{ color: alert.color }} />
                <span className="text-xs flex-1 flex items-center gap-1.5">
                  {alert.message}
                  {alert.badgeLabel && (
                    <span
                      onClick={alert.badgeNavigateTo ? (e) => handleBadgeClick(e, alert) : undefined}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        fontSize: 10,
                        padding: '1px 6px',
                        borderRadius: 9999,
                        backgroundColor: alert.color,
                        opacity: 0.8,
                        color: '#fff',
                        fontWeight: 600,
                        cursor: alert.badgeNavigateTo ? 'pointer' : 'default',
                        whiteSpace: 'nowrap',
                        transition: 'opacity 0.15s ease',
                      }}
                      onMouseEnter={(e) => {
                        if (alert.badgeNavigateTo) e.currentTarget.style.opacity = '1';
                      }}
                      onMouseLeave={(e) => {
                        if (alert.badgeNavigateTo) e.currentTarget.style.opacity = '0.8';
                      }}
                    >
                      {alert.badgeLabel}
                    </span>
                  )}
                </span>
                <span
                  data-goto
                  className="flex-shrink-0"
                  style={{
                    opacity: 0,
                    transition: 'opacity 0.15s ease',
                    color: 'var(--accent)',
                    display: 'flex',
                    alignItems: 'center',
                  }}
                >
                  <ExternalLink size={14} />
                </span>
              </button>
            );
          })}
        </div>
      )}

      {expanded && allAlerts.length === 0 && (
        <div className="border-t px-5 py-4" style={{ borderColor: 'var(--border)' }}>
          <p className="text-xs text-center" style={{ color: 'var(--text-muted)' }}>
            No alerts — portfolio is healthy
          </p>
        </div>
      )}
    </div>
  );
}
