/**
 * Multi-point scan field for moisture readings etc.
 */

import { View, Text, StyleSheet, TextInput } from 'react-native';
import type { SurveyField } from '@/types';

interface MultiPointScanProps {
  field: SurveyField;
  value: Record<string, number>;
  onChange: (data: Record<string, number>) => void;
}

export function MultiPointScan({ field, value, onChange }: MultiPointScanProps) {
  const scanPoints = field.scanPoints || [];

  const handlePointChange = (pointId: string, reading: string) => {
    const num = parseFloat(reading);
    onChange({
      ...value,
      [pointId]: isNaN(num) ? 0 : num,
    });
  };

  const getReadingColor = (reading: number): string => {
    // For moisture readings, higher = worse
    if (reading >= 80) return '#ff4444';
    if (reading >= 60) return '#ff9f43';
    if (reading >= 40) return '#ffd93d';
    return '#4ade80';
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>
        {field.label}
        {field.required && <Text style={styles.required}> *</Text>}
      </Text>
      {field.mandatory && (
        <Text style={styles.mandatory}>⚠️ Mandatory for this category</Text>
      )}

      <View style={styles.pointsContainer}>
        {scanPoints.map((point, index) => (
          <View key={point.id} style={styles.pointRow}>
            <View style={styles.pointNumber}>
              <Text style={styles.pointNumberText}>{index + 1}</Text>
            </View>

            <View style={styles.pointInfo}>
              <Text style={styles.pointLabel}>{point.label}</Text>
            </View>

            <View style={styles.readingContainer}>
              <TextInput
                style={[
                  styles.readingInput,
                  value[point.id] !== undefined && {
                    borderColor: getReadingColor(value[point.id]),
                  },
                ]}
                value={value[point.id] !== undefined ? String(value[point.id]) : ''}
                onChangeText={(text) => handlePointChange(point.id, text)}
                keyboardType="numeric"
                placeholder="--"
                placeholderTextColor="#666"
              />
              <Text style={styles.unit}>{point.unit}</Text>
            </View>
          </View>
        ))}
      </View>

      {/* Legend */}
      <View style={styles.legend}>
        <Text style={styles.legendTitle}>Reading Guide:</Text>
        <View style={styles.legendRow}>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#4ade80' }]} />
            <Text style={styles.legendText}>&lt;40% Normal</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#ffd93d' }]} />
            <Text style={styles.legendText}>40-60% Monitor</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#ff9f43' }]} />
            <Text style={styles.legendText}>60-80% Risk</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#ff4444' }]} />
            <Text style={styles.legendText}>&gt;80% Critical</Text>
          </View>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginBottom: 16,
  },
  label: {
    color: '#aaa',
    fontSize: 14,
    marginBottom: 8,
  },
  required: {
    color: '#ff4444',
  },
  mandatory: {
    color: '#ff9f43',
    fontSize: 12,
    marginBottom: 12,
  },
  pointsContainer: {
    backgroundColor: '#1a1a2e',
    borderRadius: 10,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  pointRow: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    minHeight: 56,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  pointNumber: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#2a2a4e',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  pointNumberText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: 'bold',
  },
  pointInfo: {
    flex: 1,
  },
  pointLabel: {
    color: '#fff',
    fontSize: 14,
  },
  readingContainer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  readingInput: {
    width: 72,
    backgroundColor: '#0f0f1e',
    borderRadius: 6,
    padding: 10,
    minHeight: 48,
    color: '#fff',
    fontSize: 16,
    textAlign: 'center',
    borderWidth: 2,
    borderColor: '#2a2a4e',
  },
  unit: {
    color: '#888',
    fontSize: 12,
    marginLeft: 6,
    width: 20,
  },
  legend: {
    marginTop: 12,
    backgroundColor: '#1a1a2e',
    borderRadius: 8,
    padding: 10,
  },
  legendTitle: {
    color: '#888',
    fontSize: 11,
    marginBottom: 6,
  },
  legendRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  legendItem: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  legendDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 4,
  },
  legendText: {
    color: '#666',
    fontSize: 10,
  },
});
