/**
 * Right-side overlay drawer showing user profile, portfolio summary,
 * connectivity status, and logout.
 */

import React, { useEffect, useRef, useState } from 'react';
import {
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  Animated,
  Dimensions,
  Platform,
  StyleSheet,
  Easing,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Circle, Path } from 'react-native-svg';
import Constants from 'expo-constants';
import { useAuth } from '@/contexts/AuthContext';
import { useAppStore } from '@/store';
import { StatusIndicators } from './StatusIndicators';

interface ProfileDrawerProps {
  visible: boolean;
  onClose: () => void;
}

const SCREEN_WIDTH = Dimensions.get('window').width;
const DRAWER_WIDTH = Math.min(SCREEN_WIDTH * 0.8, 320);

function DrawerAvatar({ picture }: { picture?: string }) {
  const [error, setError] = useState(false);

  if (picture && !error) {
    if (Platform.OS === 'web') {
      return (
        <View style={[styles.largeAvatarFallback, { overflow: 'hidden' }]}>
          <img
            src={picture}
            crossOrigin="anonymous"
            referrerPolicy="no-referrer"
            style={{ width: 80, height: 80, borderRadius: 40, objectFit: 'cover' }}
            onError={() => setError(true)}
          />
        </View>
      );
    }
    // Not importing Image at top-level to avoid unused import on web
    const { Image } = require('react-native');
    return (
      <Image
        source={{ uri: picture }}
        style={styles.largeAvatar}
        onError={() => setError(true)}
      />
    );
  }

  return (
    <View style={styles.largeAvatarFallback}>
      <Svg width={40} height={40} viewBox="0 0 24 24" fill="none">
        <Circle cx="12" cy="8" r="4" fill="#fff" />
        <Path d="M4 20c0-3.3 3.6-6 8-6s8 2.7 8 6" fill="#fff" />
      </Svg>
    </View>
  );
}

export function ProfileDrawer({ visible, onClose }: ProfileDrawerProps) {
  const insets = useSafeAreaInsets();
  const { user, logout } = useAuth();
  const buildings = useAppStore((s) => s.buildings);
  const pendingSyncCount = useAppStore((s) => s.pendingSyncCount);

  const translateX = useRef(new Animated.Value(SCREEN_WIDTH)).current;
  const backdropOpacity = useRef(new Animated.Value(0)).current;
  const [rendered, setRendered] = useState(false);

  useEffect(() => {
    if (visible) {
      setRendered(true);
      Animated.parallel([
        Animated.timing(translateX, {
          toValue: SCREEN_WIDTH - DRAWER_WIDTH,
          duration: 300,
          easing: Easing.out(Easing.cubic),
          useNativeDriver: true,
        }),
        Animated.timing(backdropOpacity, {
          toValue: 0.6,
          duration: 300,
          useNativeDriver: true,
        }),
      ]).start();
    } else if (rendered) {
      Animated.parallel([
        Animated.timing(translateX, {
          toValue: SCREEN_WIDTH,
          duration: 250,
          easing: Easing.in(Easing.cubic),
          useNativeDriver: true,
        }),
        Animated.timing(backdropOpacity, {
          toValue: 0,
          duration: 250,
          useNativeDriver: true,
        }),
      ]).start(() => {
        setRendered(false);
      });
    }
  }, [visible]);

  // Don't render anything when fully closed
  if (!rendered) return null;

  const appVersion = Constants.expoConfig?.version || '1.0.0';

  const handleLogout = async () => {
    onClose();
    await logout();
  };

  return (
    <View style={StyleSheet.absoluteFill} pointerEvents="auto">
      {/* Backdrop */}
      <Animated.View style={[styles.backdrop, { opacity: backdropOpacity }]}>
        <TouchableOpacity
          style={StyleSheet.absoluteFill}
          onPress={onClose}
          activeOpacity={1}
        />
      </Animated.View>

      {/* Drawer panel */}
      <Animated.View
        style={[
          styles.drawer,
          {
            width: DRAWER_WIDTH,
            transform: [{ translateX }],
            paddingTop: insets.top,
            paddingBottom: insets.bottom,
          },
        ]}
      >
        {/* Close button */}
        <TouchableOpacity
          style={styles.closeButton}
          onPress={onClose}
          activeOpacity={0.7}
          hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}
        >
          <Text style={styles.closeText}>✕</Text>
        </TouchableOpacity>

        <ScrollView
          style={styles.scrollContent}
          contentContainerStyle={styles.scrollInner}
          showsVerticalScrollIndicator={false}
        >
          {/* User identity */}
          <View style={styles.identitySection}>
            <DrawerAvatar picture={user?.picture} />
            <Text style={styles.userName}>{user?.name || 'Inspector'}</Text>
            <Text style={styles.userEmail}>{user?.email || ''}</Text>
            {user?.role && (
              <View style={styles.roleBadge}>
                <Text style={styles.roleBadgeText}>{formatRole(user.role)}</Text>
              </View>
            )}
          </View>

          {/* Portfolio summary */}
          <View style={styles.sectionCard}>
            <Text style={styles.sectionTitle}>PORTFOLIO</Text>
            <View style={styles.statRow}>
              <Text style={styles.statValue}>{buildings.length}</Text>
              <Text style={styles.statLabel}>Buildings</Text>
            </View>
            <View style={styles.statRow}>
              <Text style={[styles.statValue, pendingSyncCount > 0 && styles.statWarning]}>
                {pendingSyncCount}
              </Text>
              <Text style={styles.statLabel}>Pending sync</Text>
            </View>
          </View>

          {/* Connectivity */}
          <View style={styles.sectionCard}>
            <Text style={styles.sectionTitle}>CONNECTIVITY</Text>
            <StatusIndicators compact={false} />
          </View>

          {/* App info */}
          <View style={styles.appInfo}>
            <Text style={styles.appName}>Baukweli Mobile</Text>
            <Text style={styles.appVersion}>v{appVersion}</Text>
          </View>
        </ScrollView>

        {/* Logout button pinned to bottom */}
        <TouchableOpacity
          style={styles.logoutButton}
          onPress={handleLogout}
          activeOpacity={0.7}
        >
          <Text style={styles.logoutText}>Log Out</Text>
        </TouchableOpacity>
      </Animated.View>
    </View>
  );
}

function formatRole(role: string): string {
  return role.charAt(0).toUpperCase() + role.slice(1).toLowerCase();
}

const styles = StyleSheet.create({
  backdrop: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: '#000',
  },
  drawer: {
    position: 'absolute',
    top: 0,
    bottom: 0,
    backgroundColor: '#0f0f1e',
    borderLeftWidth: 1,
    borderLeftColor: '#2a2a4e',
  },
  closeButton: {
    position: 'absolute',
    top: 8,
    right: 8,
    width: 48,
    height: 48,
    justifyContent: 'center',
    alignItems: 'center',
    zIndex: 10,
  },
  closeText: {
    color: '#888',
    fontSize: 20,
  },
  scrollContent: {
    flex: 1,
  },
  scrollInner: {
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 20,
  },
  identitySection: {
    alignItems: 'center',
    paddingTop: 32,
    paddingBottom: 24,
    borderBottomWidth: 1,
    borderBottomColor: '#2a2a4e',
    marginBottom: 16,
  },
  largeAvatar: {
    width: 80,
    height: 80,
    borderRadius: 40,
    marginBottom: 12,
  },
  largeAvatarFallback: {
    width: 80,
    height: 80,
    borderRadius: 40,
    backgroundColor: '#4f8cff',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 12,
  },
  userName: {
    color: '#fff',
    fontSize: 20,
    fontWeight: 'bold',
    marginBottom: 4,
  },
  userEmail: {
    color: '#888',
    fontSize: 13,
    marginBottom: 10,
  },
  roleBadge: {
    backgroundColor: '#4f8cff',
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 4,
  },
  roleBadgeText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '600',
  },
  sectionCard: {
    backgroundColor: '#1a1a2e',
    borderRadius: 12,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  sectionTitle: {
    color: '#888',
    fontSize: 11,
    fontWeight: '600',
    letterSpacing: 0.5,
    marginBottom: 12,
  },
  statRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 8,
  },
  statValue: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
    minWidth: 28,
  },
  statWarning: {
    color: '#ff9f43',
  },
  statLabel: {
    color: '#aaa',
    fontSize: 13,
  },
  appInfo: {
    alignItems: 'center',
    paddingVertical: 16,
  },
  appName: {
    color: '#666',
    fontSize: 12,
    fontWeight: '500',
  },
  appVersion: {
    color: '#444',
    fontSize: 11,
    marginTop: 2,
  },
  logoutButton: {
    marginHorizontal: 20,
    marginBottom: 12,
    paddingVertical: 14,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: 'rgba(255, 68, 68, 0.3)',
    backgroundColor: 'rgba(255, 68, 68, 0.08)',
    alignItems: 'center',
    minHeight: 48,
    justifyContent: 'center',
  },
  logoutText: {
    color: '#ff4444',
    fontSize: 15,
    fontWeight: '600',
  },
});
