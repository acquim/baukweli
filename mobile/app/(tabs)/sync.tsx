/**
 * Sync status screen
 */

import { useCallback, useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  TextInput,
  Alert,
} from 'react-native';
import { useAppStore } from '@/store';
import { apiClient } from '@/services/api/client';
import { database } from '@/services/database/schema';
import { syncManager } from '@/services/sync/SyncManager';

export default function SyncScreen() {
  const {
    isOnline,
    pendingSyncCount,
    lastSyncTime,
    isSyncing,
    setIsSyncing,
    setPendingSyncCount,
    setLastSyncTime,
    apiUrl,
    setApiUrl,
  } = useAppStore();

  const [tempApiUrl, setTempApiUrl] = useState(apiUrl);
  const [healthStatus, setHealthStatus] = useState<'unknown' | 'healthy' | 'error'>('unknown');
  const [syncLog, setSyncLog] = useState<string[]>([]);

  // Check health on mount and when API URL changes
  useEffect(() => {
    checkHealth();
  }, [apiUrl]);

  // Load pending count on mount
  useEffect(() => {
    loadPendingCount();
  }, []);

  const checkHealth = async () => {
    try {
      await apiClient.healthCheck();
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
    if (isSyncing) return;

    setIsSyncing(true);
    setSyncLog((prev) => [...prev, `[${new Date().toLocaleTimeString()}] Starting sync...`]);

    try {
      const result = await syncManager.syncAll();
      setSyncLog((prev) => [
        ...prev,
        `[${new Date().toLocaleTimeString()}] Sync completed: ${result.success} success, ${result.failed} failed`,
      ]);
      setLastSyncTime(new Date().toISOString());
      await loadPendingCount();
    } catch (error) {
      setSyncLog((prev) => [
        ...prev,
        `[${new Date().toLocaleTimeString()}] Sync error: ${error}`,
      ]);
    } finally {
      setIsSyncing(false);
    }
  }, [isSyncing, setIsSyncing, setLastSyncTime, setPendingSyncCount]);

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
            setSyncLog((prev) => [
              ...prev,
              `[${new Date().toLocaleTimeString()}] Local data cleared`,
            ]);
          },
        },
      ]
    );
  }, [setPendingSyncCount]);

  return (
    <ScrollView style={styles.container}>
      {/* Connection Status */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Connection Status</Text>
        <View style={styles.statusRow}>
          <View style={[styles.statusDot, isOnline ? styles.statusOnline : styles.statusOffline]} />
          <Text style={styles.statusText}>{isOnline ? 'Online' : 'Offline'}</Text>
        </View>
        <View style={styles.statusRow}>
          <View
            style={[
              styles.statusDot,
              healthStatus === 'healthy'
                ? styles.statusOnline
                : healthStatus === 'error'
                ? styles.statusOffline
                : styles.statusUnknown,
            ]}
          />
          <Text style={styles.statusText}>
            API:{' '}
            {healthStatus === 'healthy'
              ? 'Connected'
              : healthStatus === 'error'
              ? 'Error'
              : 'Checking...'}
          </Text>
        </View>
      </View>

      {/* API Configuration */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>API Configuration</Text>
        <TextInput
          style={styles.input}
          value={tempApiUrl}
          onChangeText={setTempApiUrl}
          placeholder="API URL"
          placeholderTextColor="#666"
          autoCapitalize="none"
          autoCorrect={false}
        />
        <TouchableOpacity
          style={[styles.button, styles.secondaryButton]}
          onPress={handleSaveApiUrl}
        >
          <Text style={styles.buttonText}>Save & Reconnect</Text>
        </TouchableOpacity>
      </View>

      {/* Sync Status */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Sync Status</Text>
        <View style={styles.syncInfo}>
          <View style={styles.syncRow}>
            <Text style={styles.syncLabel}>Pending Items:</Text>
            <Text style={[styles.syncValue, pendingSyncCount > 0 && styles.syncPending]}>
              {pendingSyncCount}
            </Text>
          </View>
          <View style={styles.syncRow}>
            <Text style={styles.syncLabel}>Last Sync:</Text>
            <Text style={styles.syncValue}>
              {lastSyncTime
                ? new Date(lastSyncTime).toLocaleString()
                : 'Never'}
            </Text>
          </View>
        </View>

        <TouchableOpacity
          style={[styles.button, styles.primaryButton, isSyncing && styles.buttonDisabled]}
          onPress={handleSyncNow}
          disabled={isSyncing || !isOnline}
        >
          {isSyncing ? (
            <ActivityIndicator color="#fff" size="small" />
          ) : (
            <Text style={styles.buttonText}>🔄 Sync Now</Text>
          )}
        </TouchableOpacity>

        {!isOnline && (
          <Text style={styles.offlineNote}>Sync requires internet connection</Text>
        )}
      </View>

      {/* Sync Log */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Sync Log</Text>
        <View style={styles.logContainer}>
          {syncLog.length > 0 ? (
            syncLog.slice(-10).map((log, index) => (
              <Text key={index} style={styles.logText}>
                {log}
              </Text>
            ))
          ) : (
            <Text style={styles.emptyLog}>No sync activity yet</Text>
          )}
        </View>
      </View>

      {/* Danger Zone */}
      <View style={styles.section}>
        <Text style={[styles.sectionTitle, styles.dangerTitle]}>Danger Zone</Text>
        <TouchableOpacity
          style={[styles.button, styles.dangerButton]}
          onPress={handleClearData}
        >
          <Text style={styles.buttonText}>🗑️ Clear Local Data</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f0f1e',
  },
  section: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  sectionTitle: {
    color: '#888',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 12,
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
  },
  statusDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    marginRight: 8,
  },
  statusOnline: {
    backgroundColor: '#4ade80',
  },
  statusOffline: {
    backgroundColor: '#ff4444',
  },
  statusUnknown: {
    backgroundColor: '#888',
  },
  statusText: {
    color: '#fff',
    fontSize: 14,
  },
  input: {
    backgroundColor: '#1a1a2e',
    borderRadius: 8,
    padding: 12,
    color: '#fff',
    borderWidth: 1,
    borderColor: '#2a2a4e',
    marginBottom: 12,
  },
  button: {
    padding: 14,
    borderRadius: 8,
    alignItems: 'center',
    marginBottom: 8,
  },
  primaryButton: {
    backgroundColor: '#4f8cff',
  },
  secondaryButton: {
    backgroundColor: '#2a2a4e',
  },
  dangerButton: {
    backgroundColor: '#ff4444',
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  syncInfo: {
    backgroundColor: '#1a1a2e',
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
  },
  syncRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  syncLabel: {
    color: '#888',
    fontSize: 14,
  },
  syncValue: {
    color: '#fff',
    fontSize: 14,
  },
  syncPending: {
    color: '#ff9f43',
    fontWeight: 'bold',
  },
  offlineNote: {
    color: '#ff9f43',
    fontSize: 12,
    textAlign: 'center',
    marginTop: 8,
  },
  logContainer: {
    backgroundColor: '#1a1a2e',
    borderRadius: 8,
    padding: 12,
    maxHeight: 200,
  },
  logText: {
    color: '#888',
    fontSize: 12,
    fontFamily: 'monospace',
    marginBottom: 4,
  },
  emptyLog: {
    color: '#666',
    fontSize: 12,
    fontStyle: 'italic',
  },
  dangerTitle: {
    color: '#ff4444',
  },
});
