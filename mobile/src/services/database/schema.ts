/**
 * SQLite database schema and migrations for offline storage
 */

import * as SQLite from 'expo-sqlite';

const DB_NAME = 'hmi_mobile.db';

// Current schema version
const SCHEMA_VERSION = 1;

// SQL statements for creating tables
const CREATE_TABLES = `
-- Buildings table
CREATE TABLE IF NOT EXISTS buildings (
  id TEXT PRIMARY KEY,
  erp_id TEXT NOT NULL,
  address TEXT NOT NULL,
  risk_score REAL DEFAULT 0.0,
  floor_count INTEGER DEFAULT 5,
  units_per_floor INTEGER DEFAULT 4,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  synced_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_buildings_erp_id ON buildings(erp_id);

-- Tickets table
CREATE TABLE IF NOT EXISTS tickets (
  id TEXT PRIMARY KEY,
  building_id TEXT NOT NULL,
  description_clean TEXT NOT NULL,
  category_raw TEXT,
  category TEXT NOT NULL,
  is_ghost INTEGER DEFAULT 0,
  ghost_related_ids TEXT,
  unit_id TEXT,
  status TEXT NOT NULL DEFAULT 'detected',
  human_flagged INTEGER DEFAULT 0,
  ticket_created_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  synced_at TEXT,
  FOREIGN KEY (building_id) REFERENCES buildings(id)
);

CREATE INDEX IF NOT EXISTS idx_tickets_building_id ON tickets(building_id);
CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets(category);
CREATE INDEX IF NOT EXISTS idx_tickets_is_ghost ON tickets(is_ghost);
CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);

-- Inspections table
CREATE TABLE IF NOT EXISTS inspections (
  id TEXT PRIMARY KEY,
  ticket_id TEXT NOT NULL,
  inspector_id TEXT,
  metadata TEXT,
  photo_urls TEXT,
  notes TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  synced_at TEXT,
  local_only INTEGER DEFAULT 0,
  FOREIGN KEY (ticket_id) REFERENCES tickets(id)
);

CREATE INDEX IF NOT EXISTS idx_inspections_ticket_id ON inspections(ticket_id);
CREATE INDEX IF NOT EXISTS idx_inspections_local_only ON inspections(local_only);

-- Sync queue table
CREATE TABLE IF NOT EXISTS sync_queue (
  id TEXT PRIMARY KEY,
  type TEXT NOT NULL,
  data TEXT NOT NULL,
  created_at TEXT NOT NULL,
  status TEXT DEFAULT 'pending',
  retries INTEGER DEFAULT 0,
  last_error TEXT,
  last_attempt TEXT
);

CREATE INDEX IF NOT EXISTS idx_sync_queue_status ON sync_queue(status);
CREATE INDEX IF NOT EXISTS idx_sync_queue_type ON sync_queue(type);

-- Local photos table (before upload)
CREATE TABLE IF NOT EXISTS local_photos (
  id TEXT PRIMARY KEY,
  inspection_id TEXT NOT NULL,
  local_uri TEXT NOT NULL,
  filename TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  size_bytes INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  uploaded INTEGER DEFAULT 0,
  remote_url TEXT,
  FOREIGN KEY (inspection_id) REFERENCES inspections(id)
);

CREATE INDEX IF NOT EXISTS idx_local_photos_inspection_id ON local_photos(inspection_id);
CREATE INDEX IF NOT EXISTS idx_local_photos_uploaded ON local_photos(uploaded);

-- Schema version table
CREATE TABLE IF NOT EXISTS schema_version (
  version INTEGER PRIMARY KEY,
  applied_at TEXT NOT NULL
);
`;

// Open or create database
export async function openDatabase(): Promise<SQLite.SQLiteDatabase> {
  const db = await SQLite.openDatabaseAsync(DB_NAME);
  return db;
}

// Initialize database with schema
export async function initializeDatabase(): Promise<SQLite.SQLiteDatabase> {
  const db = await openDatabase();

  // Run schema creation
  await db.execAsync(CREATE_TABLES);

  // Check and update schema version
  const versionResult = await db.getFirstAsync<{ version: number }>(
    'SELECT version FROM schema_version ORDER BY version DESC LIMIT 1'
  );

  const currentVersion = versionResult?.version || 0;

  if (currentVersion < SCHEMA_VERSION) {
    // Run migrations if needed
    await runMigrations(db, currentVersion, SCHEMA_VERSION);

    // Update version
    await db.runAsync(
      'INSERT OR REPLACE INTO schema_version (version, applied_at) VALUES (?, ?)',
      SCHEMA_VERSION,
      new Date().toISOString()
    );
  }

  return db;
}

// Run migrations between versions
async function runMigrations(
  db: SQLite.SQLiteDatabase,
  fromVersion: number,
  toVersion: number
): Promise<void> {
  // Add future migrations here
  // if (fromVersion < 2) { ... }
}

// Database helper functions
export class DatabaseHelper {
  private db: SQLite.SQLiteDatabase | null = null;

  async init(): Promise<void> {
    if (!this.db) {
      this.db = await initializeDatabase();
    }
  }

  private getDb(): SQLite.SQLiteDatabase {
    if (!this.db) {
      throw new Error('Database not initialized. Call init() first.');
    }
    return this.db;
  }

  // Buildings
  async saveBuilding(building: {
    id: string;
    erp_id: string;
    address: string;
    risk_score: number;
    floor_count: number;
    units_per_floor: number;
    created_at: string;
    updated_at: string;
  }): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      `INSERT OR REPLACE INTO buildings
       (id, erp_id, address, risk_score, floor_count, units_per_floor, created_at, updated_at, synced_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      building.id,
      building.erp_id,
      building.address,
      building.risk_score,
      building.floor_count,
      building.units_per_floor,
      building.created_at,
      building.updated_at,
      new Date().toISOString()
    );
  }

  async getBuildings(): Promise<unknown[]> {
    const db = this.getDb();
    return db.getAllAsync('SELECT * FROM buildings ORDER BY updated_at DESC');
  }

  async getBuilding(id: string): Promise<unknown | null> {
    const db = this.getDb();
    return db.getFirstAsync('SELECT * FROM buildings WHERE id = ?', id);
  }

  // Tickets
  async saveTicket(ticket: {
    id: string;
    building_id: string;
    description_clean: string;
    category_raw: string | null;
    category: string;
    is_ghost: boolean;
    ghost_related_ids: string[] | null;
    unit_id: string | null;
    status: string;
    human_flagged: boolean;
    ticket_created_at: string;
    created_at: string;
    updated_at: string;
  }): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      `INSERT OR REPLACE INTO tickets
       (id, building_id, description_clean, category_raw, category, is_ghost,
        ghost_related_ids, unit_id, status, human_flagged, ticket_created_at,
        created_at, updated_at, synced_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      ticket.id,
      ticket.building_id,
      ticket.description_clean,
      ticket.category_raw,
      ticket.category,
      ticket.is_ghost ? 1 : 0,
      ticket.ghost_related_ids ? JSON.stringify(ticket.ghost_related_ids) : null,
      ticket.unit_id,
      ticket.status,
      ticket.human_flagged ? 1 : 0,
      ticket.ticket_created_at,
      ticket.created_at,
      ticket.updated_at,
      new Date().toISOString()
    );
  }

  async getTickets(buildingId?: string): Promise<unknown[]> {
    const db = this.getDb();
    if (buildingId) {
      return db.getAllAsync(
        'SELECT * FROM tickets WHERE building_id = ? ORDER BY ticket_created_at DESC',
        buildingId
      );
    }
    return db.getAllAsync('SELECT * FROM tickets ORDER BY ticket_created_at DESC');
  }

  async getTicket(id: string): Promise<unknown | null> {
    const db = this.getDb();
    return db.getFirstAsync('SELECT * FROM tickets WHERE id = ?', id);
  }

  // Inspections
  async saveInspection(inspection: {
    id: string;
    ticket_id: string;
    inspector_id: string | null;
    metadata: Record<string, unknown>;
    photo_urls: string[];
    notes: string | null;
    created_at: string;
    updated_at: string;
  }, localOnly = false): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      `INSERT OR REPLACE INTO inspections
       (id, ticket_id, inspector_id, metadata, photo_urls, notes,
        created_at, updated_at, synced_at, local_only)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      inspection.id,
      inspection.ticket_id,
      inspection.inspector_id,
      JSON.stringify(inspection.metadata),
      JSON.stringify(inspection.photo_urls),
      inspection.notes,
      inspection.created_at,
      inspection.updated_at,
      localOnly ? null : new Date().toISOString(),
      localOnly ? 1 : 0
    );
  }

  async getInspections(ticketId?: string): Promise<unknown[]> {
    const db = this.getDb();
    if (ticketId) {
      return db.getAllAsync(
        'SELECT * FROM inspections WHERE ticket_id = ? ORDER BY created_at DESC',
        ticketId
      );
    }
    return db.getAllAsync('SELECT * FROM inspections ORDER BY created_at DESC');
  }

  async getLocalOnlyInspections(): Promise<unknown[]> {
    const db = this.getDb();
    return db.getAllAsync('SELECT * FROM inspections WHERE local_only = 1');
  }

  // Sync queue
  async addToSyncQueue(item: {
    id: string;
    type: 'inspection' | 'photo';
    data: Record<string, unknown>;
  }): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      `INSERT INTO sync_queue (id, type, data, created_at, status)
       VALUES (?, ?, ?, ?, 'pending')`,
      item.id,
      item.type,
      JSON.stringify(item.data),
      new Date().toISOString()
    );
  }

  async getPendingSyncItems(): Promise<unknown[]> {
    const db = this.getDb();
    return db.getAllAsync(
      `SELECT * FROM sync_queue WHERE status IN ('pending', 'failed')
       ORDER BY created_at ASC`
    );
  }

  async updateSyncItemStatus(
    id: string,
    status: 'pending' | 'syncing' | 'synced' | 'failed',
    error?: string
  ): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      `UPDATE sync_queue SET status = ?, last_error = ?, last_attempt = ?,
       retries = retries + CASE WHEN ? = 'failed' THEN 1 ELSE 0 END
       WHERE id = ?`,
      status,
      error || null,
      new Date().toISOString(),
      status,
      id
    );
  }

  async removeSyncItem(id: string): Promise<void> {
    const db = this.getDb();
    await db.runAsync('DELETE FROM sync_queue WHERE id = ?', id);
  }

  // Local photos
  async saveLocalPhoto(photo: {
    id: string;
    inspection_id: string;
    local_uri: string;
    filename: string;
    mime_type: string;
    size_bytes: number;
  }): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      `INSERT INTO local_photos
       (id, inspection_id, local_uri, filename, mime_type, size_bytes, created_at)
       VALUES (?, ?, ?, ?, ?, ?, ?)`,
      photo.id,
      photo.inspection_id,
      photo.local_uri,
      photo.filename,
      photo.mime_type,
      photo.size_bytes,
      new Date().toISOString()
    );
  }

  async getLocalPhotos(inspectionId: string): Promise<unknown[]> {
    const db = this.getDb();
    return db.getAllAsync(
      'SELECT * FROM local_photos WHERE inspection_id = ? ORDER BY created_at',
      inspectionId
    );
  }

  async markPhotoUploaded(id: string, remoteUrl: string): Promise<void> {
    const db = this.getDb();
    await db.runAsync(
      'UPDATE local_photos SET uploaded = 1, remote_url = ? WHERE id = ?',
      remoteUrl,
      id
    );
  }

  async getUnuploadedPhotos(): Promise<unknown[]> {
    const db = this.getDb();
    return db.getAllAsync('SELECT * FROM local_photos WHERE uploaded = 0');
  }

  async getBuildingsWithPendingSync(): Promise<string[]> {
    const db = this.getDb();
    const rows = await db.getAllAsync<{ building_id: string }>(
      `SELECT DISTINCT t.building_id
       FROM sync_queue sq
       JOIN inspections i ON sq.id = i.id
       JOIN tickets t ON i.ticket_id = t.id
       WHERE sq.status IN ('pending', 'failed')`
    );
    return rows.map((r) => r.building_id);
  }

  // Clear all data (for testing/logout)
  async clearAll(): Promise<void> {
    const db = this.getDb();
    await db.execAsync(`
      DELETE FROM local_photos;
      DELETE FROM sync_queue;
      DELETE FROM inspections;
      DELETE FROM tickets;
      DELETE FROM buildings;
    `);
  }
}

// Singleton instance
export const database = new DatabaseHelper();

export default database;
