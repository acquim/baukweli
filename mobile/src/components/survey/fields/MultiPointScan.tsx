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
    if (reading >= 80) return '#FF3B30';
    if (reading >= 60) return '#FFAB00';
    if (reading >= 40) return '#FFD600';
    return '#00C853';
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
                placeholderTextColor="#3A5268"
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
            <View style={[styles.legendDot, { backgroundColor: '#00C853' }]} />
            <Text style={styles.legendText}>&lt;40% Normal</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FFD600' }]} />
            <Text style={styles.legendText}>40-60% Monitor</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FFAB00' }]} />
            <Text style={styles.legendText}>60-80% Risk</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FF3B30' }]} />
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
    color: '#8FA3B8',
    fontSize: 14,
    marginBottom: 8,
  },
  required: {
    color: '#FF3B30',
  },
  mandatory: {
    color: '#FFAB00',
    fontSize: 12,
    marginBottom: 12,
  },
  pointsContainer: {
    backgroundColor: '#111B26',
    borderRadius: 10,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  pointRow: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: 14,
    minHeight: 56,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  pointNumber: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#1A2B3C',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  pointNumberText: {
    color: '#E8EDF2',
    fontSize: 12,
    fontWeight: 'bold',
  },
  pointInfo: {
    flex: 1,
  },
  pointLabel: {
    color: '#E8EDF2',
    fontSize: 14,
  },
  readingContainer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  readingInput: {
    width: 72,
    backgroundColor: '#0A1018',
    borderRadius: 6,
    padding: 10,
    minHeight: 48,
    color: '#E8EDF2',
    fontSize: 16,
    textAlign: 'center',
    borderWidth: 2,
    borderColor: '#1A2B3C',
  },
  unit: {
    color: '#5A7A94',
    fontSize: 12,
    marginLeft: 6,
    width: 20,
  },
  legend: {
    marginTop: 12,
    backgroundColor: '#111B26',
    borderRadius: 8,
    padding: 10,
  },
  legendTitle: {
    color: '#5A7A94',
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
    color: '#3A5268',
    fontSize: 10,
  },
});
