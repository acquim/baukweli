/**
 * Root layout with providers and profile drawer available on all screens.
 */

import { useEffect, useState, createContext, useContext, useCallback } from 'react';
import { View } from 'react-native';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import * as Notifications from 'expo-notifications';
import { database } from '@/services/database/schema';
import { connectivityManager } from '@/services/sync/ConnectivityManager';
import { syncManager } from '@/services/sync/SyncManager';
import { useAppStore } from '@/store';
import { AuthProvider, useAuth } from '@/contexts/AuthContext';
import { Redirect } from 'expo-router';
import { AvatarButton } from '@/components/profile/AvatarButton';
import { StatusIndicators } from '@/components/profile/StatusIndicators';
import { ProfileDrawer } from '@/components/profile/ProfileDrawer';
import { webSocketManager } from '@/services/ws/WebSocketManager';

// React Query client
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // 5 minutes
      gcTime: 1000 * 60 * 30, // 30 minutes
      retry: 2,
    },
  },
});

// Drawer context so any screen can open the profile drawer
interface DrawerContextType {
  openDrawer: () => void;
}

const DrawerContext = createContext<DrawerContextType>({ openDrawer: () => {} });
export function useDrawer() {
  return useContext(DrawerContext);
}

function AuthGate({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isLoading, user } = useAuth();

  if (isLoading) return null;
  if (!isAuthenticated) return <Redirect href="/login" />;

  // Block access when tenant is not active (pending or suspended)
  const status = user?.tenant_status;
  if (status && status !== 'active') {
    return <Redirect href="/onboarding-pending" />;
  }

  return <>{children}</>;
}

function RootNavigator() {
  const [drawerVisible, setDrawerVisible] = useState(false);
  const openDrawer = useCallback(() => setDrawerVisible(true), []);
  const { isAuthenticated, getAccessToken } = useAuth();

  // Initialize database on app start
  useEffect(() => {
    database.init().catch(console.error);
  }, []);

  // Initialize connectivity monitoring, background sync, and event bridge
  useEffect(() => {
    let unsubscribeEvents: (() => void) | null = null;

    async function init() {
      // Start connectivity monitoring (updates store.isOnline, triggers sync on reconnect)
      await connectivityManager.start();

      // Start periodic background sync (checks every 60s if online)
      syncManager.startBackgroundSync(60000);

      // Load initial pending count
      try {
        const count = await syncManager.getPendingCount();
        useAppStore.getState().setPendingSyncCount(count);
      } catch {
        // DB may not be ready yet
      }

      // Bridge sync events into the store's sync log
      unsubscribeEvents = syncManager.addEventListener((event) => {
        useAppStore.getState().addSyncLogEntry({
          type: event.type,
          message: event.message,
          details: event.details,
        });
      });
    }

    init().catch(console.error);

    return () => {
      connectivityManager.stop();
      syncManager.stopBackgroundSync();
      if (unsubscribeEvents) unsubscribeEvents();
    };
  }, []);

  // Refresh tasks when a push notification arrives or is tapped
  useEffect(() => {
    const receivedSub = Notifications.addNotificationReceivedListener(() => {
      queryClient.invalidateQueries({ queryKey: ['dispatched-tasks'] });
    });
    const responseSub = Notifications.addNotificationResponseReceivedListener(() => {
      queryClient.invalidateQueries({ queryKey: ['dispatched-tasks'] });
    });

    return () => {
      receivedSub.remove();
      responseSub.remove();
    };
  }, []);

  // Connect WebSocket when authenticated, disconnect on logout
  useEffect(() => {
    if (!isAuthenticated) return;

    webSocketManager.start(getAccessToken).catch(console.error);

    const unsubscribe = webSocketManager.addEventListener((event) => {
      if (event.type === 'task_dispatched' || event.type === 'task_updated') {
        queryClient.invalidateQueries({ queryKey: ['dispatched-tasks'] });
      }
    });

    return () => {
      unsubscribe();
      webSocketManager.stop();
    };
  }, [isAuthenticated, getAccessToken]);

  const headerRight = () => (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
      <StatusIndicators compact />
      <AvatarButton size={32} onPress={openDrawer} />
    </View>
  );

  return (
    <DrawerContext.Provider value={{ openDrawer }}>
      <Stack
        screenOptions={{
          headerStyle: {
            backgroundColor: '#111B26',
          },
          headerTintColor: '#E8EDF2',
          headerTitleStyle: {
            fontWeight: 'bold',
          },
        }}
      >
        <Stack.Screen
          name="login"
          options={{ headerShown: false }}
        />
        <Stack.Screen
          name="onboarding-pending"
          options={{ headerShown: false }}
        />
        <Stack.Screen
          name="(tabs)"
          options={{ headerShown: false }}
        />
        <Stack.Screen
          name="building/[id]"
          options={{
            title: 'Building Heatmap',
            presentation: 'card',
            headerRight,
          }}
        />
        <Stack.Screen
          name="ticket/[id]"
          options={{
            title: 'Ticket Details',
            presentation: 'card',
            headerRight,
          }}
        />
        <Stack.Screen
          name="inspection/[ticketId]"
          options={{
            title: 'New Inspection',
            presentation: 'modal',
            headerRight,
          }}
        />
        <Stack.Screen
          name="inspection-summary"
          options={{
            title: 'Inspection Complete',
            presentation: 'card',
            headerRight,
          }}
        />
      </Stack>
      <ProfileDrawer
        visible={drawerVisible}
        onClose={() => setDrawerVisible(false)}
      />
    </DrawerContext.Provider>
  );
}

export default function RootLayout() {
  return (
    <AuthProvider>
      <QueryClientProvider client={queryClient}>
        <SafeAreaProvider>
          <StatusBar style="auto" />
          <RootNavigator />
        </SafeAreaProvider>
      </QueryClientProvider>
    </AuthProvider>
  );
}
