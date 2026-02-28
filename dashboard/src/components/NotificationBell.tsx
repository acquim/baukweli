import { useState, useRef, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck, AlertTriangle, Clock, Shield, Truck, Mail } from 'lucide-react';
import { api } from '@/lib/api';
import { formatRelativeTime, parseUTC } from '@/lib/utils';
import type { NotificationItem } from '@/types/api';

const TYPE_ICONS: Record<string, typeof Bell> = {
  sla_breach: AlertTriangle,
  sentinel_alert: Shield,
  appeal_decision: Clock,
  dispatch_created: Truck,
  vendor_status_changed: AlertTriangle,
  digest_ready: Mail,
};

function NotificationRow({ item, onMarkRead }: { item: NotificationItem; onMarkRead: (id: string) => void }) {
  const Icon = TYPE_ICONS[item.type] || Bell;
  return (
    <div
      className="flex items-start gap-3 px-4 py-3 cursor-pointer transition-colors"
      style={{
        backgroundColor: item.is_read ? 'transparent' : 'rgba(0, 242, 255, 0.04)',
        borderBottom: '1px solid var(--border)',
      }}
      onClick={() => !item.is_read && onMarkRead(item.id)}
    >
      <div className="mt-0.5 shrink-0">
        <Icon size={16} style={{ color: item.is_read ? 'var(--text-muted)' : 'var(--accent)' }} />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium truncate" style={{ color: item.is_read ? 'var(--text-secondary)' : 'var(--text-primary)' }}>
          {item.title}
        </p>
        {item.body && (
          <p className="text-xs mt-0.5 truncate" style={{ color: 'var(--text-muted)' }}>{item.body}</p>
        )}
        <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
          {formatRelativeTime(item.created_at)}
        </p>
      </div>
      {!item.is_read && (
        <div className="w-2 h-2 rounded-full shrink-0 mt-1.5" style={{ backgroundColor: 'var(--accent)' }} />
      )}
    </div>
  );
}

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const queryClient = useQueryClient();

  const { data: unreadData } = useQuery({
    queryKey: ['unread-count'],
    queryFn: () => api.getUnreadCount(),
    refetchInterval: 30000,
  });

  const { data: notifications } = useQuery({
    queryKey: ['notifications'],
    queryFn: () => api.getNotifications({ page: 1, page_size: 20 }),
    enabled: open,
  });

  const markReadMutation = useMutation({
    mutationFn: (id: string) => api.markNotificationRead(id),
    onSuccess: () => {
      queryClient.setQueryData(['unread-count'], (old: { unread_count: number } | undefined) => ({
        unread_count: Math.max(0, (old?.unread_count ?? 1) - 1),
      }));
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      queryClient.invalidateQueries({ queryKey: ['unread-count'] });
    },
  });

  const markAllMutation = useMutation({
    mutationFn: () => api.markAllNotificationsRead(),
    onSuccess: () => {
      queryClient.setQueryData(['unread-count'], { unread_count: 0 });
      queryClient.invalidateQueries({ queryKey: ['notifications'] });
      queryClient.invalidateQueries({ queryKey: ['unread-count'] });
    },
  });

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const count = unreadData?.unread_count ?? 0;

  return (
    <div ref={ref} className="relative">
      <button
        onClick={() => setOpen(!open)}
        className="relative p-1.5 rounded-lg cursor-pointer transition-colors"
        style={{ color: 'var(--text-secondary)' }}
        title="Notifications"
      >
        <Bell size={20} />
        {count > 0 && (
          <span
            className="absolute -top-0.5 -right-0.5 flex items-center justify-center text-[10px] font-bold rounded-full min-w-[18px] h-[18px] px-1"
            style={{ backgroundColor: 'var(--danger, #FF3B30)', color: '#fff' }}
          >
            {count > 99 ? '99+' : count}
          </span>
        )}
      </button>

      {open && (
        <div
          className="absolute right-0 top-full mt-2 w-80 max-h-96 rounded-xl border shadow-lg overflow-hidden z-50 flex flex-col"
          style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
        >
          <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: 'var(--border)' }}>
            <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Notifications</span>
            {count > 0 && (
              <button
                onClick={() => markAllMutation.mutate()}
                disabled={markAllMutation.isPending}
                className="flex items-center gap-1 text-xs font-medium cursor-pointer"
                style={{ color: 'var(--accent)' }}
              >
                <CheckCheck size={14} />
                Mark all read
              </button>
            )}
          </div>
          <div className="overflow-y-auto flex-1">
            {notifications?.items && notifications.items.length > 0 ? (
              notifications.items.map((item) => (
                <NotificationRow key={item.id} item={item} onMarkRead={(id) => markReadMutation.mutate(id)} />
              ))
            ) : (
              <div className="py-8 text-center">
                <Bell size={24} style={{ color: 'var(--text-muted)', margin: '0 auto' }} />
                <p className="text-sm mt-2" style={{ color: 'var(--text-muted)' }}>No notifications</p>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
