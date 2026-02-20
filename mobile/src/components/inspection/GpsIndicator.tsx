/**
 * GPS status indicator pill for the inspection screen header.
 */

import { useEffect, useRef } from 'react';
import { View, Text, StyleSheet, Animated } from 'react-native';
import type { GpsStatus } from '@/types';

interface GpsIndicatorProps {
  status: GpsStatus;
  accuracy: number | null;
}

const STATUS_CONFIG: Record<GpsStatus, { color: string; label: string }> = {
  acquiring: { color: '#FFAB00', label: 'GPS Acquiring...' },
  locked: { color: '#00C853', label: 'GPS Locked' },
  unavailable: { color: '#FF3B30', label: 'GPS Unavailable' },
};

export function GpsIndicator({ status, accuracy }: GpsIndicatorProps) {
  const pulseAnim = useRef(new Animated.Value(1)).current;

  useEffect(() => {
    if (status === 'acquiring') {
      const animation = Animated.loop(
        Animated.sequence([
          Animated.timing(pulseAnim, {
            toValue: 0.3,
            duration: 800,
            useNativeDriver: true,
          }),
          Animated.timing(pulseAnim, {
            toValue: 1,
            duration: 800,
            useNativeDriver: true,
          }),
        ])
      );
      animation.start();
      return () => animation.stop();
    } else {
      pulseAnim.setValue(1);
    }
  }, [status, pulseAnim]);

  const config = STATUS_CONFIG[status];
  const accuracyText =
    status === 'locked' && accuracy !== null ? ` (${Math.round(accuracy)}m)` : '';

  return (
    <View style={[styles.container, { borderColor: config.color }]}>
      <Animated.View
        style={[styles.dot, { backgroundColor: config.color, opacity: pulseAnim }]}
      />
      <Text style={[styles.label, { color: config.color }]}>
        {config.label}{accuracyText}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 16,
    borderWidth: 1,
    alignSelf: 'flex-start',
    minHeight: 32,
    gap: 6,
  },
  dot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  label: {
    fontSize: 12,
    fontWeight: '600',
  },
});
