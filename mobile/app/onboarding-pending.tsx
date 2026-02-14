/**
 * Gatekeeper screen shown when the organization's tenant_status
 * is "pending" or "suspended". Blocks access to the main app.
 */

import { useState } from 'react';
import { View, Text, StyleSheet, ActivityIndicator, Pressable } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useAuth } from '@/contexts/AuthContext';
import { apiClient } from '@/services/api/client';
import { useRouter } from 'expo-router';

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
        <Text style={styles.logo}>B</Text>
        <Text style={styles.brandName}>Baukweli</Text>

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
            <ActivityIndicator size="small" color="#fff" />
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
    backgroundColor: '#1a1a2e',
  },
  content: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 32,
  },
  logo: {
    fontSize: 48,
    fontWeight: 'bold',
    color: '#4f8cff',
    marginBottom: 4,
  },
  brandName: {
    fontSize: 20,
    fontWeight: '600',
    color: '#fff',
    marginBottom: 32,
  },
  heading: {
    fontSize: 22,
    fontWeight: 'bold',
    color: '#fff',
    textAlign: 'center',
    marginBottom: 12,
  },
  body: {
    fontSize: 15,
    color: '#a0a0b8',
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
    backgroundColor: '#4f8cff',
  },
  logoutButton: {
    backgroundColor: 'transparent',
    borderWidth: 1,
    borderColor: '#3a3a52',
  },
  buttonPressed: {
    opacity: 0.7,
  },
  buttonText: {
    fontSize: 15,
    fontWeight: '600',
    color: '#fff',
  },
  logoutText: {
    color: '#a0a0b8',
  },
});
