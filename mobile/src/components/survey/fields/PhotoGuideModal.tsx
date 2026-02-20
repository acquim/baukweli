/**
 * Pre-capture photo guide modal with SVG illustrations
 */

import { View, Text, StyleSheet, Modal, TouchableOpacity, ScrollView } from 'react-native';
import Svg, { Rect, Line, G, Circle, Path, Text as SvgText } from 'react-native-svg';
import type { PhotoGuide } from '@/types';

interface PhotoGuideModalProps {
  visible: boolean;
  photoGuide: PhotoGuide;
  onConfirm: () => void;
  onSkip: () => void;
}

function CornerJunctionIllustration() {
  return (
    <Svg width={200} height={160} viewBox="0 0 200 160">
      {/* Wall left */}
      <Rect x={10} y={20} width={80} height={120} fill="#1A2B3C" rx={2} />
      {/* Wall right */}
      <Rect x={110} y={20} width={80} height={120} fill="#1A2B3C" rx={2} />
      {/* Junction line */}
      <Line x1={100} y1={10} x2={100} y2={150} stroke="#00F2FF" strokeWidth={2} strokeDasharray="6 4" />
      {/* Guide corners */}
      <Path d="M 60 40 L 60 30 L 70 30" stroke="#FFAB00" strokeWidth={2} fill="none" />
      <Path d="M 140 40 L 140 30 L 130 30" stroke="#FFAB00" strokeWidth={2} fill="none" />
      <Path d="M 60 120 L 60 130 L 70 130" stroke="#FFAB00" strokeWidth={2} fill="none" />
      <Path d="M 140 120 L 140 130 L 130 130" stroke="#FFAB00" strokeWidth={2} fill="none" />
      {/* Labels */}
      <SvgText x={50} y={15} fill="#5A7A94" fontSize={10} textAnchor="middle">Wall A</SvgText>
      <SvgText x={150} y={15} fill="#5A7A94" fontSize={10} textAnchor="middle">Wall B</SvgText>
      <SvgText x={100} y={155} fill="#00F2FF" fontSize={9} textAnchor="middle">Junction</SvgText>
    </Svg>
  );
}

function ThermalBridgeIllustration() {
  return (
    <Svg width={200} height={160} viewBox="0 0 200 160">
      {/* Wall */}
      <Rect x={10} y={10} width={180} height={140} fill="#1A2B3C" rx={2} />
      {/* Window frame */}
      <Rect x={50} y={30} width={100} height={80} fill="#111B26" rx={2} stroke="#3A5268" strokeWidth={1} />
      {/* Window panes */}
      <Line x1={100} y1={30} x2={100} y2={110} stroke="#3A5268" strokeWidth={1} />
      <Line x1={50} y1={70} x2={150} y2={70} stroke="#3A5268" strokeWidth={1} />
      {/* Thermal bridge highlight - cross-hatch around frame */}
      <Path d="M 45 25 L 50 30 M 55 25 L 50 30" stroke="#FF3B30" strokeWidth={1.5} opacity={0.8} />
      <Path d="M 145 25 L 150 30 M 155 25 L 150 30" stroke="#FF3B30" strokeWidth={1.5} opacity={0.8} />
      <Path d="M 45 115 L 50 110 M 55 115 L 50 110" stroke="#FF3B30" strokeWidth={1.5} opacity={0.8} />
      <Path d="M 145 115 L 150 110 M 155 115 L 150 110" stroke="#FF3B30" strokeWidth={1.5} opacity={0.8} />
      {/* Guide frame */}
      <Rect x={40} y={20} width={120} height={100} fill="none" stroke="#FFAB00" strokeWidth={2} strokeDasharray="6 4" rx={4} />
      {/* Label */}
      <SvgText x={100} y={140} fill="#FF3B30" fontSize={9} textAnchor="middle">Thermal bridge points</SvgText>
    </Svg>
  );
}

function WallSurfaceIllustration() {
  return (
    <Svg width={200} height={160} viewBox="0 0 200 160">
      {/* Wall */}
      <Rect x={10} y={10} width={180} height={140} fill="#1A2B3C" rx={2} />
      {/* Ruler reference */}
      <Line x1={30} y1={130} x2={170} y2={130} stroke="#FFAB00" strokeWidth={1.5} />
      {/* Ruler ticks */}
      <Line x1={30} y1={125} x2={30} y2={135} stroke="#FFAB00" strokeWidth={1.5} />
      <Line x1={65} y1={127} x2={65} y2={133} stroke="#FFAB00" strokeWidth={1} />
      <Line x1={100} y1={125} x2={100} y2={135} stroke="#FFAB00" strokeWidth={1.5} />
      <Line x1={135} y1={127} x2={135} y2={133} stroke="#FFAB00" strokeWidth={1} />
      <Line x1={170} y1={125} x2={170} y2={135} stroke="#FFAB00" strokeWidth={1.5} />
      {/* Guide frame */}
      <Rect x={25} y={25} width={150} height={95} fill="none" stroke="#FFAB00" strokeWidth={2} strokeDasharray="6 4" rx={4} />
      {/* Center crosshair */}
      <Line x1={95} y1={65} x2={105} y2={65} stroke="#00F2FF" strokeWidth={1.5} />
      <Line x1={100} y1={60} x2={100} y2={70} stroke="#00F2FF" strokeWidth={1.5} />
      {/* Label */}
      <SvgText x={100} y={150} fill="#FFAB00" fontSize={9} textAnchor="middle">Include ruler for scale</SvgText>
    </Svg>
  );
}

function getIllustration(overlayType: PhotoGuide['overlayType']) {
  switch (overlayType) {
    case 'corner_junction':
      return <CornerJunctionIllustration />;
    case 'thermal_bridge':
      return <ThermalBridgeIllustration />;
    case 'wall_surface':
      return <WallSurfaceIllustration />;
  }
}

export function PhotoGuideModal({ visible, photoGuide, onConfirm, onSkip }: PhotoGuideModalProps) {
  return (
    <Modal
      visible={visible}
      transparent
      animationType="fade"
      onRequestClose={onSkip}
    >
      <View style={styles.overlay}>
        <View style={styles.modal}>
          <ScrollView contentContainerStyle={styles.scrollContent}>
            <Text style={styles.title}>{photoGuide.title}</Text>

            {/* SVG Illustration */}
            <View style={styles.illustrationContainer}>
              {getIllustration(photoGuide.overlayType)}
            </View>

            {/* Instructions */}
            <View style={styles.instructionsList}>
              {photoGuide.instructions.map((instruction, index) => (
                <View key={index} style={styles.instructionRow}>
                  <View style={styles.instructionNumber}>
                    <Text style={styles.instructionNumberText}>{index + 1}</Text>
                  </View>
                  <Text style={styles.instructionText}>{instruction}</Text>
                </View>
              ))}
            </View>
          </ScrollView>

          {/* Actions */}
          <View style={styles.actions}>
            <TouchableOpacity
              style={styles.confirmButton}
              onPress={onConfirm}
              activeOpacity={0.8}
            >
              <Text style={styles.confirmButtonText}>Got it — Open Camera</Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={styles.skipButton}
              onPress={onSkip}
              activeOpacity={0.7}
            >
              <Text style={styles.skipButtonText}>Skip guide</Text>
            </TouchableOpacity>
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.7)',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
  },
  modal: {
    backgroundColor: '#111B26',
    borderRadius: 16,
    width: '100%',
    maxHeight: '85%',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  scrollContent: {
    padding: 20,
  },
  title: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: 'bold',
    textAlign: 'center',
    marginBottom: 16,
  },
  illustrationContainer: {
    alignItems: 'center',
    backgroundColor: '#0A1018',
    borderRadius: 12,
    padding: 16,
    marginBottom: 16,
  },
  instructionsList: {
    gap: 10,
  },
  instructionRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  instructionNumber: {
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: '#00F2FF',
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 10,
    marginTop: 2,
  },
  instructionNumberText: {
    color: '#E8EDF2',
    fontSize: 12,
    fontWeight: 'bold',
  },
  instructionText: {
    color: '#B8C8D8',
    fontSize: 14,
    lineHeight: 20,
    flex: 1,
  },
  actions: {
    padding: 20,
    paddingTop: 12,
    borderTopWidth: 1,
    borderTopColor: '#1A2B3C',
  },
  confirmButton: {
    backgroundColor: '#00F2FF',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
    minHeight: 56,
    justifyContent: 'center',
  },
  confirmButtonText: {
    color: '#E8EDF2',
    fontSize: 16,
    fontWeight: 'bold',
  },
  skipButton: {
    padding: 12,
    alignItems: 'center',
  },
  skipButtonText: {
    color: '#5A7A94',
    fontSize: 14,
  },
});
