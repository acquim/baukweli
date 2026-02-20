import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X, Send, Zap, Minus } from 'lucide-react';
import { api } from '@/lib/api';

type AlertType = 'high_risk' | 'recurring' | 'no_inspection';

interface QuickTaskModalProps {
  buildingId: string;
  buildingAddress: string;
  alertType?: AlertType;
  alertMessage?: string;
  onClose: () => void;
  onSent: () => void;
}

function getTaskDefaults(alertType: AlertType | undefined, shortAddr: string, alertMessage?: string) {
  switch (alertType) {
    case 'high_risk': {
      const scoreMatch = alertMessage?.match(/score\s+(\d+)/);
      const score = scoreMatch ? scoreMatch[1] : 'elevated';
      return {
        title: `Risk assessment — ${shortAddr}`,
        urgent: `Urgent: ${shortAddr} has a risk score of ${score}. Please conduct an immediate safety assessment, document any hazards, and report findings.`,
        normal: `Reminder: ${shortAddr} has an elevated risk score. Please schedule a safety assessment at your earliest convenience.`,
      };
    }
    case 'recurring': {
      const countMatch = alertMessage?.match(/(\d+)\s+ghost/);
      const count = countMatch ? countMatch[1] : 'multiple';
      return {
        title: `Recurring issue review — ${shortAddr}`,
        urgent: `Urgent: There are ${count} recurring (ghost) tickets at ${shortAddr}, indicating unresolved maintenance issues. Please investigate the root cause, verify previous repairs, and document your findings.`,
        normal: `Reminder: ${shortAddr} has ${count} recurring issues that need review. Please inspect and confirm whether previous repairs have resolved the problems.`,
      };
    }
    case 'no_inspection': {
      const daysMatch = alertMessage?.match(/(\d+)\s+days/);
      if (daysMatch) {
        const days = daysMatch[1];
        return {
          title: `Inspection overdue — ${shortAddr}`,
          urgent: `Urgent: It has been ${days} days since the last inspection at ${shortAddr}. Please complete a follow-up walk-through and report any changes or new issues.`,
          normal: `Reminder: ${shortAddr} is overdue for inspection (${days} days). Please schedule a walk-through at your earliest convenience.`,
        };
      }
      return {
        title: `Inspection required — ${shortAddr}`,
        urgent: `Urgent: No inspections have been recorded at ${shortAddr}. Please complete a full property walk-through, document the condition of all common areas, and report any issues found.`,
        normal: `Reminder: ${shortAddr} has no recorded inspections. Please schedule a full property walk-through.`,
      };
    }
    default:
      return {
        title: `Safety walk — ${shortAddr}`,
        urgent: `Urgent: Please complete the safety walk for ${shortAddr}.`,
        normal: `Reminder: Please complete the safety walk for ${shortAddr}.`,
      };
  }
}

export function QuickTaskModal({ buildingId, buildingAddress, alertType, alertMessage, onClose, onSent }: QuickTaskModalProps) {
  const shortAddr = buildingAddress.split(',')[0];
  const defaults = getTaskDefaults(alertType, shortAddr, alertMessage);

  const [assignedTo, setAssignedTo] = useState<string>('');
  const [priority, setPriority] = useState<'urgent' | 'normal'>('urgent');
  const [message, setMessage] = useState(defaults.urgent);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const { data: buildingCaretakers, isLoading: caretakersLoading } = useQuery({
    queryKey: ['buildingCaretakers', buildingId],
    queryFn: () => api.getBuildingCaretakers(buildingId),
  });

  const assignedCaretakers = buildingCaretakers?.caretakers ?? [];
  const hasCaretakers = assignedCaretakers.length > 0;

  // Auto-select the first assigned caretaker when data loads
  useEffect(() => {
    if (buildingCaretakers && !assignedTo) {
      const first = buildingCaretakers.caretakers[0];
      if (first) {
        setAssignedTo(first.id);
      }
    }
  }, [buildingCaretakers, assignedTo]);

  // Update message template when priority changes
  useEffect(() => {
    setMessage(priority === 'urgent' ? defaults.urgent : defaults.normal);
  }, [priority, defaults.urgent, defaults.normal]);

  const handleSend = async () => {
    setSending(true);
    setError(null);
    try {
      await api.createDispatchTask({
        building_id: buildingId,
        assigned_to: assignedTo || null,
        title: defaults.title,
        message,
        priority,
      });
      setSuccess(true);
      setTimeout(() => {
        onSent();
      }, 1200);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to dispatch task');
    } finally {
      setSending(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ animation: 'fadeInBackdrop 0.2s ease-out' }}
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0"
        style={{ backgroundColor: 'rgba(0, 0, 0, 0.6)' }}
        onClick={onClose}
      />

      {/* Content */}
      <div
        className="relative rounded-xl border p-6 w-full max-w-md"
        style={{
          backgroundColor: 'var(--bg-card)',
          borderColor: 'var(--border)',
          animation: 'scaleIn 0.3s ease-out',
        }}
      >
        {/* Header */}
        <div className="flex items-center justify-between mb-5">
          <h3 className="text-lg font-semibold flex items-center gap-2" style={{ color: 'var(--text-primary)' }}>
            <Zap size={18} style={{ color: 'var(--warning)' }} />
            {defaults.title}
          </h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg cursor-pointer transition-colors"
            style={{ color: 'var(--text-muted)' }}
            onMouseEnter={(e) => { e.currentTarget.style.color = 'var(--text-primary)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.color = 'var(--text-muted)'; }}
          >
            <X size={18} />
          </button>
        </div>

        {success ? (
          <div className="py-8 text-center" style={{ animation: 'fadeIn 0.3s ease-out' }}>
            <div className="text-3xl mb-3">&#x2705;</div>
            <p className="text-sm font-medium" style={{ color: 'var(--success)' }}>
              Task dispatched successfully
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Caretaker selector */}
            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                Assign to
              </label>
              {caretakersLoading ? (
                <div className="rounded-lg border px-3 py-2 text-sm" style={{ backgroundColor: 'var(--bg-main)', borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
                  Loading caretakers...
                </div>
              ) : !hasCaretakers ? (
                <div
                  className="rounded-lg px-3 py-2 text-xs"
                  style={{ backgroundColor: 'rgba(255, 159, 67, 0.1)', color: 'var(--warning)' }}
                >
                  No caretakers assigned to this building. Please assign a caretaker first.
                </div>
              ) : (
                <select
                  value={assignedTo}
                  onChange={(e) => setAssignedTo(e.target.value)}
                  className="w-full rounded-lg border px-3 py-2 text-sm"
                  style={{
                    backgroundColor: 'var(--bg-main)',
                    borderColor: 'var(--border)',
                    color: 'var(--text-primary)',
                  }}
                >
                  {assignedCaretakers.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {/* Priority toggle */}
            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                Priority
              </label>
              <div className="flex gap-2">
                <button
                  onClick={() => setPriority('urgent')}
                  className="flex-1 rounded-lg border px-3 py-2 text-sm font-medium cursor-pointer transition-all"
                  style={{
                    backgroundColor: priority === 'urgent' ? 'var(--danger)' : 'var(--bg-main)',
                    borderColor: priority === 'urgent' ? 'var(--danger)' : 'var(--border)',
                    color: priority === 'urgent' ? '#fff' : 'var(--text-secondary)',
                  }}
                >
                  <Zap size={14} className="inline mr-1" style={{ verticalAlign: '-2px' }} />
                  Urgent
                </button>
                <button
                  onClick={() => setPriority('normal')}
                  className="flex-1 rounded-lg border px-3 py-2 text-sm font-medium cursor-pointer transition-all"
                  style={{
                    backgroundColor: priority === 'normal' ? 'var(--accent)' : 'var(--bg-main)',
                    borderColor: priority === 'normal' ? 'var(--accent)' : 'var(--border)',
                    color: priority === 'normal' ? '#fff' : 'var(--text-secondary)',
                  }}
                >
                  <Minus size={14} className="inline mr-1" style={{ verticalAlign: '-2px' }} />
                  Normal
                </button>
              </div>
            </div>

            {/* Message textarea */}
            <div>
              <label className="block text-xs font-medium mb-1.5" style={{ color: 'var(--text-secondary)' }}>
                Message
              </label>
              <textarea
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                rows={3}
                className="w-full rounded-lg border px-3 py-2 text-sm resize-none"
                style={{
                  backgroundColor: 'var(--bg-main)',
                  borderColor: 'var(--border)',
                  color: 'var(--text-primary)',
                }}
              />
            </div>

            {/* Error */}
            {error && (
              <div
                className="rounded-lg px-3 py-2 text-xs"
                style={{ backgroundColor: 'rgba(248, 113, 113, 0.1)', color: 'var(--danger)' }}
              >
                {error}
              </div>
            )}

            {/* Send button */}
            <button
              onClick={handleSend}
              disabled={sending || !message.trim() || !hasCaretakers}
              className="w-full rounded-lg px-4 py-2.5 text-sm font-medium cursor-pointer transition-all flex items-center justify-center gap-2"
              style={{
                backgroundColor: sending || !message.trim() || !hasCaretakers ? 'var(--border)' : 'var(--accent)',
                color: sending || !message.trim() || !hasCaretakers ? 'var(--text-muted)' : '#fff',
                opacity: sending ? 0.7 : 1,
              }}
            >
              {sending ? (
                <>Dispatching...</>
              ) : (
                <>
                  <Send size={14} />
                  Dispatch Task
                </>
              )}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
