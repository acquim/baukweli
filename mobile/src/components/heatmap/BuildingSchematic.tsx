/**
 * Building schematic SVG component showing floor/unit layout
 */

import { View, StyleSheet, TouchableOpacity, Text } from 'react-native';
import Svg, { Rect, Text as SvgText, G, Line, Circle, Path } from 'react-native-svg';
import type { UnitRiskData } from '@/types';

interface BuildingSchematicProps {
  floorCount: number;
  unitsPerFloor: number;
  units: UnitRiskData[];
  onUnitPress: (unit: UnitRiskData) => void;
  showTechnicalNodes?: boolean;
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
  showTechnicalNodes,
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
        return '#ff4444';
      case 'high':
        return '#ff9f43';
      case 'medium':
        return '#ffd93d';
      case 'low':
        return '#4ade80';
      default:
        return '#2a2a4e';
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
          fill="#1a1a2e"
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
                fill="#888"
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
                stroke="#2a2a4e"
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
                const fillColor = unitData ? getRiskColor(riskLevel) : '#2a2a4e';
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
                      stroke={hasIssues ? '#fff' : '#2a2a4e'}
                      strokeWidth={hasIssues ? 1 : 0}
                    />

                    {/* Unit label */}
                    <SvgText
                      x={unitX + UNIT_WIDTH / 2}
                      y={unitY + UNIT_HEIGHT / 2 - 4}
                      fill="#fff"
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
                        fill="rgba(255,255,255,0.8)"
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
          fill="#666"
          fontSize={10}
          textAnchor="middle"
        >
          ▲ ROOF
        </SvgText>

        {/* Ground indicator */}
        <SvgText
          x={width / 2}
          y={height - 4}
          fill="#666"
          fontSize={10}
          textAnchor="middle"
        >
          ▼ BASEMENT
        </SvgText>

        {/* Technical Nodes Overlay */}
        {showTechnicalNodes && floors.map((floor, floorIndex) => {
          const floorY = PADDING + floorIndex * (UNIT_HEIGHT + FLOOR_GAP);
          const isBasement = floorIndex === floors.length - 1; // Bottom floor
          const isTopFloor = floorIndex === 0; // Top floor

          return (
            <G key={`tech-${floor}`}>
              {Array.from({ length: unitsPerFloor }).map((_, unitIndex) => {
                const unitX = PADDING + FLOOR_LABEL_WIDTH + unitIndex * (UNIT_WIDTH + UNIT_GAP);
                const centerX = unitX + UNIT_WIDTH / 2;
                const centerY = floorY + UNIT_HEIGHT / 2;

                // Basement: valve icon on every column (one per riser)
                if (isBasement) {
                  return (
                    <G key={`valve-${floor}-${unitIndex}`}>
                      <Circle
                        cx={centerX}
                        cy={centerY}
                        r={8}
                        fill="rgba(79, 140, 255, 0.3)"
                        stroke="#4f8cff"
                        strokeWidth={1.5}
                      />
                      {/* Cross inside circle (valve symbol) */}
                      <Line x1={centerX - 4} y1={centerY} x2={centerX + 4} y2={centerY} stroke="#4f8cff" strokeWidth={1.5} />
                      <Line x1={centerX} y1={centerY - 4} x2={centerX} y2={centerY + 4} stroke="#4f8cff" strokeWidth={1.5} />
                      <SvgText x={centerX} y={centerY + 16} fill="#4f8cff" fontSize={7} textAnchor="middle" fontWeight="bold">V</SvgText>
                    </G>
                  );
                }

                // Top floor: attic access every other column
                if (isTopFloor && unitIndex % 2 === 0) {
                  return (
                    <G key={`attic-${floor}-${unitIndex}`}>
                      <Rect
                        x={centerX - 7}
                        y={centerY - 7}
                        width={14}
                        height={14}
                        fill="rgba(136, 136, 136, 0.3)"
                        stroke="#888"
                        strokeWidth={1.5}
                        rx={2}
                      />
                      {/* Up arrow */}
                      <Path
                        d={`M ${centerX} ${centerY - 4} L ${centerX - 3} ${centerY + 1} L ${centerX + 3} ${centerY + 1} Z`}
                        fill="#888"
                      />
                      <SvgText x={centerX} y={centerY + 16} fill="#888" fontSize={7} textAnchor="middle" fontWeight="bold">A</SvgText>
                    </G>
                  );
                }

                return null;
              })}
            </G>
          );
        })}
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
