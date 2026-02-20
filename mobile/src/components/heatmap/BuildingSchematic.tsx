/**
 * Building schematic SVG component showing floor/unit layout
 */

import { View, StyleSheet, TouchableOpacity, Text } from 'react-native';
import Svg, { Rect, Text as SvgText, G, Line } from 'react-native-svg';
import type { UnitRiskData } from '@/types';

interface BuildingSchematicProps {
  floorCount: number;
  unitsPerFloor: number;
  units: UnitRiskData[];
  onUnitPress: (unit: UnitRiskData) => void;
}

const UNIT_WIDTH = 60;
const UNIT_HEIGHT = 50;
const FLOOR_GAP = 8;
const UNIT_GAP = 4;
const PADDING = 16;
const FLOOR_LABEL_WIDTH = 40;

export function BuildingSchematic({
  floorCount,
  unitsPerFloor,
  units,
  onUnitPress,
}: BuildingSchematicProps) {
  // Create unit lookup map
  const unitMap = new Map<string, UnitRiskData>();
  units.forEach((unit) => {
    unitMap.set(`${unit.floor}-${unit.position}`, unit);
  });

  // Calculate dimensions
  const width = PADDING * 2 + FLOOR_LABEL_WIDTH + unitsPerFloor * UNIT_WIDTH + (unitsPerFloor - 1) * UNIT_GAP;
  const height = PADDING * 2 + floorCount * UNIT_HEIGHT + (floorCount - 1) * FLOOR_GAP;

  const getRiskColor = (level: string): string => {
    switch (level) {
      case 'critical':
        return '#FF3B30';
      case 'high':
        return '#FFAB00';
      case 'medium':
        return '#FFD600';
      case 'low':
        return '#00C853';
      default:
        return '#1A2B3C';
    }
  };

  // Generate floor labels (from top to bottom: highest floor first)
  const floors = [];
  for (let f = floorCount; f >= 1; f--) {
    floors.push(f);
  }

  return (
    <View style={styles.container}>
      <Svg width={width} height={height}>
        {/* Background */}
        <Rect
          x={0}
          y={0}
          width={width}
          height={height}
          fill="#111B26"
          rx={8}
        />

        {/* Floors and units */}
        {floors.map((floor, floorIndex) => {
          const floorY = PADDING + floorIndex * (UNIT_HEIGHT + FLOOR_GAP);

          return (
            <G key={floor}>
              {/* Floor label */}
              <SvgText
                x={PADDING + 16}
                y={floorY + UNIT_HEIGHT / 2 + 5}
                fill="#5A7A94"
                fontSize={12}
                textAnchor="middle"
              >
                {floor === 0 ? 'EG' : floor < 0 ? `B${Math.abs(floor)}` : `${floor}F`}
              </SvgText>

              {/* Floor line */}
              <Line
                x1={PADDING + FLOOR_LABEL_WIDTH}
                y1={floorY + UNIT_HEIGHT + 2}
                x2={width - PADDING}
                y2={floorY + UNIT_HEIGHT + 2}
                stroke="#1A2B3C"
                strokeWidth={1}
              />

              {/* Units */}
              {Array.from({ length: unitsPerFloor }).map((_, unitIndex) => {
                const position = unitIndex + 1;
                const unitKey = `${floor}-${position}`;
                const unitData = unitMap.get(unitKey);

                const unitX = PADDING + FLOOR_LABEL_WIDTH + unitIndex * (UNIT_WIDTH + UNIT_GAP);
                const unitY = floorY;

                const riskLevel = unitData?.risk_level || 'none';
                const fillColor = unitData ? getRiskColor(riskLevel) : '#1A2B3C';
                const hasIssues = unitData && unitData.open_ticket_count > 0;

                return (
                  <G key={unitKey}>
                    <Rect
                      x={unitX}
                      y={unitY}
                      width={UNIT_WIDTH}
                      height={UNIT_HEIGHT}
                      fill={fillColor}
                      rx={4}
                      opacity={hasIssues ? 1 : 0.3}
                      stroke={hasIssues ? '#E8EDF2' : '#1A2B3C'}
                      strokeWidth={hasIssues ? 1 : 0}
                    />

                    {/* Unit label */}
                    <SvgText
                      x={unitX + UNIT_WIDTH / 2}
                      y={unitY + UNIT_HEIGHT / 2 - 4}
                      fill="#E8EDF2"
                      fontSize={10}
                      fontWeight="bold"
                      textAnchor="middle"
                    >
                      {`${floor}${String(position).padStart(2, '0')}`}
                    </SvgText>

                    {/* Issue count */}
                    {unitData && unitData.open_ticket_count > 0 && (
                      <SvgText
                        x={unitX + UNIT_WIDTH / 2}
                        y={unitY + UNIT_HEIGHT / 2 + 12}
                        fill="rgba(232,237,242,0.8)"
                        fontSize={9}
                        textAnchor="middle"
                      >
                        {unitData.open_ticket_count} {unitData.has_ghost ? '👻' : ''}
                      </SvgText>
                    )}
                  </G>
                );
              })}
            </G>
          );
        })}

        {/* Roof indicator */}
        <SvgText
          x={width / 2}
          y={PADDING - 4}
          fill="#3A5268"
          fontSize={10}
          textAnchor="middle"
        >
          ▲ ROOF
        </SvgText>

        {/* Ground indicator */}
        <SvgText
          x={width / 2}
          y={height - 4}
          fill="#3A5268"
          fontSize={10}
          textAnchor="middle"
        >
          ▼ BASEMENT
        </SvgText>

      </Svg>

      {/* Overlay touchable areas */}
      <View style={[styles.touchOverlay, { width, height }]}>
        {floors.map((floor, floorIndex) => {
          const floorY = PADDING + floorIndex * (UNIT_HEIGHT + FLOOR_GAP);

          return Array.from({ length: unitsPerFloor }).map((_, unitIndex) => {
            const position = unitIndex + 1;
            const unitKey = `${floor}-${position}`;
            const unitData = unitMap.get(unitKey);

            if (!unitData || unitData.open_ticket_count === 0) return null;

            const unitX = PADDING + FLOOR_LABEL_WIDTH + unitIndex * (UNIT_WIDTH + UNIT_GAP);

            return (
              <TouchableOpacity
                key={unitKey}
                style={[
                  styles.touchArea,
                  {
                    left: unitX,
                    top: floorY,
                    width: UNIT_WIDTH,
                    height: UNIT_HEIGHT,
                  },
                ]}
                onPress={() => onUnitPress(unitData)}
                activeOpacity={0.7}
              />
            );
          });
        })}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    alignItems: 'center',
    padding: 16,
    position: 'relative',
  },
  touchOverlay: {
    position: 'absolute',
    top: 16,
    left: 16,
  },
  touchArea: {
    position: 'absolute',
    backgroundColor: 'transparent',
  },
});
