/**
 * Sync status console with hero card, activity timeline, and settings.
 */

import { useCallback, useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  TextInput,
  Alert,
  LayoutAnimation,
  Platform,
  UIManager,
} from 'react-native';
import { useAppStore } from '@/store';
import type { SyncLogEntry, SyncLogType } from '@/store';
import { apiClient } from '@/services/api/client';
import { database } from '@/services/database/schema';
import { syncManager } from '@/services/sync/SyncManager';
import { formatRelativeTime } from '@/components/profile/StatusIndicators';
import { parseUTC } from '@/utils/date';

// Enable LayoutAnimation on Android
if (Platform.OS === 'android' && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

// -- Helpers ------------------------------------------------------------------

const DOT_COLORS: Record<SyncLogType, string> = {
  item_synced: '#00C853',
  sync_complete: '#00F2FF',
  sync_start: '#00F2FF',
  item_failed: '#FF3B30',
  reconnected: '#FFAB00',
  disconnected: '#FFAB00',
};

function formatTime(isoString: string): string {
  const d = parseUTC(isoString);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

// -- Sub-components -----------------------------------------------------------

function StatusHeroCard({
  isOnline,
  isSyncing,
  pendingSyncCount,
  lastSyncTime,
}: {
  isOnline: boolean;
  isSyncing: boolean;
  pendingSyncCount: number;
  lastSyncTime: string | null;
}) {
  let tint: string;
  let label: string;
  let sublabel: string | null = null;
  let icon: string;

  if (isSyncing) {
    tint = '#1a2a4e';
    label = 'Syncing...';
    icon = '↻';
  } else if (!isOnline) {
    tint = '#3a1a1a';
    label = 'Offline';
    sublabel = 'Items will sync when reconnected';
    icon = '✕';
  } else if (pendingSyncCount > 0) {
    tint = '#3a2a1a';
    label = `${pendingSyncCount} item${pendingSyncCount !== 1 ? 's' : ''} waiting`;
    icon = '◷';
  } else {
    tint = '#1a3a2a';
    label = 'All synced';
    sublabel = lastSyncTime ? formatRelativeTime(lastSyncTime) : null;
    icon = '✓';
  }

  return (
    <View style={[styles.heroCard, { backgroundColor: tint }]}>
      <Text style={styles.heroIcon}>{icon}</Text>
      <Text style={styles.heroLabel}>{label}</Text>
      {sublabel && <Text style={styles.heroSublabel}>{sublabel}</Text>}
    </View>
  );
}

function ActivityTimeline({ entries }: { entries: SyncLogEntry[] }) {
  if (entries.length === 0) {
    return (
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Activity</Text>
        <Text style={styles.emptyText}>No sync activity this session</Text>
      </View>
    );
  }

  return (
    <View style={styles.section}>
      <Text style={styles.sectionTitle}>Activity</Text>
      <View style={styles.timeline}>
        {entries.slice(0, 20).map((entry) => (
          <View key={entry.id} style={styles.timelineRow}>
            <View
              style={[
                styles.timelineDot,
                { backgroundColor: DOT_COLORS[entry.type] || '#5A7A94' },
              ]}
            />
            <Text style={styles.timelineTime}>{formatTime(entry.timestamp)}</Text>
            <Text style={styles.timelineMessage} numberOfLines={1}>
              {entry.message}
            </Text>
          </View>
        ))}
      </View>
    </View>
  );
}

function ConnectionStatus({
  isOnline,
  healthStatus,
  latencyMs,
}: {
  isOnline: boolean;
  healthStatus: 'unknown' | 'healthy' | 'error';
  latencyMs: number | null;
}) {
  return (
    <View style={styles.section}>
      <Text style={styles.sectionTitle}>Connection</Text>
      <View style={styles.connectionRow}>
        <View style={[styles.connDot, isOnline ? styles.connOnline : styles.connOffline]} />
        <Text style={styles.connectionLabel}>
          Network: {isOnline ? 'Online' : 'Offline'}
        </Text>
      </View>
      <View style={styles.connectionRow}>
        <View
          style={[
            styles.connDot,
            healthStatus === 'healthy'
              ? styles.connOnline
              : healthStatus === 'error'
              ? styles.connOffline
              : styles.connUnknown,
          ]}
        />
        <Text style={styles.connectionLabel}>
          API:{' '}
          {healthStatus === 'healthy'
            ? `Connected${latencyMs !== null ? ` (${latencyMs}ms)` : ''}`
            : healthStatus === 'error'
            ? 'Unreachable'
            : 'Checking...'}
        </Text>
      </View>
    </View>
  );
}

// -- Main Screen --------------------------------------------------------------

export default function SyncScreen() {
  const isOnline = useAppStore((s) => s.isOnline);
  const pendingSyncCount = useAppStore((s) => s.pendingSyncCount);
  const lastSyncTime = useAppStore((s) => s.lastSyncTime);
  const isSyncing = useAppStore((s) => s.isSyncing);
  const syncLog = useAppStore((s) => s.syncLog);
  const apiUrl = useAppStore((s) => s.apiUrl);
  const setApiUrl = useAppStore((s) => s.setApiUrl);
  const setPendingSyncCount = useAppStore((s) => s.setPendingSyncCount);

  const [tempApiUrl, setTempApiUrl] = useState(apiUrl);
  const [healthStatus, setHealthStatus] = useState<'unknown' | 'healthy' | 'error'>('unknown');
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  // Health check on mount and when API URL changes
  useEffect(() => {
    checkHealth();
  }, [apiUrl]);

  // Load pending count on mount
  useEffect(() => {
    loadPendingCount();
  }, []);

  const checkHealth = async () => {
    setHealthStatus('unknown');
    setLatencyMs(null);
    try {
      const start = Date.now();
      await apiClient.healthCheck();
      setLatencyMs(Date.now() - start);
      setHealthStatus('healthy');
    } catch {
      setHealthStatus('error');
    }
  };

  const loadPendingCount = async () => {
    try {
      const items = await database.getPendingSyncItems();
      setPendingSyncCount(items.length);
    } catch (error) {
      console.error('Error loading pending count:', error);
    }
  };

  const handleSaveApiUrl = useCallback(() => {
    setApiUrl(tempApiUrl);
    apiClient.setBaseURL(tempApiUrl);
    setHealthStatus('unknown');
    checkHealth();
  }, [tempApiUrl, setApiUrl]);

  const handleSyncNow = useCallback(async () => {
    if (isSyncing || !isOnline) return;
    await syncManager.syncAll();
    await loadPendingCount();
  }, [isSyncing, isOnline]);

  const toggleSettings = useCallback(() => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setSettingsOpen((prev) => !prev);
  }, []);

  const handleClearData = useCallback(() => {
    Alert.alert(
      'Clear Local Data',
      'This will delete all locally cached data. Are you sure?',
      [
        { text: 'Cancel', style: 'cancel' },
        {
          text: 'Clear',
          style: 'destructive',
          onPress: async () => {
            await database.clearAll();
            useAppStore.getState().setBuildings([]);
            useAppStore.getState().setCurrentBriefing(null);
            setPendingSyncCount(0);
          },
        },
      ]
    );
  }, [setPendingSyncCount]);

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      {/* A) Status Hero Card */}
      <StatusHeroCard
        isOnline={isOnline}
        isSyncing={isSyncing}
        pendingSyncCount={pendingSyncCount}
        lastSyncTime={lastSyncTime}
      />

      {/* B) Activity Timeline */}
      <ActivityTimeline entries={syncLog} />

      {/* C) Connection */}
      <ConnectionStatus
        isOnline={isOnline}
        healthStatus={healthStatus}
        latencyMs={latencyMs}
      />

      {/* D) Manual Sync */}
      <View style={styles.section}>
        <TouchableOpacity
          style={[
            styles.syncButton,
            (isSyncing || !isOnline) && styles.syncButtonDisabled,
          ]}
          onPress={handleSyncNow}
          disabled={isSyncing || !isOnline}
          activeOpacity={0.7}
        >
          <Text
            style={[
              styles.syncButtonText,
              (isSyncing || !isOnline) && styles.syncButtonTextDisabled,
            ]}
          >
            {isSyncing ? 'Syncing...' : 'Sync Now'}
          </Text>
        </TouchableOpacity>
        {!isOnline && (
          <Text style={styles.offlineHint}>Sync requires internet connection</Text>
        )}
      </View>

      {/* E) Settings (collapsible) */}
      <View style={styles.section}>
        <TouchableOpacity onPress={toggleSettings} activeOpacity={0.7}>
          <View style={styles.settingsHeader}>
            <Text style={styles.sectionTitle}>Settings</Text>
            <Text style={styles.chevron}>{settingsOpen ? '▾' : '▸'}</Text>
          </View>
        </TouchableOpacity>
        {settingsOpen && (
          <View style={styles.settingsBody}>
            <Text style={styles.inputLabel}>API URL</Text>
            <TextInput
              style={styles.input}
              value={tempApiUrl}
              onChangeText={setTempApiUrl}
              placeholder="API URL"
              placeholderTextColor="#3A5268"
              autoCapitalize="none"
              autoCorrect={false}
            />
            <TouchableOpacity
              style={styles.saveButton}
              onPress={handleSaveApiUrl}
              activeOpacity={0.7}
            >
              <Text style={styles.saveButtonText}>Save & Reconnect</Text>
            </TouchableOpacity>
          </View>
        )}
      </View>

      {/* F) Danger Zone */}
      <View style={styles.section}>
        <Text style={[styles.sectionTitle, styles.dangerTitle]}>Danger Zone</Text>
        <TouchableOpacity
          style={styles.dangerButton}
          onPress={handleClearData}
          activeOpacity={0.7}
        >
          <Text style={styles.dangerButtonText}>Clear Local Data</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

// -- Styles -------------------------------------------------------------------

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0A1018',
  },
  content: {
    paddingBottom: 40,
  },

  // Hero Card
  heroCard: {
    margin: 16,
    borderRadius: 12,
    padding: 24,
    alignItems: 'center',
    gap: 6,
  },
  heroIcon: {
    fontSize: 28,
    color: '#E8EDF2',
    marginBottom: 4,
  },
  heroLabel: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: '700',
  },
  heroSublabel: {
    color: '#8FA3B8',
    fontSize: 13,
  },

  // Section
  section: {
    paddingHorizontal: 16,
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#111B26',
  },
  sectionTitle: {
    color: '#5A7A94',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 10,
  },

  // Timeline
  timeline: {
    gap: 8,
  },
  timelineRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  timelineDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  timelineTime: {
    color: '#3A5268',
    fontSize: 12,
    fontFamily: Platform.OS === 'ios' ? 'Menlo' : 'monospace',
    width: 50,
  },
  timelineMessage: {
    color: '#B8C8D8',
    fontSize: 13,
    flex: 1,
  },
  emptyText: {
    color: '#3A5268',
    fontSize: 13,
    fontStyle: 'italic',
  },

  // Connection
  connectionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 6,
  },
  connDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  connOnline: {
    backgroundColor: '#00C853',
  },
  connOffline: {
    backgroundColor: '#FF3B30',
  },
  connUnknown: {
    backgroundColor: '#5A7A94',
  },
  connectionLabel: {
    color: '#B8C8D8',
    fontSize: 14,
  },

  // Sync button (ghost/outline style)
  syncButton: {
    borderWidth: 1,
    borderColor: '#00F2FF',
    borderRadius: 8,
    paddingVertical: 12,
    alignItems: 'center',
  },
  syncButtonDisabled: {
    borderColor: '#333',
  },
  syncButtonText: {
    color: '#00F2FF',
    fontSize: 15,
    fontWeight: '600',
  },
  syncButtonTextDisabled: {
    color: '#3A5268',
  },
  offlineHint: {
    color: '#FFAB00',
    fontSize: 12,
    textAlign: 'center',
    marginTop: 8,
  },

  // Settings
  settingsHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  chevron: {
    color: '#5A7A94',
    fontSize: 14,
  },
  settingsBody: {
    marginTop: 8,
    gap: 10,
  },
  inputLabel: {
    color: '#5A7A94',
    fontSize: 12,
  },
  input: {
    backgroundColor: '#111B26',
    borderRadius: 8,
    padding: 12,
    color: '#E8EDF2',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  saveButton: {
    backgroundColor: '#1A2B3C',
    borderRadius: 8,
    paddingVertical: 12,
    alignItems: 'center',
  },
  saveButtonText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },

  // Danger
  dangerTitle: {
    color: '#FF3B30',
  },
  dangerButton: {
    borderWidth: 1,
    borderColor: '#FF3B30',
    borderRadius: 8,
    paddingVertical: 12,
    alignItems: 'center',
  },
  dangerButtonText: {
    color: '#FF3B30',
    fontSize: 15,
    fontWeight: '600',
  },
});
