/**
 * Custom tab header with user identity, name, and status indicators.
 * Replaces the default React Navigation header.
 */

import React from 'react';
import { View, Text, TouchableOpacity, Image, StyleSheet } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle, Path } from 'react-native-svg';
import { useAuth } from '@/contexts/AuthContext';
import { StatusIndicators } from './StatusIndicators';

interface IdentityHeaderProps {
  onAvatarPress: () => void;
}

function DefaultAvatarIcon({ size = 22 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none">
      <Circle cx="12" cy="8" r="4" fill="#fff" />
      <Path d="M4 20c0-3.3 3.6-6 8-6s8 2.7 8 6" fill="#fff" />
    </Svg>
  );
}

export function IdentityHeader({ onAvatarPress }: IdentityHeaderProps) {
  const insets = useSafeAreaInsets();
  const { user } = useAuth();

  return (
    <View style={[styles.container, { paddingTop: insets.top }]}>
      <View style={styles.content}>
        <TouchableOpacity
          style={styles.identityRow}
          onPress={onAvatarPress}
          activeOpacity={0.7}
          hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
        >
          {user?.picture ? (
            <Image source={{ uri: user.picture }} style={styles.avatar} />
          ) : (
            <View style={styles.avatarFallback}>
              <DefaultAvatarIcon size={22} />
            </View>
          )}
          <View style={styles.nameContainer}>
            <Text style={styles.userName} numberOfLines={1}>
              {user?.name || user?.email || 'Inspector'}
            </Text>
            {user?.role && (
              <Text style={styles.userRole} numberOfLines={1}>
                {formatRole(user.role)}
              </Text>
            )}
          </View>
        </TouchableOpacity>

        <StatusIndicators compact />
      </View>
    </View>
  );
}

function formatRole(role: string): string {
  return role.charAt(0).toUpperCase() + role.slice(1).toLowerCase();
}

const styles = StyleSheet.create({
  container: {
    backgroundColor: '#1a1a2e',
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
  },
  content: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    height: 56,
  },
  identityRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    flex: 1,
    minHeight: 48,
  },
  avatar: {
    width: 36,
    height: 36,
    borderRadius: 18,
  },
  avatarFallback: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: '#4f8cff',
    justifyContent: 'center',
    alignItems: 'center',
  },
  nameContainer: {
    flex: 1,
    maxWidth: 160,
  },
  userName: {
    color: '#fff',
    fontSize: 14,
    fontWeight: '600',
  },
  userRole: {
    color: '#888',
    fontSize: 11,
    marginTop: 1,
  },
});
