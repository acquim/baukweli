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
import Svg, { Polygon, Line, Circle, G, Defs, LinearGradient, Stop } from 'react-native-svg';
import { useAuth } from '@/contexts/AuthContext';
import { Redirect } from 'expo-router';
import apiClient from '@/services/api/client';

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

export default function LoginScreen() {
  const { isAuthenticated, isLoading, login } = useAuth();

  const [email, setEmail] = useState('');
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [ssoOrgName, setSsoOrgName] = useState<string | null>(null);

  if (isLoading) {
    return (
      <View style={styles.container}>
        <ActivityIndicator size="large" color="#00F2FF" />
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
        <BaukweliCube size={72} />
        <View style={{ flexDirection: 'row', marginTop: 12, marginBottom: 4 }}>
          <Text style={[styles.title, { color: '#8FA3B8' }]}>BAU</Text>
          <Text style={[styles.title, { color: '#00F2FF' }]}>KWELI</Text>
        </View>
        <Text style={styles.subtitle}>Property Maintenance Inspector</Text>

        <View style={styles.inputContainer}>
          <Text style={styles.label}>Email address</Text>
          <TextInput
            style={styles.input}
            value={email}
            onChangeText={setEmail}
            placeholder="you@company.com"
            placeholderTextColor="#3A5268"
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
            <ActivityIndicator size="small" color="#E8EDF2" />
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
    backgroundColor: '#0A1018',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  card: {
    width: '100%',
    maxWidth: 340,
    backgroundColor: '#111B26',
    borderRadius: 16,
    padding: 32,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  title: {
    fontSize: 24,
    fontWeight: 'bold',
    letterSpacing: 4,
  },
  subtitle: {
    fontSize: 14,
    color: '#5A7A94',
    marginBottom: 32,
  },
  inputContainer: {
    width: '100%',
    marginBottom: 16,
  },
  label: {
    fontSize: 12,
    color: '#5A7A94',
    marginBottom: 6,
    fontWeight: '500',
  },
  input: {
    width: '100%',
    backgroundColor: '#0A1018',
    borderWidth: 1,
    borderColor: '#1A2B3C',
    borderRadius: 10,
    paddingVertical: 12,
    paddingHorizontal: 14,
    color: '#E8EDF2',
    fontSize: 14,
  },
  errorText: {
    fontSize: 12,
    color: '#FF3B30',
    marginBottom: 12,
    textAlign: 'center',
  },
  ssoText: {
    fontSize: 12,
    color: '#00F2FF',
    marginBottom: 12,
    textAlign: 'center',
  },
  button: {
    width: '100%',
    backgroundColor: '#00F2FF',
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
    color: '#E8EDF2',
    fontSize: 16,
    fontWeight: '600',
  },
});
