import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { CheckSquare, X, Loader2 } from 'lucide-react';
import { api } from '@/lib/api';

const STATUS_OPTIONS = ['detected', 'assigned', 'inspected', 'resolved'];

export function BulkActionBar({
  selectedIds,
  onClear,
}: {
  selectedIds: string[];
  onClear: () => void;
}) {
  const queryClient = useQueryClient();
  const [showStatusMenu, setShowStatusMenu] = useState(false);

  const statusMutation = useMutation({
    mutationFn: (status: string) =>
      api.bulkUpdateTicketStatus({ ticket_ids: selectedIds, status }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tickets'] });
      onClear();
      setShowStatusMenu(false);
    },
  });

  if (selectedIds.length === 0) return null;

  return (
    <div
      className="fixed bottom-6 left-1/2 -translate-x-1/2 z-40 flex items-center gap-3 px-5 py-3 rounded-xl border shadow-lg"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--accent)',
        animation: 'fadeIn 0.2s ease-out both',
      }}
    >
      <div className="flex items-center gap-2">
        <CheckSquare size={16} style={{ color: 'var(--accent)' }} />
        <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
          {selectedIds.length} selected
        </span>
      </div>

      {/* Status change */}
      <div className="relative">
        <button
          onClick={() => setShowStatusMenu(!showStatusMenu)}
          disabled={statusMutation.isPending}
          className="px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
        >
          {statusMutation.isPending ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            'Change Status'
          )}
        </button>
        {showStatusMenu && (
          <div
            className="absolute bottom-full mb-2 left-0 w-36 rounded-lg border shadow-lg overflow-hidden"
            style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
          >
            {STATUS_OPTIONS.map(s => (
              <button
                key={s}
                onClick={() => statusMutation.mutate(s)}
                className="w-full text-left px-3 py-2 text-xs font-medium cursor-pointer transition-colors hover:bg-[var(--bg-card-hover)]"
                style={{ color: 'var(--text-primary)' }}
              >
                {s.charAt(0).toUpperCase() + s.slice(1)}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Clear selection */}
      <button
        onClick={onClear}
        className="p-1.5 rounded-lg cursor-pointer"
        style={{ color: 'var(--text-muted)' }}
      >
        <X size={16} />
      </button>
    </div>
  );
}
