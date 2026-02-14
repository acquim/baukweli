/**
 * Tab navigation layout with identity header and profile drawer.
 */

import { useState } from 'react';
import { Tabs, Redirect } from 'expo-router';
import { View, Text, StyleSheet } from 'react-native';
import { useAppStore } from '@/store';
import { useAuth } from '@/contexts/AuthContext';
import { IdentityHeader } from '@/components/profile/IdentityHeader';
import { ProfileDrawer } from '@/components/profile/ProfileDrawer';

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
  const [drawerVisible, setDrawerVisible] = useState(false);

  if (isLoading) return null;
  if (!isAuthenticated) return <Redirect href="/login" />;

  return (
    <>
      <Tabs
        screenOptions={{
          header: () => (
            <IdentityHeader onAvatarPress={() => setDrawerVisible(true)} />
          ),
          tabBarStyle: {
            backgroundColor: '#1a1a2e',
            borderTopColor: '#2a2a4e',
          },
          tabBarActiveTintColor: '#4f8cff',
          tabBarInactiveTintColor: '#888',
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
      <ProfileDrawer
        visible={drawerVisible}
        onClose={() => setDrawerVisible(false)}
      />
    </>
  );
}

const styles = StyleSheet.create({
  iconContainer: {
    padding: 4,
    borderRadius: 8,
  },
  iconFocused: {
    backgroundColor: 'rgba(79, 140, 255, 0.1)',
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
    backgroundColor: '#ff4444',
    borderRadius: 10,
    minWidth: 18,
    height: 18,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 4,
  },
  badgeText: {
    color: '#fff',
    fontSize: 10,
    fontWeight: 'bold',
  },
});
