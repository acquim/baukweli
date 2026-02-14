/**
 * Tappable avatar button used in headers across all screens.
 * Shows the user's picture or a default person icon.
 * Handles image load failures gracefully (e.g. CORS on web).
 */

import React, { useState } from 'react';
import { TouchableOpacity, Image, View, Platform, StyleSheet } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { useAuth } from '@/contexts/AuthContext';

interface AvatarButtonProps {
  size?: number;
  onPress: () => void;
}

function PersonIcon({ size }: { size: number }) {
  return (
    <Svg width={size * 0.6} height={size * 0.6} viewBox="0 0 24 24" fill="none">
      <Circle cx="12" cy="8" r="4" fill="#fff" />
      <Path d="M4 20c0-3.3 3.6-6 8-6s8 2.7 8 6" fill="#fff" />
    </Svg>
  );
}

export function AvatarButton({ size = 32, onPress }: AvatarButtonProps) {
  const { user } = useAuth();
  const [imageError, setImageError] = useState(false);
  const showImage = !!user?.picture && !imageError;

  return (
    <TouchableOpacity
      onPress={onPress}
      activeOpacity={0.7}
      style={styles.touchable}
      hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
    >
      {showImage ? (
        Platform.OS === 'web' ? (
          // On web, use <img> directly with crossOrigin and referrerPolicy
          // to avoid CORS/referrer issues with Google profile pictures
          <View style={[styles.fallback, { width: size, height: size, borderRadius: size / 2, overflow: 'hidden' }]}>
            <img
              src={user!.picture!}
              crossOrigin="anonymous"
              referrerPolicy="no-referrer"
              style={{ width: size, height: size, borderRadius: size / 2, objectFit: 'cover' }}
              onError={() => setImageError(true)}
            />
          </View>
        ) : (
          <Image
            source={{ uri: user!.picture }}
            style={[styles.avatar, { width: size, height: size, borderRadius: size / 2 }]}
            onError={() => setImageError(true)}
          />
        )
      ) : (
        <View style={[styles.fallback, { width: size, height: size, borderRadius: size / 2 }]}>
          <PersonIcon size={size} />
        </View>
      )}
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  touchable: {
    minWidth: 48,
    minHeight: 48,
    justifyContent: 'center',
    alignItems: 'center',
  },
  avatar: {
    backgroundColor: '#4f8cff',
  },
  fallback: {
    backgroundColor: '#4f8cff',
    justifyContent: 'center',
    alignItems: 'center',
  },
});
