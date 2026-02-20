/**
 * Interactive SVG wall schematic for moisture readings
 * Replaces MultiPointScan when field.interactive is true
 */

import { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  TextInput,
  Modal,
} from 'react-native';
import Svg, { Rect, Line, G, Text as SvgText, Path } from 'react-native-svg';
import type { SurveyField } from '@/types';

interface InteractiveMoistureScanProps {
  field: SurveyField;
  value: Record<string, number>;
  onChange: (data: Record<string, number>) => void;
}

interface ZoneConfig {
  id: string;
  label: string;
  // SVG zone coordinates
  x: number;
  y: number;
  width: number;
  height: number;
}

const ZONES: ZoneConfig[] = [
  { id: 'p1', label: 'Window area', x: 90, y: 60, width: 120, height: 70 },
  { id: 'p2', label: 'Ceiling corner', x: 10, y: 10, width: 70, height: 45 },
  { id: 'p3', label: 'Floor/baseboard', x: 10, y: 160, width: 280, height: 30 },
];

function getReadingColor(reading: number | undefined): string {
  if (reading === undefined) return 'rgba(26, 43, 60, 0.5)';
  if (reading >= 80) return 'rgba(255, 59, 48, 0.4)';
  if (reading >= 60) return 'rgba(255, 171, 0, 0.4)';
  if (reading >= 40) return 'rgba(255, 214, 0, 0.4)';
  return 'rgba(0, 200, 83, 0.4)';
}

function getReadingStrokeColor(reading: number | undefined): string {
  if (reading === undefined) return '#1A2B3C';
  if (reading >= 80) return '#FF3B30';
  if (reading >= 60) return '#FFAB00';
  if (reading >= 40) return '#FFD600';
  return '#00C853';
}

export function InteractiveMoistureScan({ field, value, onChange }: InteractiveMoistureScanProps) {
  const [activeZone, setActiveZone] = useState<ZoneConfig | null>(null);
  const [inputValue, setInputValue] = useState('');

  const scanPoints = field.scanPoints || [];

  // Map scan points to zones
  const zoneMap = scanPoints.map((point, index) => {
    const zone = ZONES[index] || ZONES[0];
    return { ...zone, id: point.id, label: point.label };
  });

  const handleZoneTap = (zone: ZoneConfig) => {
    setActiveZone(zone);
    const existing = value[zone.id];
    setInputValue(existing !== undefined ? String(existing) : '');
  };

  const handleDone = () => {
    if (activeZone) {
      const num = parseFloat(inputValue);
      if (!isNaN(num)) {
        onChange({ ...value, [activeZone.id]: num });
      }
      setActiveZone(null);
      setInputValue('');
    }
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

      <Text style={styles.hint}>Tap a zone to enter a moisture reading</Text>

      {/* SVG Room Cross-Section */}
      <View style={styles.svgContainer}>
        <Svg width={300} height={200} viewBox="0 0 300 200">
          {/* Room outline */}
          <Rect x={5} y={5} width={290} height={190} fill="#111B26" stroke="#1A2B3C" strokeWidth={2} rx={4} />

          {/* Ceiling line */}
          <Line x1={5} y1={55} x2={295} y2={55} stroke="#1A2B3C" strokeWidth={1} />

          {/* Floor line */}
          <Line x1={5} y1={155} x2={295} y2={155} stroke="#1A2B3C" strokeWidth={1} />

          {/* Wall texture lines */}
          <Line x1={5} y1={80} x2={5} y2={155} stroke="#1A2B3C" strokeWidth={2} />
          <Line x1={295} y1={55} x2={295} y2={155} stroke="#1A2B3C" strokeWidth={2} />

          {/* Window frame */}
          <Rect x={100} y={65} width={100} height={60} fill="#0A1018" stroke="#3A5268" strokeWidth={1.5} rx={2} />
          <Line x1={150} y1={65} x2={150} y2={125} stroke="#3A5268" strokeWidth={1} />
          <Line x1={100} y1={95} x2={200} y2={95} stroke="#3A5268" strokeWidth={1} />

          {/* Corner wall junction */}
          <Line x1={80} y1={5} x2={80} y2={55} stroke="#1A2B3C" strokeWidth={1} strokeDasharray="4 2" />

          {/* Interactive zones */}
          {zoneMap.map((zone) => {
            const reading = value[zone.id];
            return (
              <G key={zone.id}>
                <Rect
                  x={zone.x}
                  y={zone.y}
                  width={zone.width}
                  height={zone.height}
                  fill={getReadingColor(reading)}
                  stroke={getReadingStrokeColor(reading)}
                  strokeWidth={2}
                  strokeDasharray={reading === undefined ? '4 3' : '0'}
                  rx={4}
                />
                <SvgText
                  x={zone.x + zone.width / 2}
                  y={zone.y + zone.height / 2 - 6}
                  fill="#E8EDF2"
                  fontSize={10}
                  fontWeight="bold"
                  textAnchor="middle"
                >
                  {zone.label}
                </SvgText>
                <SvgText
                  x={zone.x + zone.width / 2}
                  y={zone.y + zone.height / 2 + 10}
                  fill={reading !== undefined ? '#E8EDF2' : '#3A5268'}
                  fontSize={reading !== undefined ? 14 : 10}
                  fontWeight={reading !== undefined ? 'bold' : 'normal'}
                  textAnchor="middle"
                >
                  {reading !== undefined ? `${reading}%` : 'Tap to scan'}
                </SvgText>
              </G>
            );
          })}

          {/* Labels */}
          <SvgText x={150} y={48} fill="#3A5268" fontSize={9} textAnchor="middle">CEILING</SvgText>
          <SvgText x={150} y={170} fill="#3A5268" fontSize={9} textAnchor="middle">FLOOR</SvgText>
        </Svg>

        {/* Touchable overlay for zones */}
        {zoneMap.map((zone) => (
          <TouchableOpacity
            key={zone.id}
            style={[
              styles.zoneTouchArea,
              {
                left: zone.x,
                top: zone.y,
                width: zone.width,
                height: zone.height,
              },
            ]}
            onPress={() => handleZoneTap(zone)}
            activeOpacity={0.6}
          />
        ))}
      </View>

      {/* Legend */}
      <View style={styles.legend}>
        <Text style={styles.legendTitle}>Reading Guide:</Text>
        <View style={styles.legendRow}>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#00C853' }]} />
            <Text style={styles.legendText}>&lt;40%</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FFD600' }]} />
            <Text style={styles.legendText}>40-60%</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FFAB00' }]} />
            <Text style={styles.legendText}>60-80%</Text>
          </View>
          <View style={styles.legendItem}>
            <View style={[styles.legendDot, { backgroundColor: '#FF3B30' }]} />
            <Text style={styles.legendText}>&gt;80%</Text>
          </View>
        </View>
      </View>

      {/* Input Modal */}
      <Modal
        visible={!!activeZone}
        transparent
        animationType="fade"
        onRequestClose={() => setActiveZone(null)}
      >
        <View style={styles.modalOverlay}>
          <View style={styles.modalContent}>
            <Text style={styles.modalTitle}>{activeZone?.label}</Text>
            <Text style={styles.modalSubtitle}>Enter moisture reading (%)</Text>

            <TextInput
              style={styles.modalInput}
              value={inputValue}
              onChangeText={setInputValue}
              keyboardType="numeric"
              placeholder="0"
              placeholderTextColor="#3A5268"
              autoFocus
              selectTextOnFocus
            />

            <View style={styles.modalActions}>
              <TouchableOpacity
                style={styles.modalCancelButton}
                onPress={() => setActiveZone(null)}
              >
                <Text style={styles.modalCancelText}>Cancel</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={styles.modalDoneButton}
                onPress={handleDone}
              >
                <Text style={styles.modalDoneText}>Done</Text>
              </TouchableOpacity>
            </View>
          </View>
        </View>
      </Modal>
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
    marginBottom: 8,
  },
  hint: {
    color: '#3A5268',
    fontSize: 12,
    marginBottom: 12,
    fontStyle: 'italic',
  },
  svgContainer: {
    position: 'relative',
    alignSelf: 'center',
    width: 300,
    height: 200,
    backgroundColor: '#0A1018',
    borderRadius: 10,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  zoneTouchArea: {
    position: 'absolute',
    backgroundColor: 'transparent',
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
    gap: 12,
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
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.7)',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 40,
  },
  modalContent: {
    backgroundColor: '#111B26',
    borderRadius: 16,
    padding: 24,
    width: '100%',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  modalTitle: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: 'bold',
    textAlign: 'center',
  },
  modalSubtitle: {
    color: '#5A7A94',
    fontSize: 13,
    textAlign: 'center',
    marginTop: 4,
    marginBottom: 16,
  },
  modalInput: {
    backgroundColor: '#0A1018',
    borderRadius: 10,
    padding: 16,
    color: '#E8EDF2',
    fontSize: 28,
    fontWeight: 'bold',
    textAlign: 'center',
    borderWidth: 2,
    borderColor: '#00F2FF',
    minHeight: 64,
  },
  modalActions: {
    flexDirection: 'row',
    gap: 12,
    marginTop: 16,
  },
  modalCancelButton: {
    flex: 1,
    padding: 14,
    borderRadius: 10,
    backgroundColor: '#1A2B3C',
    alignItems: 'center',
    minHeight: 48,
    justifyContent: 'center',
  },
  modalCancelText: {
    color: '#5A7A94',
    fontSize: 16,
    fontWeight: '600',
  },
  modalDoneButton: {
    flex: 1,
    padding: 14,
    borderRadius: 10,
    backgroundColor: '#00F2FF',
    alignItems: 'center',
    minHeight: 48,
    justifyContent: 'center',
  },
  modalDoneText: {
    color: '#E8EDF2',
    fontSize: 16,
    fontWeight: 'bold',
  },
});
