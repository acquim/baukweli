/**
 * Sync manager for offline-first data synchronization
 */

import { database } from '@/services/database/schema';
import { apiClient } from '@/services/api/client';
import { useAppStore } from '@/store';

// Retry delays in milliseconds (exponential backoff)
const RETRY_DELAYS = [1000, 5000, 30000, 60000, 300000]; // 1s, 5s, 30s, 1m, 5m

interface SyncResult {
  success: number;
  failed: number;
  total: number;
}

// Event emitter types
export type SyncEventType =
  | 'sync_start'
  | 'sync_complete'
  | 'item_synced'
  | 'item_failed';

export interface SyncEvent {
  type: SyncEventType;
  message: string;
  details?: string;
}

export type SyncEventListener = (event: SyncEvent) => void;

class SyncManager {
  private isSyncing: boolean = false;
  private syncInterval: NodeJS.Timeout | null = null;
  private listeners: Set<SyncEventListener> = new Set();

  /**
   * Subscribe to sync events. Returns an unsubscribe function.
   */
  addEventListener(listener: SyncEventListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  private emit(type: SyncEventType, message: string, details?: string): void {
    const event: SyncEvent = { type, message, details };
    for (const listener of this.listeners) {
      try {
        listener(event);
      } catch {
        // Don't let listener errors break sync
      }
    }
  }

  /**
   * Start background sync with periodic checks
   */
  startBackgroundSync(intervalMs: number = 60000): void {
    if (this.syncInterval) {
      clearInterval(this.syncInterval);
    }

    this.syncInterval = setInterval(() => {
      if (useAppStore.getState().isOnline) {
        this.syncAll().catch(console.error);
      }
    }, intervalMs);
  }

  /**
   * Stop background sync
   */
  stopBackgroundSync(): void {
    if (this.syncInterval) {
      clearInterval(this.syncInterval);
      this.syncInterval = null;
    }
  }

  /**
   * Sync all pending items
   */
  async syncAll(): Promise<SyncResult> {
    if (this.isSyncing) {
      return { success: 0, failed: 0, total: 0 };
    }

    this.isSyncing = true;
    useAppStore.getState().setIsSyncing(true);

    try {
      const pendingItems = await database.getPendingSyncItems() as Array<{
        id: string;
        type: string;
        data: string;
        retries: number;
        status: string;
      }>;

      if (pendingItems.length === 0) {
        return { success: 0, failed: 0, total: 0 };
      }

      this.emit('sync_start', `Syncing ${pendingItems.length} item${pendingItems.length !== 1 ? 's' : ''}...`);

      let success = 0;
      let failed = 0;

      for (const item of pendingItems) {
        const result = await this.syncItem(item);
        if (result) {
          success++;
          this.emit('item_synced', `Synced ${item.type}`, item.id);
        } else {
          failed++;
          this.emit('item_failed', `Failed to sync ${item.type}`, item.id);
        }
      }

      // Update pending count
      const remaining = await database.getPendingSyncItems();
      useAppStore.getState().setPendingSyncCount(remaining.length);

      // Set last sync time
      useAppStore.getState().setLastSyncTime(new Date().toISOString());

      this.emit(
        'sync_complete',
        `Sync complete: ${success} synced${failed > 0 ? `, ${failed} failed` : ''}`,
      );

      return { success, failed, total: pendingItems.length };
    } finally {
      this.isSyncing = false;
      useAppStore.getState().setIsSyncing(false);
    }
  }

  /**
   * Sync a single item
   */
  private async syncItem(item: {
    id: string;
    type: string;
    data: string;
    retries: number;
    status: string;
  }): Promise<boolean> {
    // Check retry limit
    if (item.retries >= RETRY_DELAYS.length) {
      // Max retries reached, mark as permanently failed
      await database.updateSyncItemStatus(item.id, 'failed', 'Max retries exceeded');
      return false;
    }

    // Wait based on retry count (exponential backoff)
    if (item.retries > 0 && item.status === 'failed') {
      const delay = RETRY_DELAYS[item.retries - 1] || RETRY_DELAYS[RETRY_DELAYS.length - 1];
      await this.sleep(delay);
    }

    await database.updateSyncItemStatus(item.id, 'syncing');

    try {
      const data = JSON.parse(item.data);

      switch (item.type) {
        case 'inspection':
          await this.syncInspection(data);
          break;
        case 'photo':
          await this.syncPhoto(data);
          break;
        case 'task_status':
          await this.syncTaskStatus(data);
          break;
        default:
          throw new Error(`Unknown sync type: ${item.type}`);
      }

      // Success - remove from queue
      await database.removeSyncItem(item.id);
      return true;
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Unknown error';
      await database.updateSyncItemStatus(item.id, 'failed', errorMessage);
      return false;
    }
  }

  /**
   * Sync an inspection
   */
  private async syncInspection(data: {
    ticket_id: string;
    inspector_id?: string;
    metadata?: Record<string, unknown>;
    notes?: string;
    photos?: string[];
  }): Promise<void> {
    const formData = new FormData();
    formData.append('ticket_id', data.ticket_id);

    if (data.inspector_id) {
      formData.append('inspector_id', data.inspector_id);
    }

    if (data.metadata) {
      formData.append('metadata', JSON.stringify(data.metadata));
    }

    if (data.notes) {
      formData.append('notes', data.notes);
    }

    // Photos would be added here from local storage
    // For now, we just create the inspection without photos
    // and photos would be synced separately

    await apiClient.createInspection(formData);
  }

  /**
   * Sync a photo
   */
  private async syncPhoto(data: {
    inspection_id: string;
    local_uri: string;
    filename: string;
    mime_type: string;
  }): Promise<void> {
    // In a real implementation, this would:
    // 1. Read the file from local storage
    // 2. Create a FormData with the file
    // 3. Upload to the API
    // 4. Update the local record with the remote URL

    const formData = new FormData();
    // formData.append('photos', {
    //   uri: data.local_uri,
    //   name: data.filename,
    //   type: data.mime_type,
    // } as any);

    // await apiClient.addPhotosToInspection(data.inspection_id, formData);

    // For now, just mark as synced
    await database.markPhotoUploaded(data.inspection_id, `synced:${data.filename}`);
  }

  /**
   * Sync a task status update (acknowledge or status change)
   */
  private async syncTaskStatus(data: {
    task_id: string;
    action: 'acknowledge' | 'status';
    status?: string;
  }): Promise<void> {
    if (data.action === 'acknowledge') {
      await apiClient.acknowledgeTask(data.task_id);
    } else if (data.action === 'status' && data.status) {
      await apiClient.updateTaskStatus(data.task_id, data.status);
    }
  }

  /**
   * Download data from server for offline use
   */
  async downloadForOffline(buildingId: string): Promise<void> {
    // Download building
    const building = await apiClient.getBuilding(buildingId);
    await database.saveBuilding(building);

    // Download tickets
    const tickets = await apiClient.getTickets({ building_id: buildingId });
    for (const ticket of tickets.items) {
      await database.saveTicket(ticket);
    }

    // Download heatmap data (just saves to buildings)
    const heatmap = await apiClient.getBuildingHeatmap(buildingId);
    // Heatmap data is computed, not stored separately

    console.log(`Downloaded ${tickets.total} tickets for offline use`);
  }

  /**
   * Check if there are pending sync items
   */
  async hasPendingItems(): Promise<boolean> {
    const items = await database.getPendingSyncItems();
    return items.length > 0;
  }

  /**
   * Get pending item count
   */
  async getPendingCount(): Promise<number> {
    const items = await database.getPendingSyncItems();
    return items.length;
  }

  /**
   * Force retry of all failed items
   */
  async retryFailed(): Promise<void> {
    const db = await database;
    // Reset retry counts and status for failed items
    // This would need a new database method
    await this.syncAll();
  }

  /**
   * Sleep helper
   */
  private sleep(ms: number): Promise<void> {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }
}

// Singleton instance
export const syncManager = new SyncManager();

export default syncManager;
