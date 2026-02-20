/**
 * Building heatmap screen - shows 2D building schematic with unit risk levels
 */

import { useCallback } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  Alert,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { BuildingSchematic } from '@/components/heatmap/BuildingSchematic';
import type { BuildingHeatmap, UnitRiskData } from '@/types';

export default function BuildingHeatmapScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();

  const { data: heatmap, isLoading, error } = useQuery({
    queryKey: ['heatmap', id],
    queryFn: () => apiClient.getBuildingHeatmap(id!),
    enabled: !!id,
  });

  const handleUnitPress = useCallback(
    async (unit: UnitRiskData) => {
      try {
        const response = await apiClient.getTickets({
          building_id: id,
          unit_id: unit.unit_id,
          page: 1,
          page_size: 1,
        });
        if (response.items.length > 0) {
          router.push({ pathname: `/ticket/${response.items[0].id}`, params: { origin: 'Buildings' } });
        }
      } catch {
        // Silently fail - unit may have no tickets
      }
    },
    [router, id]
  );

  if (isLoading) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#00F2FF" />
        <Text style={styles.loadingText}>Loading heatmap...</Text>
      </View>
    );
  }

  if (error || !heatmap) {
    return (
      <View style={styles.centerContainer}>
        <Text style={styles.errorText}>Failed to load building data</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container}>
      {/* Building Header */}
      <View style={styles.header}>
        <Text style={styles.buildingId}>{heatmap.erp_id}</Text>
        <Text style={styles.buildingAddress}>{heatmap.address}</Text>
      </View>

      {/* Summary Stats */}
      <View style={styles.statsRow}>
        <View style={styles.statItem}>
          <Text style={styles.statValue}>{heatmap.total_tickets}</Text>
          <Text style={styles.statLabel}>Total</Text>
        </View>
        <View style={styles.statItem}>
          <Text style={[styles.statValue, styles.openCount]}>{heatmap.total_open_tickets}</Text>
          <Text style={styles.statLabel}>Open</Text>
        </View>
        <View style={styles.statItem}>
          <Text style={styles.statValue}>{heatmap.units.length}</Text>
          <Text style={styles.statLabel}>Units</Text>
        </View>
      </View>

      {/* Legend */}
      <View style={styles.legend}>
        <Text style={styles.legendTitle}>Risk Levels</Text>
        <View style={styles.legendRow}>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#00C853' }]} />
            <Text style={styles.legendText}>Low</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FFD600' }]} />
            <Text style={styles.legendText}>Medium</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FFAB00' }]} />
            <Text style={styles.legendText}>High</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FF3B30' }]} />
            <Text style={styles.legendText}>Critical</Text>
          </View>
        </View>
      </View>

      {/* Building Schematic */}
      <BuildingSchematic
        floorCount={heatmap.floor_count}
        unitsPerFloor={heatmap.units_per_floor}
        units={heatmap.units}
        onUnitPress={handleUnitPress}
      />

      {/* Unit Details List */}
      <View style={styles.unitsList}>
        <Text style={styles.unitsTitle}>Units with Issues</Text>
        {heatmap.units
          .filter((u) => u.open_ticket_count > 0)
          .sort((a, b) => b.max_priority - a.max_priority)
          .map((unit) => (
            <TouchableOpacity
              key={unit.unit_id}
              style={styles.unitCard}
              onPress={() => handleUnitPress(unit)}
            >
              <View style={styles.unitHeader}>
                <Text style={styles.unitId}>
                  {unit.unit_id === 'unassigned' ? 'Common Area' : `Unit ${unit.unit_id}`}
                </Text>
                <View
                  style={[
                    styles.riskBadge,
                    { backgroundColor: getRiskColor(unit.risk_level) },
                  ]}
                >
                  <Text style={styles.riskBadgeText}>
                    {unit.risk_level.toUpperCase()}
                  </Text>
                </View>
              </View>
              <Text style={styles.unitInfo}>
                {unit.open_ticket_count} open ticket(s) • {unit.categories.join(', ')}
              </Text>
              {unit.has_ghost && (
                <Text style={styles.ghostBadge}>👻 Recurring issues</Text>
              )}
            </TouchableOpacity>
          ))}
      </View>
    </ScrollView>
  );
}

function getRiskColor(level: string): string {
  switch (level) {
    case 'critical':
      return '#FF3B30';
    case 'high':
      return '#FFAB00';
    case 'medium':
      return '#FFD600';
    default:
      return '#00C853';
  }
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
  errorText: {
    color: '#FF3B30',
    fontSize: 16,
  },
  header: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  buildingId: {
    color: '#E8EDF2',
    fontSize: 24,
    fontWeight: 'bold',
  },
  buildingAddress: {
    color: '#5A7A94',
    fontSize: 14,
    marginTop: 4,
  },
  statsRow: {
    flexDirection: 'row',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  statItem: {
    flex: 1,
    alignItems: 'center',
  },
  statValue: {
    color: '#E8EDF2',
    fontSize: 28,
    fontWeight: 'bold',
  },
  openCount: {
    color: '#FFAB00',
  },
  statLabel: {
    color: '#5A7A94',
    fontSize: 12,
    marginTop: 4,
  },
  legend: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  legendTitle: {
    color: '#5A7A94',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
  },
  legendRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
  },
  legendItem: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  legendDot: {
    width: 12,
    height: 12,
    borderRadius: 6,
    marginRight: 6,
  },
  legendText: {
    color: '#8FA3B8',
    fontSize: 12,
  },
  unitsList: {
    padding: 16,
  },
  unitsTitle: {
    color: '#5A7A94',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 12,
  },
  unitCard: {
    backgroundColor: '#111B26',
    borderRadius: 10,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  unitHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  unitId: {
    color: '#E8EDF2',
    fontSize: 16,
    fontWeight: '600',
  },
  riskBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  riskBadgeText: {
    color: '#E8EDF2',
    fontSize: 10,
    fontWeight: 'bold',
  },
  unitInfo: {
    color: '#5A7A94',
    fontSize: 13,
  },
  ghostBadge: {
    color: '#FFAB00',
    fontSize: 12,
    marginTop: 6,
  },
});
