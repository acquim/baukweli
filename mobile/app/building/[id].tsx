/**
 * Building heatmap screen - shows 2D building schematic with unit risk levels
 */

import { useCallback, useState } from 'react';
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
  const [showTechnicalNodes, setShowTechnicalNodes] = useState(false);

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
          router.push(`/ticket/${response.items[0].id}`);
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
        <ActivityIndicator size="large" color="#4f8cff" />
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
        <View style={styles.legendHeader}>
          <Text style={styles.legendTitle}>Risk Levels</Text>
          <TouchableOpacity
            style={[
              styles.technicalToggle,
              showTechnicalNodes && styles.technicalToggleActive,
            ]}
            onPress={() => setShowTechnicalNodes(!showTechnicalNodes)}
            activeOpacity={0.7}
          >
            <Text style={[
              styles.technicalToggleText,
              showTechnicalNodes && styles.technicalToggleTextActive,
            ]}>
              🔧 Technical Nodes{showTechnicalNodes ? ' ON' : ''}
            </Text>
          </TouchableOpacity>
        </View>
        <View style={styles.legendRow}>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#4ade80' }]} />
            <Text style={styles.legendText}>Low</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#ffd93d' }]} />
            <Text style={styles.legendText}>Medium</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#ff9f43' }]} />
            <Text style={styles.legendText}>High</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#ff4444' }]} />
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
        showTechnicalNodes={showTechnicalNodes}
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
                <Text style={styles.unitId}>Unit {unit.unit_id}</Text>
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
      return '#ff4444';
    case 'high':
      return '#ff9f43';
    case 'medium':
      return '#ffd93d';
    default:
      return '#4ade80';
  }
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
  errorText: {
    color: '#ff4444',
    fontSize: 16,
  },
  header: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  buildingId: {
    color: '#fff',
    fontSize: 24,
    fontWeight: 'bold',
  },
  buildingAddress: {
    color: '#888',
    fontSize: 14,
    marginTop: 4,
  },
  statsRow: {
    flexDirection: 'row',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  statItem: {
    flex: 1,
    alignItems: 'center',
  },
  statValue: {
    color: '#fff',
    fontSize: 28,
    fontWeight: 'bold',
  },
  openCount: {
    color: '#ff9f43',
  },
  statLabel: {
    color: '#888',
    fontSize: 12,
    marginTop: 4,
  },
  legend: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  legendHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  legendTitle: {
    color: '#888',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
  },
  technicalToggle: {
    backgroundColor: '#1a1a2e',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  technicalToggleActive: {
    backgroundColor: 'rgba(79, 140, 255, 0.15)',
    borderColor: '#4f8cff',
  },
  technicalToggleText: {
    color: '#888',
    fontSize: 12,
    fontWeight: '600',
  },
  technicalToggleTextActive: {
    color: '#4f8cff',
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
    color: '#aaa',
    fontSize: 12,
  },
  unitsList: {
    padding: 16,
  },
  unitsTitle: {
    color: '#888',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 12,
  },
  unitCard: {
    backgroundColor: '#1a1a2e',
    borderRadius: 10,
    padding: 14,
    marginBottom: 10,
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  unitHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  unitId: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  riskBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  riskBadgeText: {
    color: '#fff',
    fontSize: 10,
    fontWeight: 'bold',
  },
  unitInfo: {
    color: '#888',
    fontSize: 13,
  },
  ghostBadge: {
    color: '#ff9f43',
    fontSize: 12,
    marginTop: 6,
  },
});
