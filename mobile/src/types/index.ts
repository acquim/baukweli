/**
 * Type definitions for Baukweli Mobile App
 */

// Building types
export interface Building {
  id: string;
  erp_id: string;
  address: string;
  risk_score: number;
  floor_count: number;
  units_per_floor: number;
  created_at: string;
  updated_at: string;
}

// Ticket types
export type TicketStatus = 'detected' | 'assigned' | 'inspected' | 'work_done' | 'verified' | 'resolved';

export interface Ticket {
  id: string;
  building_id: string;
  description_clean: string;
  category_raw: string | null;
  category: string;
  is_ghost: boolean;
  ghost_related_ids: string[] | null;
  unit_id: string | null;
  status: TicketStatus;
  human_flagged: boolean;
  ticket_created_at: string;
  created_at: string;
  updated_at: string;
}

export interface TicketDetail extends Ticket {
  building_erp_id: string | null;
  building_address: string | null;
  last_inspected_by: string | null;
  last_inspected_at: string | null;
}

// Inspection types
export type InspectionType = 'baseline' | 'verification';

export interface Inspection {
  id: string;
  ticket_id: string;
  inspector_id: string | null;
  inspection_type: InspectionType;
  metadata: Record<string, unknown>;
  photo_urls: string[];
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface InspectionDetail extends Inspection {
  ticket_category: string | null;
  ticket_unit_id: string | null;
  building_id: string | null;
  building_address: string | null;
  inspector_name: string | null;
}

// Priority/Briefing types
export interface PriorityTicket {
  id: string;
  building_id: string;
  description_clean: string;
  category: string;
  unit_id: string | null;
  status: TicketStatus;
  is_ghost: boolean;
  human_flagged: boolean;
  ticket_created_at: string;
  priority_score: number;
  severity_score: number;
  recurrence_score: number;
  human_flag_score: number;
}

export interface Briefing {
  building_id: string;
  building_erp_id: string;
  building_address: string;
  priorities: PriorityTicket[];
  completed_today: PriorityTicket[];
  total_open_tickets: number;
  ghost_count: number;
  human_flagged_count: number;
  generated_at: string;
  inspector_completed_today: number;
}

export interface NextPriorityResponse {
  ticket: PriorityTicket | null;
}

// Heatmap types
export interface UnitRiskData {
  unit_id: string;
  floor: number;
  position: number;
  ticket_count: number;
  open_ticket_count: number;
  inspected_count: number;
  max_priority: number;
  risk_level: 'low' | 'medium' | 'high' | 'critical';
  has_ghost: boolean;
  categories: string[];
}

export interface BuildingHeatmap {
  building_id: string;
  erp_id: string;
  address: string;
  floor_count: number;
  units_per_floor: number;
  units: UnitRiskData[];
  total_tickets: number;
  total_open_tickets: number;
}

// Survey types
export type SurveyFieldType =
  | 'text'
  | 'textarea'
  | 'number'
  | 'select'
  | 'multiselect'
  | 'photo'
  | 'multipoint_scan'
  | 'meter_reading'
  | 'checkbox'
  | 'date'
  | 'instruction';

export interface ScanPoint {
  id: string;
  label: string;
  unit: string;
}

export interface SurveyFieldOption {
  value: string;
  label: string;
}

export interface PhotoGuide {
  title: string;
  instructions: string[];
  overlayType: 'corner_junction' | 'thermal_bridge' | 'wall_surface';
}

export interface SurveyField {
  id: string;
  type: SurveyFieldType;
  label: string;
  required: boolean;
  mandatory?: boolean;
  placeholder?: string;
  options?: SurveyFieldOption[];
  scanPoints?: ScanPoint[];
  min?: number;
  max?: number;
  unit?: string;
  photoGuide?: PhotoGuide;
  interactive?: boolean;
  condition?: {
    field: string;
    operator: 'eq' | 'ne' | 'gt' | 'lt' | 'in';
    value: unknown;
  };
}

export interface SurveySection {
  id: string;
  title: string;
  description?: string;
  fields: SurveyField[];
}

export interface SurveyManifest {
  id?: string;
  category: string;
  title?: string;
  version: string;
  sections: SurveySection[];
}

// Dispatch Task types
export interface DispatchTask {
  id: string;
  building_id: string;
  building_address: string;
  assigned_to: string | null;
  inspector_name: string | null;
  title: string;
  message: string;
  priority: 'urgent' | 'normal';
  status: 'pending' | 'acknowledged' | 'in_progress' | 'completed' | 'cancelled';
  task_type: 'manual' | 'verification' | 're_repair';
  source_ticket_id: string | null;
  ticket_ids: string[] | null;
  acknowledged_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DispatchTaskListResponse {
  tasks: DispatchTask[];
}

// Shield types
export type ShieldLevel = 'none' | 'partial' | 'strong' | 'airtight';
export type GpsStatus = 'acquiring' | 'locked' | 'unavailable';

export interface ShieldRequirement {
  id: string;
  label: string;
  met: boolean;
}

export interface ShieldState {
  percentage: number;
  level: ShieldLevel;
  requirements: ShieldRequirement[];
  missingItems: string[];
  canSubmit: boolean;
}

export interface ShieldCategoryConfig {
  minPhotos: number;
  requiresMoisture: boolean;
  requiresGps: boolean;
  gpsMaxAccuracy: number;
  hardGate: boolean;
  label: string;
  hint: string;
}

// Sync types
export type SyncStatus = 'pending' | 'syncing' | 'synced' | 'failed';

export interface SyncQueueItem {
  id: string;
  type: 'inspection' | 'photo' | 'task_status';
  data: Record<string, unknown>;
  created_at: string;
  status: SyncStatus;
  retries: number;
  last_error?: string;
}

// API types
export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}
