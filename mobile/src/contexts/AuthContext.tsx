/**
 * Auth0 authentication context using expo-auth-session with PKCE.
 */

import React, { createContext, useContext, useEffect, useState, useCallback, useRef } from 'react';
import * as AuthSession from 'expo-auth-session';
import * as SecureStore from 'expo-secure-store';
import * as WebBrowser from 'expo-web-browser';
import Constants from 'expo-constants';

WebBrowser.maybeCompleteAuthSession();

const AUTH0_DOMAIN = Constants.expoConfig?.extra?.auth0Domain || '';
const AUTH0_CLIENT_ID = Constants.expoConfig?.extra?.auth0ClientId || '';
const AUTH0_AUDIENCE = Constants.expoConfig?.extra?.auth0Audience || '';

const TOKEN_KEY = 'auth_access_token';
const REFRESH_TOKEN_KEY = 'auth_refresh_token';
const USER_KEY = 'auth_user';

interface AuthUser {
  sub: string;
  email: string;
  name?: string;
  picture?: string;
}

export interface LoginOptions {
  organization?: string;
  loginHint?: string;
}

interface AuthContextType {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (options?: LoginOptions) => Promise<void>;
  logout: () => Promise<void>;
  getAccessToken: () => Promise<string | null>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  isAuthenticated: false,
  isLoading: true,
  login: async () => {},
  logout: async () => {},
  getAccessToken: async () => null,
});

export function useAuth() {
  return useContext(AuthContext);
}

function useAuthDiscovery() {
  return AuthSession.useAutoDiscovery(`https://${AUTH0_DOMAIN}`);
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const discovery = useAuthDiscovery();

  // Store pending login options to pass as extraParams
  const pendingLoginOptions = useRef<LoginOptions | undefined>(undefined);

  const redirectUri = AuthSession.makeRedirectUri({
    scheme: 'hmi-mobile',
  });

  const [request, result, promptAsync] = AuthSession.useAuthRequest(
    {
      clientId: AUTH0_CLIENT_ID,
      redirectUri,
      scopes: ['openid', 'profile', 'email', 'offline_access'],
      extraParams: {
        audience: AUTH0_AUDIENCE,
      },
      usePKCE: true,
    },
    discovery ?? undefined,
  );

  // Restore session on mount
  useEffect(() => {
    (async () => {
      try {
        const storedToken = await SecureStore.getItemAsync(TOKEN_KEY);
        const storedUser = await SecureStore.getItemAsync(USER_KEY);
        if (storedToken && storedUser) {
          setUser(JSON.parse(storedUser));
        }
      } catch {
        // Ignore errors on restore
      } finally {
        setIsLoading(false);
      }
    })();
  }, []);

  // Handle auth result
  useEffect(() => {
    if (result?.type === 'success' && result.params.code && discovery) {
      (async () => {
        try {
          const tokenResult = await AuthSession.exchangeCodeAsync(
            {
              clientId: AUTH0_CLIENT_ID,
              code: result.params.code,
              redirectUri,
              extraParams: {
                code_verifier: request?.codeVerifier || '',
              },
            },
            discovery,
          );

          if (tokenResult.accessToken) {
            await SecureStore.setItemAsync(TOKEN_KEY, tokenResult.accessToken);
            if (tokenResult.refreshToken) {
              await SecureStore.setItemAsync(REFRESH_TOKEN_KEY, tokenResult.refreshToken);
            }

            // Fetch user info
            const userInfoResponse = await fetch(`https://${AUTH0_DOMAIN}/userinfo`, {
              headers: { Authorization: `Bearer ${tokenResult.accessToken}` },
            });
            if (userInfoResponse.ok) {
              const userInfo = await userInfoResponse.json();
              const authUser: AuthUser = {
                sub: userInfo.sub,
                email: userInfo.email,
                name: userInfo.name,
                picture: userInfo.picture,
              };
              await SecureStore.setItemAsync(USER_KEY, JSON.stringify(authUser));
              setUser(authUser);
            }
          }
        } catch (error) {
          console.error('Token exchange failed:', error);
        }
      })();
    }
  }, [result, discovery]);

  const login = useCallback(async (options?: LoginOptions) => {
    if (request) {
      pendingLoginOptions.current = options;

      // Build extra params including any login options
      const extraParams: Record<string, string> = {
        audience: AUTH0_AUDIENCE,
      };
      if (options?.organization) {
        extraParams.organization = options.organization;
      }
      if (options?.loginHint) {
        extraParams.login_hint = options.loginHint;
      }

      // Update the request's extraParams before prompting
      if (request.extraParams) {
        Object.assign(request.extraParams, extraParams);
      }

      await promptAsync();
    }
  }, [request, promptAsync]);

  const logout = useCallback(async () => {
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    await SecureStore.deleteItemAsync(REFRESH_TOKEN_KEY);
    await SecureStore.deleteItemAsync(USER_KEY);
    setUser(null);
  }, []);

  const getAccessToken = useCallback(async () => {
    return SecureStore.getItemAsync(TOKEN_KEY);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        logout,
        getAccessToken,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
