/**
 * Login screen with identifier-first tenant discovery flow
 */

import { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ActivityIndicator,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
} from 'react-native';
import { useAuth } from '@/contexts/AuthContext';
import { Redirect } from 'expo-router';
import apiClient from '@/services/api/client';

export default function LoginScreen() {
  const { isAuthenticated, isLoading, login } = useAuth();

  const [email, setEmail] = useState('');
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ssoOrgName, setSsoOrgName] = useState<string | null>(null);

  if (isLoading) {
    return (
      <View style={styles.container}>
        <ActivityIndicator size="large" color="#6366f1" />
      </View>
    );
  }

  if (isAuthenticated) {
    return <Redirect href="/(tabs)/briefing" />;
  }

  const handleContinue = async () => {
    setError(null);
    setSsoOrgName(null);

    const trimmed = email.trim();
    if (!trimmed) {
      setError('Please enter your email address.');
      return;
    }

    setIsDiscovering(true);
    try {
      const result = await apiClient.discover(trimmed);

      if (result.sso && result.auth0_org_id) {
        setSsoOrgName(result.organization_name || null);
        await login({
          organization: result.auth0_org_id,
          loginHint: trimmed,
        });
      } else {
        await login({
          loginHint: trimmed,
        });
      }
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Unable to reach the server. Please try again.';
      setError(message);
    } finally {
      setIsDiscovering(false);
    }
  };

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
    >
      <View style={styles.card}>
        <Text style={styles.title}>HMI Mobile</Text>
        <Text style={styles.subtitle}>Property Maintenance Inspector</Text>

        <View style={styles.inputContainer}>
          <Text style={styles.label}>Email address</Text>
          <TextInput
            style={styles.input}
            value={email}
            onChangeText={setEmail}
            placeholder="you@company.com"
            placeholderTextColor="#555"
            keyboardType="email-address"
            autoCapitalize="none"
            autoCorrect={false}
            autoComplete="email"
            editable={!isDiscovering}
            onSubmitEditing={handleContinue}
            returnKeyType="go"
          />
        </View>

        {error && <Text style={styles.errorText}>{error}</Text>}

        {ssoOrgName && (
          <Text style={styles.ssoText}>
            Signing in via {ssoOrgName}...
          </Text>
        )}

        <TouchableOpacity
          style={[styles.button, isDiscovering && styles.buttonDisabled]}
          onPress={handleContinue}
          disabled={isDiscovering}
          activeOpacity={0.7}
        >
          {isDiscovering ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <Text style={styles.buttonText}>Continue</Text>
          )}
        </TouchableOpacity>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f0f23',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  card: {
    width: '100%',
    maxWidth: 340,
    backgroundColor: '#1a1a2e',
    borderRadius: 16,
    padding: 32,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#2a2a4a',
  },
  title: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#fff',
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 14,
    color: '#888',
    marginBottom: 32,
  },
  inputContainer: {
    width: '100%',
    marginBottom: 16,
  },
  label: {
    fontSize: 12,
    color: '#888',
    marginBottom: 6,
    fontWeight: '500',
  },
  input: {
    width: '100%',
    backgroundColor: '#0f0f23',
    borderWidth: 1,
    borderColor: '#2a2a4a',
    borderRadius: 10,
    paddingVertical: 12,
    paddingHorizontal: 14,
    color: '#fff',
    fontSize: 14,
  },
  errorText: {
    fontSize: 12,
    color: '#ef4444',
    marginBottom: 12,
    textAlign: 'center',
  },
  ssoText: {
    fontSize: 12,
    color: '#6366f1',
    marginBottom: 12,
    textAlign: 'center',
  },
  button: {
    width: '100%',
    backgroundColor: '#6366f1',
    paddingVertical: 14,
    borderRadius: 10,
    alignItems: 'center',
    minHeight: 48,
    justifyContent: 'center',
  },
  buttonDisabled: {
    opacity: 0.6,
  },
  buttonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
});
