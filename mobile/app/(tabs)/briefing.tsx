/**
 * Morning Briefing screen - shows top priority tickets for selected building
 */

import { useCallback, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { useRouter } from 'expo-router';
import { useQuery } from '@tanstack/react-query';
import { useAppStore } from '@/store';
import { apiClient } from '@/services/api/client';
import { PriorityCard } from '@/components/briefing/PriorityCard';
import type { Briefing, Building } from '@/types';

export default function BriefingScreen() {
  const router = useRouter();
  const { selectedBuildingId, setSelectedBuildingId, buildings, isOnline } = useAppStore();
  const [showBuildingPicker, setShowBuildingPicker] = useState(false);

  // Fetch buildings if not loaded
  const { isLoading: loadingBuildings } = useQuery({
    queryKey: ['buildings'],
    queryFn: async () => {
      const response = await apiClient.getBuildings(1, 100);
      useAppStore.getState().setBuildings(response.items);
      return response.items;
    },
    enabled: buildings.length === 0 && isOnline,
  });

  // Fetch briefing for selected building
  const {
    data: briefing,
    isLoading: loadingBriefing,
    refetch,
    isRefetching,
  } = useQuery({
    queryKey: ['briefing', selectedBuildingId],
    queryFn: async () => {
      if (!selectedBuildingId) return null;
      const data = await apiClient.getBuildingPriorities(selectedBuildingId, 5);
      useAppStore.getState().setCurrentBriefing(data);
      return data;
    },
    enabled: !!selectedBuildingId && isOnline,
  });

  const selectedBuilding = buildings.find((b) => b.id === selectedBuildingId);

  const handleSelectBuilding = useCallback((building: Building) => {
    setSelectedBuildingId(building.id);
    setShowBuildingPicker(false);
  }, [setSelectedBuildingId]);

  const handleTicketPress = useCallback((ticketId: string) => {
    router.push(`/ticket/${ticketId}`);
  }, [router]);

  const handleViewHeatmap = useCallback(() => {
    if (selectedBuildingId) {
      router.push(`/building/${selectedBuildingId}`);
    }
  }, [router, selectedBuildingId]);

  if (loadingBuildings) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#4f8cff" />
        <Text style={styles.loadingText}>Loading buildings...</Text>
      </View>
    );
  }

  return (
    <ScrollView
      style={styles.container}
      refreshControl={
        <RefreshControl
          refreshing={isRefetching}
          onRefresh={() => refetch()}
          tintColor="#4f8cff"
        />
      }
    >
      {/* Building Selector */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Selected Building</Text>
        <TouchableOpacity
          style={styles.buildingSelector}
          onPress={() => setShowBuildingPicker(!showBuildingPicker)}
        >
          {selectedBuilding ? (
            <>
              <Text style={styles.buildingName}>{selectedBuilding.erp_id}</Text>
              <Text style={styles.buildingAddress}>{selectedBuilding.address}</Text>
            </>
          ) : (
            <Text style={styles.placeholderText}>Select a building...</Text>
          )}
          <Text style={styles.dropdownArrow}>{showBuildingPicker ? '▲' : '▼'}</Text>
        </TouchableOpacity>

        {showBuildingPicker && (
          <View style={styles.buildingList}>
            {buildings.map((building) => (
              <TouchableOpacity
                key={building.id}
                style={[
                  styles.buildingItem,
                  building.id === selectedBuildingId && styles.buildingItemSelected,
                ]}
                onPress={() => handleSelectBuilding(building)}
              >
                <Text style={styles.buildingItemName}>{building.erp_id}</Text>
                <Text style={styles.buildingItemAddress}>{building.address}</Text>
              </TouchableOpacity>
            ))}
          </View>
        )}
      </View>

      {/* Briefing Content */}
      {selectedBuildingId && (
        <>
          {loadingBriefing ? (
            <View style={styles.loadingContainer}>
              <ActivityIndicator size="small" color="#4f8cff" />
            </View>
          ) : briefing ? (
            <>
              {/* Stats Summary */}
              <View style={styles.statsRow}>
                <View style={styles.statItem}>
                  <Text style={styles.statValue}>{briefing.total_open_tickets}</Text>
                  <Text style={styles.statLabel}>Open</Text>
                </View>
                <View style={styles.statItem}>
                  <Text style={[styles.statValue, { color: '#ff9f43' }]}>
                    {briefing.ghost_count}
                  </Text>
                  <Text style={styles.statLabel}>Recurring</Text>
                </View>
                <View style={styles.statItem}>
                  <Text style={[styles.statValue, { color: '#ff4444' }]}>
                    {briefing.human_flagged_count}
                  </Text>
                  <Text style={styles.statLabel}>Flagged</Text>
                </View>
              </View>

              {/* Quick Actions */}
              <View style={styles.actionsRow}>
                <TouchableOpacity
                  style={styles.actionButton}
                  onPress={handleViewHeatmap}
                >
                  <Text style={styles.actionButtonText}>🗺️ View Heatmap</Text>
                </TouchableOpacity>
              </View>

              {/* Priority Tickets */}
              <View style={styles.section}>
                <Text style={styles.sectionTitle}>Top Priorities</Text>
                {briefing.priorities.length > 0 ? (
                  briefing.priorities.map((ticket, index) => (
                    <PriorityCard
                      key={ticket.id}
                      ticket={ticket}
                      rank={index + 1}
                      onPress={() => handleTicketPress(ticket.id)}
                    />
                  ))
                ) : (
                  <Text style={styles.emptyText}>No open tickets for this building.</Text>
                )}
              </View>
            </>
          ) : (
            <Text style={styles.emptyText}>Could not load briefing data.</Text>
          )}
        </>
      )}

      {!selectedBuildingId && (
        <View style={styles.emptyContainer}>
          <Text style={styles.emptyIcon}>📋</Text>
          <Text style={styles.emptyTitle}>No Building Selected</Text>
          <Text style={styles.emptyText}>
            Select a building above to see your morning briefing.
          </Text>
        </View>
      )}

      {/* Offline indicator */}
      {!isOnline && (
        <View style={styles.offlineBanner}>
          <Text style={styles.offlineText}>📵 Offline Mode</Text>
        </View>
      )}
    </ScrollView>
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
  loadingContainer: {
    padding: 40,
    alignItems: 'center',
  },
  section: {
    padding: 16,
  },
  sectionTitle: {
    color: '#888',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 8,
  },
  buildingSelector: {
    backgroundColor: '#1a1a2e',
    padding: 16,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  buildingName: {
    color: '#fff',
    fontSize: 18,
    fontWeight: 'bold',
  },
  buildingAddress: {
    color: '#888',
    fontSize: 14,
    marginTop: 4,
  },
  placeholderText: {
    color: '#666',
    fontSize: 16,
  },
  dropdownArrow: {
    position: 'absolute',
    right: 16,
    top: 20,
    color: '#888',
  },
  buildingList: {
    marginTop: 8,
    backgroundColor: '#1a1a2e',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#2a2a4e',
    overflow: 'hidden',
  },
  buildingItem: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  buildingItemSelected: {
    backgroundColor: 'rgba(79, 140, 255, 0.1)',
  },
  buildingItemName: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  buildingItemAddress: {
    color: '#888',
    fontSize: 13,
    marginTop: 2,
  },
  statsRow: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    marginBottom: 16,
  },
  statItem: {
    flex: 1,
    backgroundColor: '#1a1a2e',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
    marginHorizontal: 4,
  },
  statValue: {
    color: '#4f8cff',
    fontSize: 28,
    fontWeight: 'bold',
  },
  statLabel: {
    color: '#888',
    fontSize: 12,
    marginTop: 4,
  },
  actionsRow: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    marginBottom: 8,
  },
  actionButton: {
    flex: 1,
    backgroundColor: '#4f8cff',
    padding: 14,
    borderRadius: 10,
    alignItems: 'center',
  },
  actionButtonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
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
    padding: 12,
    margin: 16,
    borderRadius: 8,
    alignItems: 'center',
  },
  offlineText: {
    color: '#1a1a2e',
    fontWeight: '600',
  },
});
