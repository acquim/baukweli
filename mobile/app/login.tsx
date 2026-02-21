/**
 * Login screen with identifier-first tenant discovery flow
 */

import { useState, useEffect } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ActivityIndicator,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  Keyboard,
} from 'react-native';
import Svg, { Polygon, Line, Circle, G, Defs, LinearGradient, Stop, ClipPath, Polyline } from 'react-native-svg';
import { useAuth } from '@/contexts/AuthContext';
import { Redirect } from 'expo-router';
import apiClient from '@/services/api/client';

function BaukweliCube({ size = 120 }: { size?: number }) {
  const height = size * (330 / 350);
  return (
    <Svg width={size} height={height} viewBox="240 108 350 330" fill="none">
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
        <ClipPath id="clipTop">
          <Polygon points="400,125 540,205 400,285 260,205" />
        </ClipPath>
        <ClipPath id="clipLeft">
          <Polygon points="260,205 400,285 400,425 260,345" />
        </ClipPath>
        <ClipPath id="clipRight">
          <Polygon points="400,285 540,205 540,345 400,425" />
        </ClipPath>
      </Defs>

      {/* Cube faces */}
      <Polygon points="400,125 540,205 400,285 260,205" fill="url(#topF)" opacity={0.95} />
      <Polygon points="260,205 400,285 400,425 260,345" fill="url(#leftF)" opacity={0.95} />
      <Polygon points="400,285 540,205 540,345 400,425" fill="url(#rightF)" opacity={0.95} />

      {/* Cube edges */}
      <G stroke="#00F2FF" strokeOpacity={0.3} strokeWidth={1.2} fill="none">
        <Line x1={400} y1={125} x2={540} y2={205} />
        <Line x1={540} y1={205} x2={400} y2={285} />
        <Line x1={400} y1={285} x2={260} y2={205} />
        <Line x1={260} y1={205} x2={400} y2={125} />
        <Line x1={260} y1={205} x2={260} y2={345} />
        <Line x1={260} y1={345} x2={400} y2={425} />
        <Line x1={400} y1={285} x2={400} y2={425} />
        <Line x1={540} y1={205} x2={540} y2={345} />
        <Line x1={540} y1={345} x2={400} y2={425} />
      </G>

      {/* Circuit patterns - top face */}
      <G clipPath="url(#clipTop)">
        <Line x1={295} y1={185} x2={435} y2={265} stroke="#00F2FF" strokeWidth={0.6} strokeOpacity={0.25} />
        <Line x1={330} y1={165} x2={470} y2={245} stroke="#00F2FF" strokeWidth={0.6} strokeOpacity={0.25} />
        <Line x1={365} y1={145} x2={505} y2={225} stroke="#00F2FF" strokeWidth={0.6} strokeOpacity={0.25} />
        <Line x1={330} y1={225} x2={470} y2={145} stroke="#00F2FF" strokeWidth={0.6} strokeOpacity={0.25} />
        <Line x1={365} y1={245} x2={505} y2={165} stroke="#00F2FF" strokeWidth={0.6} strokeOpacity={0.25} />
        <Line x1={295} y1={245} x2={435} y2={165} stroke="#00F2FF" strokeWidth={0.6} strokeOpacity={0.25} />
        <Polyline points="310,210 350,190 350,170 400,195" stroke="#00F2FF" strokeWidth={1} strokeOpacity={0.5} fill="none" />
        <Polyline points="400,195 450,220 490,200" stroke="#00F2FF" strokeWidth={1} strokeOpacity={0.5} fill="none" />
        <Polyline points="370,230 400,215 430,230" stroke="#00F2FF" strokeWidth={1} strokeOpacity={0.4} fill="none" />
        <Circle cx={350} cy={190} r={2} fill="#00F2FF" opacity={0.6} />
        <Circle cx={400} cy={195} r={2} fill="#00F2FF" opacity={0.6} />
        <Circle cx={450} cy={220} r={2} fill="#00F2FF" opacity={0.6} />
        <Circle cx={350} cy={170} r={1.5} fill="#00F2FF" opacity={0.4} />
      </G>

      {/* Circuit patterns - left face */}
      <G clipPath="url(#clipLeft)">
        <Line x1={300} y1={230} x2={300} y2={330} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.2} />
        <Line x1={330} y1={245} x2={330} y2={355} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.2} />
        <Line x1={360} y1={260} x2={360} y2={380} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.2} />
        <Line x1={265} y1={260} x2={395} y2={340} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.15} />
        <Line x1={265} y1={290} x2={395} y2={370} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.15} />
        <Line x1={265} y1={320} x2={395} y2={400} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.15} />
        <Polyline points="285,250 285,280 310,295 310,330 340,345" stroke="#00F2FF" strokeWidth={0.8} strokeOpacity={0.45} fill="none" />
        <Polyline points="340,275 370,290 370,340 385,350" stroke="#00F2FF" strokeWidth={0.8} strokeOpacity={0.35} fill="none" />
        <Circle cx={285} cy={280} r={1.5} fill="#00F2FF" opacity={0.5} />
        <Circle cx={310} cy={295} r={1.5} fill="#00F2FF" opacity={0.5} />
        <Circle cx={310} cy={330} r={1.5} fill="#00F2FF" opacity={0.4} />
        <Circle cx={370} cy={290} r={1.5} fill="#00F2FF" opacity={0.4} />
      </G>

      {/* Circuit patterns - right face */}
      <G clipPath="url(#clipRight)">
        <Line x1={440} y1={260} x2={440} y2={380} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.2} />
        <Line x1={470} y1={245} x2={470} y2={355} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.2} />
        <Line x1={500} y1={230} x2={500} y2={330} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.2} />
        <Line x1={405} y1={340} x2={535} y2={260} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.15} />
        <Line x1={405} y1={370} x2={535} y2={290} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.15} />
        <Line x1={405} y1={400} x2={535} y2={320} stroke="#00F2FF" strokeWidth={0.5} strokeOpacity={0.15} />
        <Polyline points="415,350 445,335 445,290 475,275" stroke="#00F2FF" strokeWidth={0.8} strokeOpacity={0.45} fill="none" />
        <Polyline points="460,360 490,345 490,300 515,285" stroke="#00F2FF" strokeWidth={0.8} strokeOpacity={0.35} fill="none" />
        <Circle cx={445} cy={335} r={1.5} fill="#00F2FF" opacity={0.5} />
        <Circle cx={445} cy={290} r={1.5} fill="#00F2FF" opacity={0.4} />
        <Circle cx={490} cy={345} r={1.5} fill="#00F2FF" opacity={0.4} />
        <Circle cx={490} cy={300} r={1.5} fill="#00F2FF" opacity={0.4} />
      </G>

      {/* Intelligence node */}
      <Circle cx={540} cy={205} r={7} fill="#00F2FF" opacity={0.9} />
      <Circle cx={540} cy={205} r={4} fill="#FFFFFF" opacity={0.85} />
      <Circle cx={540} cy={205} r={12} fill="none" stroke="#00F2FF" strokeWidth={1} opacity={0.35} />
      <Circle cx={540} cy={205} r={18} fill="none" stroke="#00F2FF" strokeWidth={0.5} opacity={0.15} />

      {/* Data emanation */}
      <G stroke="#00F2FF" strokeWidth={0.7} opacity={0.3}>
        <Line x1={552} y1={198} x2={565} y2={190} />
        <Line x1={555} y1={205} x2={570} y2={205} />
        <Line x1={552} y1={212} x2={565} y2={220} />
      </G>
      <Circle cx={565} cy={190} r={1.2} fill="#00F2FF" opacity={0.4} />
      <Circle cx={570} cy={205} r={1.2} fill="#00F2FF" opacity={0.4} />
      <Circle cx={565} cy={220} r={1.2} fill="#00F2FF" opacity={0.4} />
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

  // Dismiss keyboard before redirect so the screen container can safely
  // receive aria-hidden without trapping focus on the TextInput.
  useEffect(() => {
    if (isAuthenticated) {
      Keyboard.dismiss();
    }
  }, [isAuthenticated]);

  if (isAuthenticated) {
    return <Redirect href="/(tabs)/briefing" />;
  }

  const handleContinue = async () => {
    Keyboard.dismiss();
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
        <BaukweliCube size={120} />
        <View style={{ flexDirection: 'row', marginTop: 12, marginBottom: 4 }}>
          <Text style={[styles.title, { color: '#8FA3B8' }]}>BAU</Text>
          <Text style={[styles.title, { color: '#00F2FF' }]}>KWELI</Text>
        </View>
        <View style={styles.separator} />
        <Text style={styles.tagline}>ENGINEERING CERTAINTY FROM FIELD DATA</Text>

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
  separator: {
    width: 120,
    height: 1,
    backgroundColor: '#00F2FF',
    opacity: 0.25,
    marginVertical: 8,
  },
  tagline: {
    fontSize: 7,
    color: '#5A7A94',
    letterSpacing: 2,
    marginBottom: 28,
    opacity: 0.8,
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
