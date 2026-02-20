/**
 * Shield Strength progress meter for the inspection bottom bar.
 * Shows real-time evidence completeness with color transitions.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  Animated,
  TouchableOpacity,
  LayoutAnimation,
  Platform,
  UIManager,
} from 'react-native';
import type { ShieldState } from '@/types';

if (Platform.OS === 'android' && UIManager.setLayoutAnimationEnabledExperimental) {
  UIManager.setLayoutAnimationEnabledExperimental(true);
}

interface ShieldStrengthMeterProps {
  shieldState: ShieldState;
}

function getBarColor(percentage: number): string {
  if (percentage >= 100) return '#00F2FF';
  if (percentage >= 75) return '#00C853';
  if (percentage >= 50) return '#FFAB00';
  return '#FF3B30';
}

function getLevelLabel(level: string): string {
  switch (level) {
    case 'airtight': return 'Airtight';
    case 'strong': return 'Strong';
    case 'partial': return 'Partial';
    default: return 'Incomplete';
  }
}

export function ShieldStrengthMeter({ shieldState }: ShieldStrengthMeterProps) {
  const { percentage, level, missingItems } = shieldState;
  const widthAnim = useRef(new Animated.Value(0)).current;
  const glowAnim = useRef(new Animated.Value(0)).current;
  const [expanded, setExpanded] = useState(false);

  const barColor = getBarColor(percentage);

  useEffect(() => {
    Animated.timing(widthAnim, {
      toValue: percentage,
      duration: 400,
      useNativeDriver: false,
    }).start();
  }, [percentage, widthAnim]);

  useEffect(() => {
    if (percentage === 100) {
      const animation = Animated.loop(
        Animated.sequence([
          Animated.timing(glowAnim, {
            toValue: 1,
            duration: 1200,
            useNativeDriver: false,
          }),
          Animated.timing(glowAnim, {
            toValue: 0,
            duration: 1200,
            useNativeDriver: false,
          }),
        ])
      );
      animation.start();
      return () => animation.stop();
    } else {
      glowAnim.setValue(0);
    }
  }, [percentage, glowAnim]);

  const toggleExpanded = useCallback(() => {
    LayoutAnimation.configureNext(LayoutAnimation.Presets.easeInEaseOut);
    setExpanded((prev) => !prev);
  }, []);

  const borderColor = percentage === 100
    ? glowAnim.interpolate({
        inputRange: [0, 1],
        outputRange: ['rgba(0, 242, 255, 0.3)', 'rgba(0, 242, 255, 0.8)'],
      })
    : 'transparent';

  return (
    <Animated.View style={[styles.container, { borderColor }]}>
      <TouchableOpacity
        onPress={missingItems.length > 0 ? toggleExpanded : undefined}
        activeOpacity={missingItems.length > 0 ? 0.7 : 1}
      >
        <View style={styles.headerRow}>
          <Text style={[styles.shieldText, { color: barColor }]}>
            Shield: {percentage}%
          </Text>
          <Text style={styles.levelText}>{getLevelLabel(level)}</Text>
          {missingItems.length > 0 && (
            <Text style={styles.expandHint}>{expanded ? '\u25B2' : '\u25BC'}</Text>
          )}
        </View>

        <View style={styles.barTrack}>
          <Animated.View
            style={[
              styles.barFill,
              {
                backgroundColor: barColor,
                width: widthAnim.interpolate({
                  inputRange: [0, 100],
                  outputRange: ['0%', '100%'],
                }),
              },
            ]}
          />
        </View>
      </TouchableOpacity>

      {expanded && missingItems.length > 0 && (
        <View style={styles.missingContainer}>
          {missingItems.map((item) => (
            <View key={item} style={styles.missingChip}>
              <Text style={styles.missingText}>{item}</Text>
            </View>
          ))}
        </View>
      )}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#111B26',
    borderRadius: 10,
    padding: 12,
    marginBottom: 10,
    borderWidth: 1.5,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
    gap: 8,
  },
  shieldText: {
    fontSize: 14,
    fontWeight: 'bold',
  },
  levelText: {
    color: '#5A7A94',
    fontSize: 12,
    flex: 1,
  },
  expandHint: {
    color: '#5A7A94',
    fontSize: 10,
  },
  barTrack: {
    height: 6,
    backgroundColor: '#1A2B3C',
    borderRadius: 3,
    overflow: 'hidden',
  },
  barFill: {
    height: '100%',
    borderRadius: 3,
  },
  missingContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: 10,
  },
  missingChip: {
    backgroundColor: 'rgba(255, 59, 48, 0.12)',
    borderWidth: 1,
    borderColor: 'rgba(255, 59, 48, 0.25)',
    borderRadius: 6,
    paddingHorizontal: 8,
    paddingVertical: 4,
  },
  missingText: {
    color: '#FF3B30',
    fontSize: 11,
    fontWeight: '500',
  },
});
