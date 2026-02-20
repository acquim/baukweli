/**
 * Gatekeeper screen shown when the organization's tenant_status
 * is "pending" or "suspended". Blocks access to the main app.
 */

import { useState } from 'react';
import { View, Text, StyleSheet, ActivityIndicator, Pressable } from 'react-native';
import Svg, { Polygon, Line, Circle, G, Defs, LinearGradient, Stop } from 'react-native-svg';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth } from '@/contexts/AuthContext';
import { apiClient } from '@/services/api/client';
import { useRouter } from 'expo-router';

function BaukweliCube({ size = 64 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 120 120" fill="none">
      <Defs>
        <LinearGradient id="topF" x1="0%" y1="0%" x2="100%" y2="100%">
          <Stop offset="0%" stopColor="#2A3F52" />
          <Stop offset="100%" stopColor="#1A2B3C" />
        </LinearGradient>
        <LinearGradient id="leftF" x1="0%" y1="0%" x2="100%" y2="100%">
          <Stop offset="0%" stopColor="#142230" />
          <Stop offset="100%" stopColor="#0E1A26" />
        </LinearGradient>
        <LinearGradient id="rightF" x1="100%" y1="0%" x2="0%" y2="100%">
          <Stop offset="0%" stopColor="#1E3344" />
          <Stop offset="100%" stopColor="#152636" />
        </LinearGradient>
      </Defs>
      <Polygon points="60,15 100,38 60,61 20,38" fill="url(#topF)" opacity={0.95} />
      <Polygon points="20,38 60,61 60,107 20,84" fill="url(#leftF)" opacity={0.95} />
      <Polygon points="60,61 100,38 100,84 60,107" fill="url(#rightF)" opacity={0.95} />
      <G stroke="#00F2FF" strokeOpacity={0.35} strokeWidth={1.2} fill="none">
        <Line x1={60} y1={15} x2={100} y2={38} />
        <Line x1={100} y1={38} x2={60} y2={61} />
        <Line x1={60} y1={61} x2={20} y2={38} />
        <Line x1={20} y1={38} x2={60} y2={15} />
        <Line x1={20} y1={38} x2={20} y2={84} />
        <Line x1={20} y1={84} x2={60} y2={107} />
        <Line x1={60} y1={61} x2={60} y2={107} />
        <Line x1={100} y1={38} x2={100} y2={84} />
        <Line x1={100} y1={84} x2={60} y2={107} />
      </G>
      <Circle cx={100} cy={38} r={5} fill="#00F2FF" opacity={0.9} />
      <Circle cx={100} cy={38} r={3} fill="#FFFFFF" opacity={0.85} />
    </Svg>
  );
}

export default function OnboardingPendingScreen() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [refreshing, setRefreshing] = useState(false);

  const isSuspended = user?.tenant_status === 'suspended';

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      const me = await apiClient.getMe();
      if (me.tenant_status === 'active') {
        // Status changed — navigate to main app
        router.replace('/(tabs)');
      }
    } catch {
      // Ignore — user can try again
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.content}>
        {/* Logo / Icon */}
        <BaukweliCube size={72} />
        <View style={{ flexDirection: 'row', marginTop: 12, marginBottom: 24 }}>
          <Text style={[styles.brandName, { color: '#8FA3B8' }]}>BAU</Text>
          <Text style={[styles.brandName, { color: '#00F2FF' }]}>KWELI</Text>
        </View>

        <Text style={styles.heading}>
          {isSuspended ? 'Organization Suspended' : 'Setup in Progress'}
        </Text>

        <Text style={styles.body}>
          {isSuspended
            ? 'Your organization has been suspended. Please contact your administrator or support to restore access.'
            : "Your organization is being configured. You'll be able to access the app once setup is complete."}
        </Text>

        {/* Refresh button */}
        <Pressable
          onPress={handleRefresh}
          disabled={refreshing}
          style={({ pressed }) => [
            styles.button,
            styles.refreshButton,
            pressed && styles.buttonPressed,
          ]}
        >
          {refreshing ? (
            <ActivityIndicator size="small" color="#E8EDF2" />
          ) : (
            <Text style={styles.buttonText}>Refresh Status</Text>
          )}
        </Pressable>

        {/* Logout button */}
        <Pressable
          onPress={logout}
          style={({ pressed }) => [
            styles.button,
            styles.logoutButton,
            pressed && styles.buttonPressed,
          ]}
        >
          <Text style={[styles.buttonText, styles.logoutText]}>Log Out</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#111B26',
  },
  content: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 32,
  },
  brandName: {
    fontSize: 22,
    fontWeight: '600',
    letterSpacing: 4,
  },
  heading: {
    fontSize: 22,
    fontWeight: 'bold',
    color: '#E8EDF2',
    textAlign: 'center',
    marginBottom: 12,
  },
  body: {
    fontSize: 15,
    color: '#8FA3B8',
    textAlign: 'center',
    lineHeight: 22,
    marginBottom: 40,
  },
  button: {
    width: '100%',
    paddingVertical: 14,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    minHeight: 48,
    marginBottom: 12,
  },
  refreshButton: {
    backgroundColor: '#00F2FF',
  },
  logoutButton: {
    backgroundColor: 'transparent',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  buttonPressed: {
    opacity: 0.7,
  },
  buttonText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#E8EDF2',
  },
  logoutText: {
    color: '#8FA3B8',
  },
});
