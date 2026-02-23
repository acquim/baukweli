/**
 * Morning Briefing screen - shows top priority tickets for selected building
 */

import { useCallback, useMemo, useState } from 'react';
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
import type { Briefing, Building, PriorityTicket } from '@/types';

type BriefingFilter = 'open' | 'recurring' | 'flagged' | null;

export default function BriefingScreen() {
  const router = useRouter();
  const { selectedBuildingId, setSelectedBuildingId, buildings, isOnline } = useAppStore();
  const [showBuildingPicker, setShowBuildingPicker] = useState(false);
  const [activeFilter, setActiveFilter] = useState<BriefingFilter>(null);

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

  const handleTicketPress = useCallback((ticket: PriorityTicket) => {
    if (ticket.status === 'work_done') {
      // Navigate directly to verification inspection for WORK_DONE tickets
      router.push({
        pathname: `/inspection/${ticket.id}`,
        params: { origin: 'Briefing', inspectionType: 'verification' },
      });
    } else {
      router.push({ pathname: `/ticket/${ticket.id}`, params: { origin: 'Briefing' } });
    }
  }, [router]);

  const handleViewHeatmap = useCallback(() => {
    if (selectedBuildingId) {
      router.push(`/building/${selectedBuildingId}`);
    }
  }, [router, selectedBuildingId]);

  const handleFilterPress = useCallback((filter: BriefingFilter) => {
    setActiveFilter((prev) => (prev === filter ? null : filter));
  }, []);

  const filteredPriorities = useMemo(() => {
    if (!briefing?.priorities) return [];
    if (!activeFilter) return briefing.priorities;

    return briefing.priorities.filter((ticket: PriorityTicket) => {
      switch (activeFilter) {
        case 'open':
          return true; // all priorities are open tickets
        case 'recurring':
          return ticket.is_ghost;
        case 'flagged':
          return ticket.human_flagged;
        default:
          return true;
      }
    });
  }, [briefing?.priorities, activeFilter]);

  if (loadingBuildings) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#00F2FF" />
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
          tintColor="#00F2FF"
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
              <ActivityIndicator size="small" color="#00F2FF" />
            </View>
          ) : briefing ? (
            <>
              {/* Filter Buttons */}
              <View style={styles.statsRow}>
                <TouchableOpacity
                  style={[
                    styles.statItem,
                    activeFilter === 'open' && styles.statItemActive,
                  ]}
                  onPress={() => handleFilterPress('open')}
                  activeOpacity={0.7}
                >
                  <Text style={[
                    styles.statValue,
                    activeFilter === 'open' && styles.statValueActive,
                  ]}>
                    {briefing.total_open_tickets}
                  </Text>
                  <Text style={[
                    styles.statLabel,
                    activeFilter === 'open' && styles.statLabelActive,
                  ]}>
                    Open
                  </Text>
                </TouchableOpacity>
                <TouchableOpacity
                  style={[
                    styles.statItem,
                    activeFilter === 'recurring' && styles.statItemRecurring,
                  ]}
                  onPress={() => handleFilterPress('recurring')}
                  activeOpacity={0.7}
                >
                  <Text style={[
                    styles.statValue,
                    { color: '#FFAB00' },
                    activeFilter === 'recurring' && styles.statValueActive,
                  ]}>
                    {briefing.ghost_count}
                  </Text>
                  <Text style={[
                    styles.statLabel,
                    activeFilter === 'recurring' && styles.statLabelActive,
                  ]}>
                    Recurring
                  </Text>
                </TouchableOpacity>
                <TouchableOpacity
                  style={[
                    styles.statItem,
                    activeFilter === 'flagged' && styles.statItemFlagged,
                  ]}
                  onPress={() => handleFilterPress('flagged')}
                  activeOpacity={0.7}
                >
                  <Text style={[
                    styles.statValue,
                    { color: '#FF3B30' },
                    activeFilter === 'flagged' && styles.statValueActive,
                  ]}>
                    {briefing.human_flagged_count}
                  </Text>
                  <Text style={[
                    styles.statLabel,
                    activeFilter === 'flagged' && styles.statLabelActive,
                  ]}>
                    Flagged
                  </Text>
                </TouchableOpacity>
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
                <View style={styles.sectionHeader}>
                  <Text style={styles.sectionTitle}>
                    {activeFilter
                      ? `${activeFilter.charAt(0).toUpperCase() + activeFilter.slice(1)} Tickets`
                      : 'Top Priorities'}
                  </Text>
                  {activeFilter && (
                    <TouchableOpacity onPress={() => setActiveFilter(null)}>
                      <Text style={styles.clearFilterText}>Clear filter</Text>
                    </TouchableOpacity>
                  )}
                </View>
                {filteredPriorities.length > 0 ? (
                  filteredPriorities.map((ticket, index) => (
                    <PriorityCard
                      key={ticket.id}
                      ticket={ticket}
                      rank={index + 1}
                      onPress={() => handleTicketPress(ticket)}
                    />
                  ))
                ) : (
                  <Text style={styles.emptyText}>
                    {activeFilter
                      ? `No ${activeFilter} tickets for this building.`
                      : 'No open tickets for this building.'}
                  </Text>
                )}
              </View>

              {/* Completed Today */}
              {briefing.completed_today && briefing.completed_today.length > 0 && (
                <View style={styles.section}>
                  <View style={styles.sectionHeader}>
                    <Text style={styles.sectionTitle}>
                      Completed Today ({briefing.completed_today.length})
                    </Text>
                  </View>
                  {briefing.completed_today.map((ticket, index) => (
                    <PriorityCard
                      key={ticket.id}
                      ticket={ticket}
                      rank={index + 1}
                      onPress={() => handleTicketPress(ticket)}
                      isCompleted
                    />
                  ))}
                </View>
              )}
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
    backgroundColor: '#0A1018',
  },
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0A1018',
  },
  loadingText: {
    color: '#5A7A94',
    marginTop: 12,
  },
  loadingContainer: {
    padding: 40,
    alignItems: 'center',
  },
  section: {
    padding: 16,
  },
  sectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  sectionTitle: {
    color: '#5A7A94',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
  },
  clearFilterText: {
    color: '#00F2FF',
    fontSize: 12,
    fontWeight: '600',
  },
  buildingSelector: {
    backgroundColor: '#111B26',
    padding: 16,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  buildingName: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: 'bold',
  },
  buildingAddress: {
    color: '#5A7A94',
    fontSize: 14,
    marginTop: 4,
  },
  placeholderText: {
    color: '#3A5268',
    fontSize: 16,
  },
  dropdownArrow: {
    position: 'absolute',
    right: 16,
    top: 20,
    color: '#5A7A94',
  },
  buildingList: {
    marginTop: 8,
    backgroundColor: '#111B26',
    borderRadius: 12,
    borderWidth: 1,
    borderColor: '#1A2B3C',
    overflow: 'hidden',
  },
  buildingItem: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  buildingItemSelected: {
    backgroundColor: 'rgba(0, 242, 255, 0.1)',
  },
  buildingItemName: {
    color: '#E8EDF2',
    fontSize: 16,
    fontWeight: '600',
  },
  buildingItemAddress: {
    color: '#5A7A94',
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
    backgroundColor: '#111B26',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
    marginHorizontal: 4,
    borderWidth: 2,
    borderColor: 'transparent',
    minHeight: 48,
  },
  statItemActive: {
    borderColor: '#00F2FF',
    backgroundColor: 'rgba(0, 242, 255, 0.12)',
  },
  statItemRecurring: {
    borderColor: '#FFAB00',
    backgroundColor: 'rgba(255, 171, 0, 0.12)',
  },
  statItemFlagged: {
    borderColor: '#FF3B30',
    backgroundColor: 'rgba(255, 59, 48, 0.12)',
  },
  statValue: {
    color: '#00F2FF',
    fontSize: 28,
    fontWeight: 'bold',
  },
  statValueActive: {
    color: '#E8EDF2',
  },
  statLabel: {
    color: '#5A7A94',
    fontSize: 12,
    marginTop: 4,
  },
  statLabelActive: {
    color: '#B8C8D8',
  },
  actionsRow: {
    flexDirection: 'row',
    paddingHorizontal: 16,
    marginBottom: 8,
  },
  actionButton: {
    flex: 1,
    backgroundColor: '#00F2FF',
    padding: 14,
    borderRadius: 10,
    alignItems: 'center',
  },
  actionButtonText: {
    color: '#E8EDF2',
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
    color: '#E8EDF2',
    fontSize: 20,
    fontWeight: 'bold',
    marginBottom: 8,
  },
  emptyText: {
    color: '#5A7A94',
    fontSize: 14,
    textAlign: 'center',
  },
  offlineBanner: {
    backgroundColor: '#FFAB00',
    padding: 12,
    margin: 16,
    borderRadius: 8,
    alignItems: 'center',
  },
  offlineText: {
    color: '#111B26',
    fontWeight: '600',
  },
});
