/**
 * Tab navigation layout with identity header.
 * Profile drawer is managed at the root layout level.
 */

import { Tabs, Redirect } from 'expo-router';
import { View, Text, StyleSheet } from 'react-native';
import { useAppStore } from '@/store';
import { useAuth } from '@/contexts/AuthContext';
import { useDrawer } from '../_layout';
import { IdentityHeader } from '@/components/profile/IdentityHeader';

// Simple icon components
function BriefingIcon({ focused }: { focused: boolean }) {
  return (
    <View style={[styles.iconContainer, focused && styles.iconFocused]}>
      <Text style={[styles.iconText, focused && styles.iconTextFocused]}>📋</Text>
    </View>
  );
}

function BuildingsIcon({ focused }: { focused: boolean }) {
  return (
    <View style={[styles.iconContainer, focused && styles.iconFocused]}>
      <Text style={[styles.iconText, focused && styles.iconTextFocused]}>🏢</Text>
    </View>
  );
}

function TasksIcon({ focused }: { focused: boolean }) {
  return (
    <View style={[styles.iconContainer, focused && styles.iconFocused]}>
      <Text style={[styles.iconText, focused && styles.iconTextFocused]}>📨</Text>
    </View>
  );
}

function SyncIcon({ focused }: { focused: boolean }) {
  const pendingCount = useAppStore((state) => state.pendingSyncCount);

  return (
    <View style={[styles.iconContainer, focused && styles.iconFocused]}>
      <Text style={[styles.iconText, focused && styles.iconTextFocused]}>🔄</Text>
      {pendingCount > 0 && (
        <View style={styles.badge}>
          <Text style={styles.badgeText}>{pendingCount > 99 ? '99+' : pendingCount}</Text>
        </View>
      )}
    </View>
  );
}

export default function TabsLayout() {
  const { isAuthenticated, isLoading } = useAuth();
  const { openDrawer } = useDrawer();

  if (isLoading) return null;
  if (!isAuthenticated) return <Redirect href="/login" />;

  return (
    <Tabs
      screenOptions={{
        header: ({ options }) => (
          <IdentityHeader
            title={options.title || ''}
            onAvatarPress={openDrawer}
          />
        ),
        tabBarStyle: {
          backgroundColor: '#111B26',
          borderTopColor: '#1A2B3C',
        },
        tabBarActiveTintColor: '#00F2FF',
        tabBarInactiveTintColor: '#5A7A94',
      }}
    >
      <Tabs.Screen
        name="briefing"
        options={{
          title: 'Briefing',
          tabBarIcon: ({ focused }) => <BriefingIcon focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="buildings"
        options={{
          title: 'Buildings',
          tabBarIcon: ({ focused }) => <BuildingsIcon focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="tasks"
        options={{
          title: 'Tasks',
          tabBarIcon: ({ focused }) => <TasksIcon focused={focused} />,
        }}
      />
      <Tabs.Screen
        name="sync"
        options={{
          title: 'Sync',
          tabBarIcon: ({ focused }) => <SyncIcon focused={focused} />,
        }}
      />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  iconContainer: {
    padding: 4,
    borderRadius: 8,
  },
  iconFocused: {
    backgroundColor: 'rgba(0, 242, 255, 0.1)',
  },
  iconText: {
    fontSize: 20,
  },
  iconTextFocused: {
    transform: [{ scale: 1.1 }],
  },
  badge: {
    position: 'absolute',
    top: -4,
    right: -8,
    backgroundColor: '#FF3B30',
    borderRadius: 10,
    minWidth: 18,
    height: 18,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 4,
  },
  badgeText: {
    color: '#E8EDF2',
    fontSize: 10,
    fontWeight: 'bold',
  },
});
