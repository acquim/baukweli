/**
 * Root layout with providers
 */

import { useEffect } from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { database } from '@/services/database/schema';

// React Query client
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5, // 5 minutes
      gcTime: 1000 * 60 * 30, // 30 minutes (was cacheTime)
      retry: 2,
    },
  },
});

export default function RootLayout() {
  // Initialize database on app start
  useEffect(() => {
    database.init().catch(console.error);
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <SafeAreaProvider>
        <StatusBar style="auto" />
        <Stack
          screenOptions={{
            headerStyle: {
              backgroundColor: '#1a1a2e',
            },
            headerTintColor: '#fff',
            headerTitleStyle: {
              fontWeight: 'bold',
            },
          }}
        >
          <Stack.Screen
            name="(tabs)"
            options={{ headerShown: false }}
          />
          <Stack.Screen
            name="building/[id]"
            options={{
              title: 'Building Heatmap',
              presentation: 'card',
            }}
          />
          <Stack.Screen
            name="ticket/[id]"
            options={{
              title: 'Ticket Details',
              presentation: 'card',
            }}
          />
          <Stack.Screen
            name="inspection/[ticketId]"
            options={{
              title: 'New Inspection',
              presentation: 'modal',
            }}
          />
        </Stack>
      </SafeAreaProvider>
    </QueryClientProvider>
  );
}
