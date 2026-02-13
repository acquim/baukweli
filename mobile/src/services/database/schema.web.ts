/**
 * Web stub for SQLite database - SQLite is not available on web platform.
 * All methods are no-ops that return empty results.
 */

class DatabaseHelperWeb {
  async init(): Promise<void> {
    console.warn('SQLite is not available on web platform');
  }

  async saveBuilding(_building: Record<string, unknown>): Promise<void> {}
  async getBuildings(): Promise<unknown[]> { return []; }
  async getBuilding(_id: string): Promise<unknown | null> { return null; }

  async saveTicket(_ticket: Record<string, unknown>): Promise<void> {}
  async getTickets(_buildingId?: string): Promise<unknown[]> { return []; }
  async getTicket(_id: string): Promise<unknown | null> { return null; }

  async saveInspection(_inspection: Record<string, unknown>, _localOnly?: boolean): Promise<void> {}
  async getInspections(_ticketId?: string): Promise<unknown[]> { return []; }
  async getLocalOnlyInspections(): Promise<unknown[]> { return []; }

  async addToSyncQueue(_item: Record<string, unknown>): Promise<void> {}
  async getPendingSyncItems(): Promise<unknown[]> { return []; }
  async updateSyncItemStatus(_id: string, _status: string, _error?: string): Promise<void> {}
  async removeSyncItem(_id: string): Promise<void> {}

  async saveLocalPhoto(_photo: Record<string, unknown>): Promise<void> {}
  async getLocalPhotos(_inspectionId: string): Promise<unknown[]> { return []; }
  async markPhotoUploaded(_id: string, _remoteUrl: string): Promise<void> {}
  async getUnuploadedPhotos(): Promise<unknown[]> { return []; }

  async clearAll(): Promise<void> {}
}

export const database = new DatabaseHelperWeb();
export default database;