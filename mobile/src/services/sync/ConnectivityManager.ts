/**
 * Singleton that wraps @react-native-community/netinfo to monitor
 * connectivity and trigger automatic sync on reconnection.
 */

import NetInfo, { NetInfoState, NetInfoSubscription } from '@react-native-community/netinfo';
import { useAppStore } from '@/store';
import { syncManager } from './SyncManager';

class ConnectivityManager {
  private unsubscribe: NetInfoSubscription | null = null;
  private wasOnline: boolean = true;

  /**
   * Determines if the device has usable connectivity.
   * Treats null values as connected (optimistic default).
   */
  private isConnected(state: NetInfoState): boolean {
    return state.isConnected !== false && state.isInternetReachable !== false;
  }

  /**
   * Begin listening for connectivity changes.
   * Fetches the initial state then subscribes for updates.
   */
  async start(): Promise<void> {
    // Fetch initial state
    const initialState = await NetInfo.fetch();
    const online = this.isConnected(initialState);
    this.wasOnline = online;
    useAppStore.getState().setIsOnline(online);

    // Subscribe to changes
    this.unsubscribe = NetInfo.addEventListener((state) => {
      const nowOnline = this.isConnected(state);
      useAppStore.getState().setIsOnline(nowOnline);

      if (!this.wasOnline && nowOnline) {
        // Offline → Online transition
        useAppStore.getState().addSyncLogEntry({
          type: 'reconnected',
          message: 'Network reconnected',
        });
        syncManager.syncAll().catch(console.error);
      } else if (this.wasOnline && !nowOnline) {
        // Online → Offline transition
        useAppStore.getState().addSyncLogEntry({
          type: 'disconnected',
          message: 'Network disconnected',
        });
      }

      this.wasOnline = nowOnline;
    });
  }

  /**
   * Stop listening and clean up the subscription.
   */
  stop(): void {
    if (this.unsubscribe) {
      this.unsubscribe();
      this.unsubscribe = null;
    }
  }
}

export const connectivityManager = new ConnectivityManager();

export default connectivityManager;
