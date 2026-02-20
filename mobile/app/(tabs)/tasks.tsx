/**
 * Dispatched Tasks tab — shows tasks sent by PM from the dashboard
 */

import { useCallback, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { apiClient } from '@/services/api/client';
import { useAppStore } from '@/store';
import type { DispatchTask } from '@/types';
import { parseUTC } from '@/utils/date';

function PriorityBadge({ priority }: { priority: string }) {
  const isUrgent = priority === 'urgent';
  return (
    <View style={[styles.badge, isUrgent ? styles.badgeUrgent : styles.badgeNormal]}>
      <Text style={[styles.badgeText, isUrgent ? styles.badgeTextUrgent : styles.badgeTextNormal]}>
        {isUrgent ? '⚡ Urgent' : 'Normal'}
      </Text>
    </View>
  );
}

function TimeSince({ dateStr }: { dateStr: string }) {
  const now = Date.now();
  const then = parseUTC(dateStr).getTime();
  const mins = Math.floor((now - then) / 60000);
  let label: string;
  if (mins < 60) {
    label = `${mins}m ago`;
  } else if (mins < 1440) {
    label = `${Math.floor(mins / 60)}h ago`;
  } else {
    label = `${Math.floor(mins / 1440)}d ago`;
  }
  return <Text style={styles.timeSince}>{label}</Text>;
}

function TaskCard({
  task,
  onAcknowledge,
  acknowledging,
}: {
  task: DispatchTask;
  onAcknowledge: (id: string) => void;
  acknowledging: boolean;
}) {
  const router = useRouter();
  const isPending = task.status === 'pending';

  return (
    <TouchableOpacity
      style={styles.card}
      activeOpacity={0.7}
      onPress={() => {
        if (!isPending) {
          router.push(`/building/${task.building_id}`);
        }
      }}
    >
      <View style={styles.cardHeader}>
        <Text style={styles.cardTitle} numberOfLines={1}>
          {task.title}
        </Text>
        <PriorityBadge priority={task.priority} />
      </View>

      <Text style={styles.cardMessage} numberOfLines={2}>
        {task.message}
      </Text>

      <View style={styles.cardFooter}>
        <Text style={styles.cardAddress} numberOfLines={1}>
          {task.building_address}
        </Text>
        <TimeSince dateStr={task.created_at} />
      </View>

      {isPending && (
        <TouchableOpacity
          style={[styles.ackButton, acknowledging && styles.ackButtonDisabled]}
          onPress={() => onAcknowledge(task.id)}
          disabled={acknowledging}
          activeOpacity={0.7}
        >
          {acknowledging ? (
            <ActivityIndicator size="small" color="#E8EDF2" />
          ) : (
            <Text style={styles.ackButtonText}>Acknowledge</Text>
          )}
        </TouchableOpacity>
      )}

      {task.status === 'acknowledged' && (
        <View style={styles.ackLabel}>
          <Text style={styles.ackLabelText}>✓ Acknowledged</Text>
        </View>
      )}
    </TouchableOpacity>
  );
}

export default function TasksScreen() {
  const userId = useAppStore((state) => state.userId);
  const queryClient = useQueryClient();
  const [acknowledgingId, setAcknowledgingId] = useState<string | null>(null);

  const {
    data,
    isLoading,
    isError,
    refetch,
    isRefetching,
  } = useQuery({
    queryKey: ['dispatched-tasks', userId],
    queryFn: () => apiClient.getDispatchedTasks(userId ?? ''),
    enabled: !!userId,
    refetchInterval: 300000, // 5 min catch-up poll (real-time via WebSocket)
    refetchOnWindowFocus: true,
  });

  const acknowledgeMutation = useMutation({
    mutationFn: (taskId: string) => apiClient.acknowledgeTask(taskId),
    onMutate: (taskId) => {
      setAcknowledgingId(taskId);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['dispatched-tasks'] });
    },
    onSettled: () => {
      setAcknowledgingId(null);
    },
  });

  const handleAcknowledge = useCallback(
    (taskId: string) => {
      acknowledgeMutation.mutate(taskId);
    },
    [acknowledgeMutation]
  );

  const tasks = data?.tasks ?? [];

  // Group: pending first, then acknowledged
  const pendingTasks = tasks.filter((t) => t.status === 'pending');
  const acknowledgedTasks = tasks.filter((t) => t.status === 'acknowledged');

  const renderItem = useCallback(
    ({ item }: { item: DispatchTask }) => (
      <TaskCard
        task={item}
        onAcknowledge={handleAcknowledge}
        acknowledging={acknowledgingId === item.id}
      />
    ),
    [handleAcknowledge, acknowledgingId]
  );

  if (!userId) {
    return (
      <View style={styles.emptyContainer}>
        <Text style={styles.emptyIcon}>📋</Text>
        <Text style={styles.emptyTitle}>Not signed in</Text>
        <Text style={styles.emptySubtitle}>
          Sign in to receive dispatched tasks.
        </Text>
      </View>
    );
  }

  if (isLoading) {
    return (
      <View style={styles.emptyContainer}>
        <ActivityIndicator size="large" color="#00F2FF" />
      </View>
    );
  }

  if (isError) {
    return (
      <View style={styles.emptyContainer}>
        <Text style={styles.emptyIcon}>⚠️</Text>
        <Text style={styles.emptyTitle}>Could not load tasks</Text>
        <TouchableOpacity style={styles.retryButton} onPress={() => refetch()}>
          <Text style={styles.retryButtonText}>Retry</Text>
        </TouchableOpacity>
      </View>
    );
  }

  const allTasks = [...pendingTasks, ...acknowledgedTasks];

  return (
    <View style={styles.container}>
      {allTasks.length === 0 ? (
        <View style={styles.emptyContainer}>
          <Text style={styles.emptyIcon}>✅</Text>
          <Text style={styles.emptyTitle}>No dispatched tasks</Text>
          <Text style={styles.emptySubtitle}>
            You're all caught up! Tasks dispatched by management will appear here.
          </Text>
        </View>
      ) : (
        <FlatList
          data={allTasks}
          renderItem={renderItem}
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.listContent}
          refreshControl={
            <RefreshControl
              refreshing={isRefetching}
              onRefresh={refetch}
              tintColor="#00F2FF"
              colors={['#00F2FF']}
            />
          }
          ListHeaderComponent={
            pendingTasks.length > 0 ? (
              <View style={styles.sectionHeader}>
                <Text style={styles.sectionTitle}>
                  Pending ({pendingTasks.length})
                </Text>
              </View>
            ) : null
          }
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0A1018',
  },
  listContent: {
    padding: 16,
    paddingBottom: 32,
  },
  sectionHeader: {
    marginBottom: 12,
  },
  sectionTitle: {
    color: '#8FA3B8',
    fontSize: 13,
    fontWeight: '600',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  card: {
    backgroundColor: '#111B26',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  cardTitle: {
    color: '#E8EDF2',
    fontSize: 15,
    fontWeight: '600',
    flex: 1,
    marginRight: 8,
  },
  badge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  badgeUrgent: {
    backgroundColor: 'rgba(255, 59, 48, 0.15)',
  },
  badgeNormal: {
    backgroundColor: 'rgba(0, 242, 255, 0.15)',
  },
  badgeText: {
    fontSize: 11,
    fontWeight: '600',
  },
  badgeTextUrgent: {
    color: '#FF3B30',
  },
  badgeTextNormal: {
    color: '#00F2FF',
  },
  cardMessage: {
    color: '#B8C8D8',
    fontSize: 13,
    lineHeight: 18,
    marginBottom: 10,
  },
  cardFooter: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  cardAddress: {
    color: '#5A7A94',
    fontSize: 12,
    flex: 1,
    marginRight: 8,
  },
  timeSince: {
    color: '#3A5268',
    fontSize: 11,
  },
  ackButton: {
    marginTop: 12,
    backgroundColor: '#00F2FF',
    borderRadius: 8,
    paddingVertical: 12,
    alignItems: 'center',
    minHeight: 48,
    justifyContent: 'center',
  },
  ackButtonDisabled: {
    opacity: 0.6,
  },
  ackButtonText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },
  ackLabel: {
    marginTop: 10,
    alignItems: 'center',
  },
  ackLabelText: {
    color: '#00C853',
    fontSize: 12,
    fontWeight: '500',
  },
  emptyContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 32,
    backgroundColor: '#0A1018',
  },
  emptyIcon: {
    fontSize: 48,
    marginBottom: 16,
  },
  emptyTitle: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: '600',
    marginBottom: 8,
  },
  emptySubtitle: {
    color: '#5A7A94',
    fontSize: 14,
    textAlign: 'center',
    lineHeight: 20,
  },
  retryButton: {
    marginTop: 16,
    backgroundColor: '#00F2FF',
    borderRadius: 8,
    paddingHorizontal: 24,
    paddingVertical: 10,
    minHeight: 48,
    justifyContent: 'center',
  },
  retryButtonText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },
});
