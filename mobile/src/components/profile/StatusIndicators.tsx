/**
 * Reusable connectivity and sync status indicators.
 * compact=true renders small dots for the header bar.
 * compact=false renders full text labels for the drawer.
 */

import React, { useEffect, useRef } from 'react';
import { View, Text, Animated, StyleSheet } from 'react-native';
import { useAppStore } from '@/store';
import { parseUTC } from '@/utils/date';

/**
 * Pulsing blue dot shown while sync is in progress.
 * Scale animates 1 → 1.6 → 1 over 1.2s with matching opacity.
 */
function PulsingSyncDot() {
  const anim = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(anim, {
          toValue: 1,
          duration: 600,
          useNativeDriver: true,
        }),
        Animated.timing(anim, {
          toValue: 0,
          duration: 600,
          useNativeDriver: true,
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [anim]);

  const scale = anim.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 1.6],
  });

  const opacity = anim.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 0.4],
  });

  return (
    <Animated.View
      style={[
        styles.syncDot,
        { transform: [{ scale }], opacity },
      ]}
    />
  );
}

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
        {isSyncing && <PulsingSyncDot />}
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
          <PulsingSyncDot />
          <Text style={styles.fullLabel}>Syncing...</Text>
        </View>
      )}
      <Text style={styles.lastSync}>Last synced: {lastSyncLabel}</Text>
    </View>
  );
}

export function formatRelativeTime(isoString: string): string {
  const now = Date.now();
  const then = parseUTC(isoString).getTime();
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
  syncDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#00F2FF',
  },
  dotOnline: {
    backgroundColor: '#00C853',
  },
  dotOffline: {
    backgroundColor: '#FF3B30',
  },
  dotPending: {
    backgroundColor: '#FFAB00',
  },
  syncBadge: {
    backgroundColor: '#FFAB00',
    borderRadius: 8,
    minWidth: 18,
    height: 18,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 4,
  },
  syncBadgeText: {
    color: '#E8EDF2',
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
    color: '#8FA3B8',
    fontSize: 13,
  },
  lastSync: {
    color: '#3A5268',
    fontSize: 12,
    marginTop: 2,
  },
});
