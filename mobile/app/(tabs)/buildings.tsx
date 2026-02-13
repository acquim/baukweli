/**
 * Buildings list screen
 */

import { useCallback, useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  FlatList,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { useRouter } from 'expo-router';
import { useQuery } from '@tanstack/react-query';
import { useAppStore } from '@/store';
import { apiClient } from '@/services/api/client';
import { database } from '@/services/database/schema';
import type { Building } from '@/types';

function BuildingCard({
  building,
  onPress,
  hasPendingSync,
}: {
  building: Building;
  onPress: () => void;
  hasPendingSync: boolean;
}) {
  const getRiskColor = (score: number) => {
    if (score >= 80) return '#ff4444';
    if (score >= 50) return '#ff9f43';
    if (score >= 20) return '#ffd93d';
    return '#4ade80';
  };

  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.7}>
      <View style={styles.cardHeader}>
        <View style={styles.erpIdRow}>
          <Text style={styles.erpId}>{building.erp_id}</Text>
          {hasPendingSync && <View style={styles.syncDot} />}
        </View>
        <View
          style={[
            styles.riskBadge,
            { backgroundColor: getRiskColor(building.risk_score) },
          ]}
        >
          <Text style={styles.riskText}>{Math.round(building.risk_score)}</Text>
        </View>
      </View>
      <Text style={styles.address} numberOfLines={2}>
        {building.address}
      </Text>
      <View style={styles.cardFooter}>
        <Text style={styles.unitInfo}>
          {building.floor_count} floors • {building.units_per_floor} units/floor
        </Text>
      </View>
    </TouchableOpacity>
  );
}

export default function BuildingsScreen() {
  const router = useRouter();
  const { buildings, setBuildings, isOnline, pendingSyncCount } = useAppStore();
  const [pendingSyncBuildingIds, setPendingSyncBuildingIds] = useState<Set<string>>(new Set());

  const { isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['buildings'],
    queryFn: async () => {
      const response = await apiClient.getBuildings(1, 100);
      setBuildings(response.items);
      return response.items;
    },
    enabled: isOnline,
  });

  // Refresh pending sync buildings when pendingSyncCount changes
  useEffect(() => {
    const loadPendingSync = async () => {
      try {
        const buildingIds = await database.getBuildingsWithPendingSync();
        setPendingSyncBuildingIds(new Set(buildingIds));
      } catch {
        // DB may not be initialized yet
      }
    };
    loadPendingSync();
  }, [pendingSyncCount]);

  const handleBuildingPress = useCallback(
    (building: Building) => {
      router.push(`/building/${building.id}`);
    },
    [router]
  );

  const renderBuilding = useCallback(
    ({ item }: { item: Building }) => (
      <BuildingCard
        building={item}
        onPress={() => handleBuildingPress(item)}
        hasPendingSync={pendingSyncBuildingIds.has(item.id)}
      />
    ),
    [handleBuildingPress, pendingSyncBuildingIds]
  );

  if (isLoading && buildings.length === 0) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#4f8cff" />
        <Text style={styles.loadingText}>Loading buildings...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      {!isOnline && (
        <View style={styles.offlineBanner}>
          <Text style={styles.offlineText}>📵 Offline - showing cached data</Text>
        </View>
      )}

      <FlatList
        data={buildings}
        renderItem={renderBuilding}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        refreshControl={
          <RefreshControl
            refreshing={isRefetching}
            onRefresh={() => refetch()}
            tintColor="#4f8cff"
          />
        }
        ListEmptyComponent={
          <View style={styles.emptyContainer}>
            <Text style={styles.emptyIcon}>🏢</Text>
            <Text style={styles.emptyTitle}>No Buildings</Text>
            <Text style={styles.emptyText}>
              No buildings found. Pull down to refresh.
            </Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f0f1e',
  },
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0f0f1e',
  },
  loadingText: {
    color: '#888',
    marginTop: 12,
  },
  listContent: {
    padding: 16,
  },
  card: {
    backgroundColor: '#1a1a2e',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  erpIdRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  erpId: {
    color: '#fff',
    fontSize: 18,
    fontWeight: 'bold',
  },
  syncDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: '#ff9f43',
  },
  riskBadge: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 12,
  },
  riskText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: 'bold',
  },
  address: {
    color: '#aaa',
    fontSize: 14,
    lineHeight: 20,
  },
  cardFooter: {
    marginTop: 12,
    paddingTop: 12,
    borderTopWidth: 1,
    borderTopColor: '#2a2a4e',
  },
  unitInfo: {
    color: '#666',
    fontSize: 12,
  },
  emptyContainer: {
    padding: 40,
    alignItems: 'center',
  },
  emptyIcon: {
    fontSize: 48,
    marginBottom: 16,
  },
  emptyTitle: {
    color: '#fff',
    fontSize: 20,
    fontWeight: 'bold',
    marginBottom: 8,
  },
  emptyText: {
    color: '#888',
    fontSize: 14,
    textAlign: 'center',
  },
  offlineBanner: {
    backgroundColor: '#ff9f43',
    padding: 8,
    alignItems: 'center',
  },
  offlineText: {
    color: '#1a1a2e',
    fontWeight: '600',
    fontSize: 12,
  },
});
