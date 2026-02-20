/**
 * Custom tab header: page title on left, status indicators + avatar on right.
 */

import React from 'react';
import { View, Text, StyleSheet } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { AvatarButton } from './AvatarButton';
import { StatusIndicators } from './StatusIndicators';

interface IdentityHeaderProps {
  title: string;
  onAvatarPress: () => void;
}

export function IdentityHeader({ title, onAvatarPress }: IdentityHeaderProps) {
  const insets = useSafeAreaInsets();

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.content}>
        <Text style={styles.title} numberOfLines={1}>{title}</Text>

        <View style={styles.rightSection}>
          <StatusIndicators compact />
          <AvatarButton size={36} onPress={onAvatarPress} />
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#111B26',
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  content: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingLeft: 16,
    paddingRight: 4,
    height: 56,
  },
  title: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: 'bold',
    flex: 1,
  },
  rightSection: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
});
