/**
 * Reusable connectivity and sync status indicators.
 * compact=true renders small dots for the header bar.
 * compact=false renders full text labels for the drawer.
 */

import React from 'react';
import { View, Text, ActivityIndicator, StyleSheet } from 'react-native';
import { useAppStore } from '@/store';

interface StatusIndicatorsProps {
  compact?: boolean;
}

export function StatusIndicators({ compact = true }: StatusIndicatorsProps) {
  const isOnline = useAppStore((s) => s.isOnline);
  const pendingSyncCount = useAppStore((s) => s.pendingSyncCount);
  const isSyncing = useAppStore((s) => s.isSyncing);
  const lastSyncTime = useAppStore((s) => s.lastSyncTime);

  if (compact) {
    return (
      <View style={styles.compactRow}>
        <View style={[styles.dot, isOnline ? styles.dotOnline : styles.dotOffline]} />
        {isSyncing && <ActivityIndicator size={12} color="#4f8cff" style={styles.compactSpinner} />}
        {pendingSyncCount > 0 && !isSyncing && (
          <View style={styles.syncBadge}>
            <Text style={styles.syncBadgeText}>
              {pendingSyncCount > 99 ? '99+' : pendingSyncCount}
            </Text>
          </View>
        )}
      </View>
    );
  }

  const lastSyncLabel = lastSyncTime
    ? formatRelativeTime(lastSyncTime)
    : 'Never';

  return (
    <View style={styles.fullContainer}>
      <View style={styles.fullRow}>
        <View style={[styles.dot, isOnline ? styles.dotOnline : styles.dotOffline]} />
        <Text style={styles.fullLabel}>{isOnline ? 'Online' : 'Offline'}</Text>
      </View>
      {pendingSyncCount > 0 && (
        <View style={styles.fullRow}>
          <View style={[styles.dot, styles.dotPending]} />
          <Text style={styles.fullLabel}>{pendingSyncCount} item{pendingSyncCount !== 1 ? 's' : ''} pending sync</Text>
        </View>
      )}
      {isSyncing && (
        <View style={styles.fullRow}>
          <ActivityIndicator size={12} color="#4f8cff" />
          <Text style={styles.fullLabel}>Syncing...</Text>
        </View>
      )}
      <Text style={styles.lastSync}>Last synced: {lastSyncLabel}</Text>
    </View>
  );
}

function formatRelativeTime(isoString: string): string {
  const now = Date.now();
  const then = new Date(isoString).getTime();
  const diffMs = now - then;
  const diffMin = Math.floor(diffMs / 60000);

  if (diffMin < 1) return 'Just now';
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDays = Math.floor(diffHr / 24);
  return `${diffDays}d ago`;
}

const styles = StyleSheet.create({
  compactRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  dotOnline: {
    backgroundColor: '#4ade80',
  },
  dotOffline: {
    backgroundColor: '#ff4444',
  },
  dotPending: {
    backgroundColor: '#ff9f43',
  },
  compactSpinner: {
    marginLeft: 2,
  },
  syncBadge: {
    backgroundColor: '#ff9f43',
    borderRadius: 8,
    minWidth: 18,
    height: 18,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 4,
  },
  syncBadgeText: {
    color: '#fff',
    fontSize: 10,
    fontWeight: 'bold',
  },
  fullContainer: {
    gap: 10,
  },
  fullRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  fullLabel: {
    color: '#aaa',
    fontSize: 13,
  },
  lastSync: {
    color: '#666',
    fontSize: 12,
    marginTop: 2,
  },
});
