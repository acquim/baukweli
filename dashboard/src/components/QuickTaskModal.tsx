import { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { X, Send, Zap, Minus } from 'lucide-react';
import { api } from '@/lib/api';

interface QuickTaskModalProps {
  buildingId: string;
  buildingAddress: string;
  onClose: () => void;
  onSent: () => void;
}

export function QuickTaskModal({ buildingId, buildingAddress, onClose, onSent }: QuickTaskModalProps) {
  const shortAddr = buildingAddress.split(',')[0];

  const [assignedTo, setAssignedTo] = useState<string>('');
  const [priority, setPriority] = useState<'urgent' | 'normal'>('urgent');
  const [message, setMessage] = useState(
    `Urgent: Please complete the safety walk for ${shortAddr}.`
  );
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const { data: caretakerData } = useQuery({
    queryKey: ['caretakers'],
    queryFn: () => api.getCaretakers(),
  });

  const { data: buildingCaretakers } = useQuery({
    queryKey: ['buildingCaretakers', buildingId],
    queryFn: () => api.getBuildingCaretakers(buildingId),
  });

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
    const prefix = priority === 'urgent' ? 'Urgent' : 'Reminder';
    setMessage(`${prefix}: Please complete the safety walk for ${shortAddr}.`);
  }, [priority, shortAddr]);

  const handleSend = async () => {
    setSending(true);
    setError(null);
    try {
      await api.createDispatchTask({
        building_id: buildingId,
        assigned_to: assignedTo || null,
        title: `Safety walk — ${shortAddr}`,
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
            Quick Task — {shortAddr}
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
                <option value="">Unassigned</option>
                {caretakerData?.caretakers.map((c) => {
                  const isAssigned = buildingCaretakers?.caretakers.some(bc => bc.id === c.id);
                  return (
                    <option key={c.id} value={c.id}>
                      {c.name}{isAssigned ? ' — assigned' : ''}
                    </option>
                  );
                })}
              </select>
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
              disabled={sending || !message.trim()}
              className="w-full rounded-lg px-4 py-2.5 text-sm font-medium cursor-pointer transition-all flex items-center justify-center gap-2"
              style={{
                backgroundColor: sending || !message.trim() ? 'var(--border)' : 'var(--accent)',
                color: sending || !message.trim() ? 'var(--text-muted)' : '#fff',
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
