export interface StatusBreakdown {
  detected: number;
  assigned: number;
  inspected: number;
  resolved: number;
}

export interface CategoryBreakdown {
  category: string;
  count: number;
}

export interface DashboardSummary {
  total_buildings: number;
  total_tickets: number;
  open_tickets: number;
  ghost_tickets: number;
  tickets_by_status: StatusBreakdown;
  tickets_by_category: CategoryBreakdown[];
  avg_risk_score: number;
  high_risk_building_count: number;
}

export interface MapBuilding {
  id: string;
  erp_id: string;
  address: string;
  latitude: number | null;
  longitude: number | null;
  risk_score: number;
  open_ticket_count: number;
  ghost_ticket_count: number;
  top_category: string | null;
}

export interface DashboardMapResponse {
  buildings: MapBuilding[];
}

export interface LiabilityCase {
  ticket_id: string;
  building_id: string;
  building_address: string;
  unit_id: string | null;
  description: string;
  status: string;
  is_ghost: boolean;
  human_flagged: boolean;
  has_inspection: boolean;
  has_moisture_reading: boolean;
  has_photos: boolean;
  evidence_completion_pct: number;
  ticket_created_at: string;
}

export interface LiabilityShieldResponse {
  total_cases: number;
  avg_evidence_completion: number;
  cases: LiabilityCase[];
}

export interface VendorCategoryBreakdown {
  category: string;
  count: number;
}

export interface VendorAccountability {
  vendor_id: string;
  vendor_name: string;
  total_tickets: number;
  ghost_count: number;
  ghost_rate_pct: number;
  categories: VendorCategoryBreakdown[];
}

export interface VendorAccountabilityResponse {
  vendors: VendorAccountability[];
}

export interface Vendor {
  id: string;
  name: string;
  contact_email: string | null;
  phone: string | null;
  specializations: string[] | null;
  created_at: string;
  updated_at: string;
}
