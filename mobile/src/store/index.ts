/**
 * Zustand store with MMKV persistence
 */

import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import type { Building, Ticket, Briefing } from '@/types';

// Sync log types
export type SyncLogType =
  | 'sync_start'
  | 'sync_complete'
  | 'item_synced'
  | 'item_failed'
  | 'reconnected'
  | 'disconnected';

export interface SyncLogEntry {
  id: string;
  timestamp: string;
  type: SyncLogType;
  message: string;
  details?: string;
}

// Lazy MMKV initialization to avoid TypeScript issues
function getMMKVStorage() {
  try {
    const { MMKV } = require('react-native-mmkv');
    const storage = new MMKV({ id: 'app-store' });
    return {
      getItem: (name: string) => {
        const value = storage.getString(name);
        return value ?? null;
      },
      setItem: (name: string, value: string) => {
        storage.set(name, value);
      },
      removeItem: (name: string) => {
        storage.delete(name);
      },
    };
  } catch {
    // Fallback to in-memory storage
    const inMemory: Record<string, string> = {};
    return {
      getItem: (name: string) => inMemory[name] ?? null,
      setItem: (name: string, value: string) => { inMemory[name] = value; },
      removeItem: (name: string) => { delete inMemory[name]; },
    };
  }
}

const mmkvStorage = getMMKVStorage();

// App state interface
interface AppState {
  // Network state
  isOnline: boolean;
  setIsOnline: (online: boolean) => void;

  // Selected building
  selectedBuildingId: string | null;
  setSelectedBuildingId: (id: string | null) => void;

  // Buildings cache
  buildings: Building[];
  setBuildings: (buildings: Building[]) => void;
  updateBuilding: (building: Building) => void;

  // Current briefing
  currentBriefing: Briefing | null;
  setCurrentBriefing: (briefing: Briefing | null) => void;

  // Sync state
  pendingSyncCount: number;
  setPendingSyncCount: (count: number) => void;
  lastSyncTime: string | null;
  setLastSyncTime: (time: string | null) => void;
  isSyncing: boolean;
  setIsSyncing: (syncing: boolean) => void;

  // User identity (from /auth/me)
  userId: string | null;
  setUserId: (id: string | null) => void;

  // Inspector info (legacy, used for inspection records)
  inspectorId: string | null;
  setInspectorId: (id: string | null) => void;

  // API configuration
  apiUrl: string;
  setApiUrl: (url: string) => void;

  // Sync log (ephemeral, not persisted)
  syncLog: SyncLogEntry[];
  addSyncLogEntry: (entry: Omit<SyncLogEntry, 'id' | 'timestamp'>) => void;
  clearSyncLog: () => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      // Network state
      isOnline: true,
      setIsOnline: (online) => set({ isOnline: online }),

      // Selected building
      selectedBuildingId: null,
      setSelectedBuildingId: (id) => set({ selectedBuildingId: id }),

      // Buildings cache
      buildings: [],
      setBuildings: (buildings) => set({ buildings }),
      updateBuilding: (building) =>
        set((state) => ({
          buildings: state.buildings.map((b) =>
            b.id === building.id ? building : b
          ),
        })),

      // Current briefing
      currentBriefing: null,
      setCurrentBriefing: (briefing) => set({ currentBriefing: briefing }),

      // Sync state
      pendingSyncCount: 0,
      setPendingSyncCount: (count) => set({ pendingSyncCount: count }),
      lastSyncTime: null,
      setLastSyncTime: (time) => set({ lastSyncTime: time }),
      isSyncing: false,
      setIsSyncing: (syncing) => set({ isSyncing: syncing }),

      // User identity
      userId: null,
      setUserId: (id) => set({ userId: id }),

      // Inspector info (legacy)
      inspectorId: null,
      setInspectorId: (id) => set({ inspectorId: id }),

      // API configuration
      apiUrl: 'http://localhost:8000/api/v1',
      setApiUrl: (url) => set({ apiUrl: url }),

      // Sync log (ephemeral)
      syncLog: [],
      addSyncLogEntry: (entry) =>
        set((state) => ({
          syncLog: [
            {
              ...entry,
              id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
              timestamp: new Date().toISOString(),
            },
            ...state.syncLog,
          ].slice(0, 50),
        })),
      clearSyncLog: () => set({ syncLog: [] }),
    }),
    {
      name: 'app-storage',
      storage: createJSONStorage(() => mmkvStorage),
      partialize: (state) => ({
        selectedBuildingId: state.selectedBuildingId,
        buildings: state.buildings,
        userId: state.userId,
        inspectorId: state.inspectorId,
        apiUrl: state.apiUrl,
        lastSyncTime: state.lastSyncTime,
      }),
    }
  )
);

// Tickets store (separate for performance)
interface TicketsState {
  tickets: Record<string, Ticket[]>; // Keyed by building ID
  setTicketsForBuilding: (buildingId: string, tickets: Ticket[]) => void;
  updateTicket: (ticket: Ticket) => void;
  clearTickets: () => void;
}

export const useTicketsStore = create<TicketsState>()(
  persist(
    (set) => ({
      tickets: {},
      setTicketsForBuilding: (buildingId, tickets) =>
        set((state) => ({
          tickets: { ...state.tickets, [buildingId]: tickets },
        })),
      updateTicket: (ticket) =>
        set((state) => {
          const buildingTickets = state.tickets[ticket.building_id] || [];
          return {
            tickets: {
              ...state.tickets,
              [ticket.building_id]: buildingTickets.map((t) =>
                t.id === ticket.id ? ticket : t
              ),
            },
          };
        }),
      clearTickets: () => set({ tickets: {} }),
    }),
    {
      name: 'tickets-storage',
      storage: createJSONStorage(() => mmkvStorage),
    }
  )
);

export default useAppStore;
