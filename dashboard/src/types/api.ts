export interface StatusBreakdown {
  detected: number;
  assigned: number;
  inspected: number;
  work_done: number;
  verified: number;
  resolved: number;
}

export interface CategoryBreakdown {
  category: string;
  count: number;
  ghost_count: number;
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
  last_inspection_date: string | null;
}

export interface RiskTrendPoint {
  month: string;
  new_tickets: number;
  ghost_tickets: number;
  avg_risk: number;
}

export interface RiskTrendResponse {
  trend: RiskTrendPoint[];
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

export interface VendorCategoryBenchmark {
  category: string;
  vendor_ghost_rate_pct: number;
  category_avg_ghost_rate_pct: number;
  vendor_ticket_count: number;
  vendor_ghost_count: number;
}

export interface VendorAccountability {
  vendor_id: string;
  vendor_name: string;
  total_tickets: number;
  ghost_count: number;
  ghost_rate_pct: number;
  estimated_ghost_cost: number | null;
  ghost_rate_trend: 'improving' | 'worsening' | 'stable' | null;
  reliability_index: number | null;
  vendor_health_badge: 'CRITICAL' | 'WARNING' | 'HEALTHY' | null;
  vendor_status: 'active' | 'probation' | 'blocked';
  blocked_categories: string[] | null;
  categories: VendorCategoryBreakdown[];
  category_benchmarks: VendorCategoryBenchmark[] | null;
}

export interface VendorAccountabilityResponse {
  vendors: VendorAccountability[];
  portfolio_avg_ghost_rate: number;
}

export interface VendorGhostUnit {
  unit_id: string;
  floor: number;
  position: number;
  ghost_count: number;
  total_count: number;
  categories: string[];
}

export interface VendorGhostBuilding {
  building_id: string;
  building_address: string;
  floor_count: number;
  units_per_floor: number;
  ghost_units: VendorGhostUnit[];
  total_ghosts: number;
  riser_concentration: boolean;
}

export interface AlternativeVendor {
  vendor_id: string;
  vendor_name: string;
  ghost_rate_pct: number;
  shared_categories: string[];
  total_tickets_in_categories: number;
  estimated_annual_savings: number | null;
  shared_building_count: number;
}

export interface VendorDeepDiveResponse {
  vendor_id: string;
  vendor_name: string;
  total_tickets: number;
  ghost_count: number;
  ghost_rate_pct: number;
  estimated_ghost_cost: number | null;
  avg_recurrence_gap_days: number | null;
  reliability_index: number | null;
  vendor_health_badge: 'CRITICAL' | 'WARNING' | 'HEALTHY' | null;
  vendor_status: 'active' | 'probation' | 'blocked';
  blocked_categories: string[] | null;
  status_reason: string | null;
  status_changed_at: string | null;
  status_changed_by_email: string | null;
  categories: VendorCategoryBreakdown[];
  category_benchmarks: VendorCategoryBenchmark[] | null;
  category_strengths: VendorCategoryBreakdown[];
  ghost_buildings: VendorGhostBuilding[] | null;
  alternative_vendors: AlternativeVendor[];
}

export interface Vendor {
  id: string;
  name: string;
  contact_email: string | null;
  phone: string | null;
  specializations: string[] | null;
  vendor_status: 'active' | 'probation' | 'blocked';
  blocked_categories: string[] | null;
  created_at: string;
  updated_at: string;
}

// --- Ticket Evidence Detail ---

export interface InspectionEvidence {
  id: string;
  inspector_id: string | null;
  inspection_type: 'baseline' | 'verification';
  metadata_: Record<string, unknown> | null;
  photo_urls: string[] | null;
  notes: string | null;
  latitude: number | null;
  longitude: number | null;
  geotag_accuracy: number | null;
  created_at: string;
}

export interface GhostTimelineEntry {
  ticket_id: string;
  description: string;
  category: string;
  status: string;
  ticket_created_at: string;
  vendor_name: string | null;
  has_inspection: boolean;
  inspection_notes: string | null;
  inspection_date: string | null;
  nlp_keywords: string[];
  source_type: 'erp_import' | 'caretaker_log' | 'tenant_report';
  gap_days_from_previous: number | null;
  erp_source_name: string | null;
  photo_urls: string[];
  photo_count: number;
}

export interface VendorInfo {
  id: string;
  name: string;
  contact_email: string | null;
  phone: string | null;
  specializations: string[] | null;
  vendor_status?: 'active' | 'probation' | 'blocked';
  blocked_categories?: string[] | null;
}

// --- Vendor Assignment ---

export interface TicketVendorUpdateRequest {
  vendor_id: string | null;
}

export interface TicketVendorUpdateResponse {
  ticket_id: string;
  vendor_id: string | null;
  vendor_name: string | null;
  warning: string | null;
}

export interface EvidenceReadiness {
  has_inspection: boolean;
  has_moisture_reading: boolean;
  has_photos: boolean;
  has_tenant_statement: boolean;
  completion_pct: number;
  level: string;
}

export interface TicketEvidenceResponse {
  ticket_id: string;
  description: string;
  category: string;
  status: string;
  is_ghost: boolean;
  human_flagged: boolean;
  unit_id: string | null;
  ticket_created_at: string;
  building_id: string;
  building_erp_id: string;
  building_address: string;
  floor_count: number;
  units_per_floor: number;
  building_latitude: number | null;
  building_longitude: number | null;
  risk_score: number;
  ghost_chain_length: number;
  inspections: InspectionEvidence[];
  ghost_timeline: GhostTimelineEntry[];
  evidence_readiness: EvidenceReadiness;
  vendor: VendorInfo | null;
  sla_response_deadline: string | null;
  sla_resolution_deadline: string | null;
  sla_status: 'on_track' | 'at_risk' | 'breached' | null;
}

export interface UnitRiskData {
  unit_id: string;
  floor: number;
  position: number;
  risk_level: string;
  ticket_count: number;
  open_ticket_count: number;
  max_priority: number;
  has_ghost: boolean;
  categories: string[];
}

export interface TicketListItem {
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
  vendor_id: string | null;
  source_id: string | null;
  source_system: string | null;
  ticket_created_at: string;
  created_at: string;
  updated_at: string;
}

export interface TicketListResponse {
  items: TicketListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface BuildingHeatmapResponse {
  building_id: string;
  floor_count: number;
  units_per_floor: number;
  units: UnitRiskData[];
}

// --- Buildings ---

export interface AssignedCaretakerInfo {
  id: string;
  name: string;
}

export interface BuildingListItem {
  id: string;
  erp_id: string;
  address: string;
  risk_score: number;
  latitude: number | null;
  longitude: number | null;
  floor_count: number;
  units_per_floor: number;
  assigned_caretakers: AssignedCaretakerInfo[];
  created_at: string;
  updated_at: string;
}

export interface BuildingListResponse {
  items: BuildingListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

// --- Caretakers (users with caretaker role) ---

export interface CaretakerInfo {
  id: string;
  name: string;
  email: string;
}

export interface CaretakerListResponse {
  caretakers: CaretakerInfo[];
}

// --- Dispatch / Quick Task ---

export interface Inspector {
  id: string;
  name: string;
  phone: string | null;
  email: string | null;
  is_assigned: boolean;
  created_at: string;
  updated_at: string;
}

export interface InspectorListResponse {
  inspectors: Inspector[];
}

export interface DispatchTaskCreate {
  building_id: string;
  assigned_to?: string | null;
  title: string;
  message: string;
  priority: string;
  ticket_ids?: string[] | null;
}

export interface DispatchTaskResponse {
  id: string;
  building_id: string;
  building_address: string;
  assigned_to: string | null;
  inspector_name: string | null;
  title: string;
  message: string;
  priority: string;
  status: string;
  ticket_ids: string[] | null;
  vendor_warnings: string[] | null;
  acknowledged_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface DispatchTaskListResponse {
  tasks: DispatchTaskResponse[];
}

// --- Organization Settings ---

export interface OrganizationInfo {
  id: string;
  name: string;
  slug: string;
  domain: string | null;
  auth0_org_id: string | null;
  sso_enabled: boolean;
  tenant_status: string;
  created_at: string;
  updated_at: string;
}

export interface OrganizationUpdateRequest {
  name?: string;
  domain?: string;
}

export interface ScimTokenInfo {
  id: string;
  description: string | null;
  is_active: boolean;
  expires_at: string | null;
  created_at: string;
  last_used_at: string | null;
}

export interface ScimTokenListResponse {
  tokens: ScimTokenInfo[];
}

export interface ScimTokenCreateRequest {
  description?: string;
  expires_in_days?: number;
}

export interface ScimTokenCreateResponse {
  id: string;
  token: string;
  description: string | null;
  expires_at: string | null;
  created_at: string;
}

// --- User Profile ---

export interface MeResponse {
  user_id: string;
  email: string;
  name: string | null;
  role: string;
  org_id: string;
  org_name: string;
  inspector_id: string | null;
  tenant_status: string;
  is_platform_user: boolean;
}

// --- Role Mappings ---

export interface RoleMapping {
  id: string;
  org_id: string;
  external_group: string;
  role: string;
  version: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface RoleMappingListResponse {
  mappings: RoleMapping[];
}

export interface RoleMappingCreateRequest {
  external_group: string;
  role: string;
}

export interface RoleMappingUpdateRequest {
  role: string;
  version: number;
}

// --- SSO Wizard ---

export type IdpType = 'okta' | 'google_workspace' | 'azure_ad' | 'saml_generic';

export interface DomainCheckRequest {
  domain: string;
}

export interface DomainCheckResponse {
  available: boolean;
  current_org_domain: string | null;
  message: string;
}

export interface DomainClaimRequest {
  domain: string;
}

export interface DomainClaimResponse {
  available: boolean;
  auth0_org_id: string | null;
  wizard_step: string | null;
  message: string;
}

export interface ConnectionConfigRequest {
  idp_type: IdpType;
  okta_domain?: string;
  client_id?: string;
  client_secret?: string;
  google_hd?: string;
  metadata_url?: string;
  sign_in_url?: string;
  signing_cert?: string;
}

export interface ConnectionConfigResponse {
  connection_id: string;
  idp_type: string;
  status: string;
  wizard_step: string;
}

export interface TestConnectionResponse {
  status: 'success' | 'failed' | 'not_available';
  message: string;
  tested_at: string | null;
}

export interface SsoWizardStatus {
  wizard_step: string | null;
  idp_type: string | null;
  connection_id: string | null;
  domain_verified: boolean;
  configured_at: string | null;
  tested_at: string | null;
  test_result: string | null;
  domain: string | null;
  auth0_org_id: string | null;
  sso_enabled: boolean;
}

export interface SsoActivateResponse {
  wizard_step: string;
  message: string;
}

export interface SsoResetResponse {
  message: string;
  wizard_step: string | null;
}

// --- Platform Admin ---

export interface OrgListItem {
  id: string;
  name: string;
  slug: string;
  domain: string | null;
  tenant_status: string;
  is_platform: boolean;
  sso_enabled: boolean;
  user_count: number;
  building_count: number;
  created_at: string;
  updated_at: string;
}

export interface OrgListResponse {
  items: OrgListItem[];
  total: number;
}

export interface OrgCreateRequest {
  name: string;
  slug: string;
  domain?: string;
}

export interface OrgUpdateRequest {
  name?: string;
  domain?: string;
  tenant_status?: string;
}

// --- Vendor Governance ---

export interface VendorGovernanceSettings {
  warning_ghost_rate: number;
  probation_ghost_rate: number;
  block_ghost_rate: number;
  min_tickets_for_action: number;
  high_liability_multiplier: number;
}

export interface VendorGovernanceUpdateRequest {
  warning_ghost_rate?: number;
  probation_ghost_rate?: number;
  block_ghost_rate?: number;
  min_tickets_for_action?: number;
  high_liability_multiplier?: number;
}

export interface VendorStatusUpdateRequest {
  status: 'active' | 'probation' | 'blocked';
  reason?: string;
  blocked_categories?: string[];
}

export interface VendorStatusResponse {
  vendor_id: string;
  vendor_name: string;
  vendor_status: string;
  blocked_categories: string[] | null;
  status_reason: string | null;
  status_changed_at: string | null;
  status_changed_by_email: string | null;
}

export interface SentinelAlert {
  vendor_id: string;
  vendor_name: string;
  current_status: string;
  recommended_action: 'warning' | 'probation' | 'block';
  ghost_rate_pct: number;
  threshold_breached: number;
  categories_at_risk: string[];
  total_tickets: number;
  is_high_liability: boolean;
}

export interface SentinelResponse {
  alerts: SentinelAlert[];
  thresholds: VendorGovernanceSettings;
}

// --- Webhooks ---

export interface WebhookConfig {
  url: string;
  secret: string;
  enabled: boolean;
}

export interface WebhookSettings {
  vendor_status_changed?: WebhookConfig;
  sentinel_alerts?: WebhookConfig;
}

// --- Vendor Appeals ---

export interface VendorAppealCreateRequest {
  reason: string;
}

export interface VendorAppealReviewRequest {
  decision: 'approved' | 'rejected';
  notes?: string;
}

export interface VendorAppealResponse {
  id: string;
  vendor_id: string;
  appeal_reason: string;
  status: 'pending' | 'approved' | 'rejected';
  reviewer_email: string | null;
  reviewer_notes: string | null;
  reviewed_at: string | null;
  created_at: string;
}

// --- Phase 3: Notification Center ---

export interface NotificationItem {
  id: string;
  type: string;
  title: string;
  body: string | null;
  data: Record<string, unknown> | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  page: number;
  page_size: number;
  unread_count: number;
}

export interface UnreadCountResponse {
  unread_count: number;
}

// --- Phase 3: SLA Tracking ---

export interface SlaCategoryStats {
  category: string;
  total: number;
  on_track: number;
  at_risk: number;
  breached: number;
}

export interface SlaOverviewResponse {
  compliance_pct: number;
  total_tracked: number;
  on_track_count: number;
  at_risk_count: number;
  breached_count: number;
  by_category: SlaCategoryStats[];
}

export interface SlaSettings {
  [category: string]: { response_hours: number; resolution_days: number };
}

// --- Phase 3: Bulk Operations ---

export interface BulkStatusUpdateRequest {
  ticket_ids: string[];
  status: string;
}

export interface BulkStatusUpdateResponse {
  updated_count: number;
  errors: string[];
}

export interface BulkVendorUpdateRequest {
  ticket_ids: string[];
  vendor_id: string | null;
}

export interface BulkVendorUpdateResponse {
  updated_count: number;
  errors: string[];
  warnings: string[];
}

// --- Phase 3: Risk Prediction ---

export interface RiskPredictionBuilding {
  building_id: string;
  address: string | null;
  erp_id: string | null;
  current_risk: number;
  predicted_risk: number;
  trajectory: 'rising' | 'stable' | 'declining';
  confidence: number;
  contributing_factors: string[];
}

export interface RiskPredictionResponse {
  buildings: RiskPredictionBuilding[];
  portfolio_avg_predicted_risk: number;
  buildings_rising: number;
  buildings_declining: number;
}

// --- Phase 3: Digest Settings ---

export interface DigestSettings {
  frequency: 'weekly' | 'monthly' | 'disabled';
  day_of_week: number;
  recipients: string[];
  last_sent_at: string | null;
}

// --- Phase 3: Compliance / Auditor Dashboard ---

export interface EvidenceByCategoryItem {
  category: string;
  total_tickets: number;
  with_inspection: number;
  completion_pct: number;
}

export interface VendorGovernanceSummaryStats {
  active: number;
  warning: number;
  probation: number;
  blocked: number;
}

export interface ComplianceOverviewResponse {
  evidence_completion_avg: number;
  evidence_by_category: EvidenceByCategoryItem[];
  sla_compliance_pct: number;
  sla_by_category: SlaCategoryStats[];
  vendor_governance_summary: VendorGovernanceSummaryStats;
  total_buildings: number;
  total_tickets: number;
  total_inspections: number;
  weighted_evidence_avg: number;
  critical_gap_count: number;
  high_liability_gap_count: number;
  buildings_below_threshold: number;
}

export interface AuditActivityEntry {
  id: string;
  ticket_id: string;
  ticket_description: string | null;
  building_address: string | null;
  user_email: string | null;
  action: string;
  action_category: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditActivityResponse {
  entries: AuditActivityEntry[];
  total: number;
  page: number;
  page_size: number;
}

export interface EvidenceGapItem {
  ticket_id: string;
  building_address: string | null;
  category: string;
  missing_items: string[];
  weighted_score: number;
  criticality: string;
  is_ghost: boolean;
}

export interface ComplianceGapsResponse {
  gaps: EvidenceGapItem[];
  total: number;
  critical_count: number;
  high_count: number;
  avg_weighted_score: number;
}

// --- Warranty Certificates ---

export interface WarrantyCertificate {
  id: string;
  building_id: string;
  building_address: string | null;
  certificate_number: string;
  status: 'active' | 'expired' | 'revoked';
  issued_at: string;
  expires_at: string;
  evidence_hash: string;
  evidence_snapshot?: Record<string, unknown> | null;
}

export interface WarrantyListResponse {
  certificates: WarrantyCertificate[];
  total: number;
}

export interface WarrantyEligibilityCheck {
  name: string;
  passed: boolean;
  detail: string;
}

export interface WarrantyEligibilityResponse {
  eligible: boolean;
  checks: WarrantyEligibilityCheck[];
  building_id: string;
  building_address: string | null;
}

// --- Truth Handover: Delta View ---

export interface DeltaPhase {
  moisture_readings: Record<string, unknown> | null;
  photo_urls: string[];
  inspector_id: string | null;
  inspector_name: string | null;
  created_at: string | null;
}

export interface DeltaResult {
  moisture_change_pct: number | null;
  verdict: 'success' | 'critical' | 'improved' | 'no_data';
  meets_threshold: boolean;
}

export interface DeltaViewResponse {
  ticket_id: string;
  category: string;
  pre_fix: DeltaPhase;
  post_fix: DeltaPhase;
  delta: DeltaResult;
}

// --- Risk Command Center ---

export interface RiskCommandCase {
  ticket_id: string;
  building_id: string;
  building_address: string;
  unit_id: string | null;
  description: string;
  category: string;
  liability_vector: string;
  liability_threat: string;
  status: string;
  is_ghost: boolean;
  human_flagged: boolean;
  evidence_status: Record<string, boolean>;
  evidence_completion_pct: number;
  criticality: 'critical' | 'high' | 'medium' | 'low';
  missing_items: string[];
  riser_id: string | null;
  ghost_chain_length: number;
  vendor_name: string | null;
  ticket_created_at: string;
}

export interface VectorSummary {
  vector: string;
  label: string;
  total_cases: number;
  critical_count: number;
  avg_completion: number;
  categories: string[];
}

export interface RiskCommandResponse {
  total_cases: number;
  avg_evidence_completion: number;
  global_shield_score: number;
  critical_gap_count: number;
  vectors: VectorSummary[];
  cases: RiskCommandCase[];
  total_pages: number;
  page: number;
  page_size: number;
}

export interface RiskHeatmapUnit {
  unit_id: string;
  floor: number;
  position: number;
  risk_level: string;
  ticket_count: number;
  open_ticket_count: number;
  has_ghost: boolean;
  categories: string[];
  liability_stack_score: number;
  category_breakdown: Array<{
    category: string;
    ticket_count: number;
    has_ghost: boolean;
    evidence_pct: number;
  }>;
}

export interface RiserSummary {
  riser_id: string;
  position: number;
  avg_risk_score: number;
  total_open_tickets: number;
  ghost_rate: number;
  has_causal_chain: boolean;
  categories: string[];
}

export interface RiskHeatmapResponse {
  building_id: string;
  address: string;
  floor_count: number;
  units_per_floor: number;
  units: RiskHeatmapUnit[];
  risers: RiserSummary[];
}

// --- ERP CSV Import ---

export interface FuzzyMatchItem {
  source_column: string;
  canonical_field: string;
  confidence: number;
  matched_reference: string;
}

export interface AnalyzeResponse {
  erp_system: string;
  headers: string[];
  auto_mapped: FuzzyMatchItem[];
  needs_confirmation: FuzzyMatchItem[];
  unmatched: string[];
}

export interface ConfirmMappingRequest {
  erp_system_hint: string | null;
  mappings: { source_column: string; canonical_field: string }[];
}

export interface CustomMappingResponse {
  id: string;
  org_id: string;
  erp_system_hint: string | null;
  source_column: string;
  canonical_field: string;
  confidence: number;
  confirmed_by: string | null;
  created_at: string;
}

export interface CSVIngestResponse {
  success: boolean;
  total_rows: number;
  valid_rows: number;
  new_tickets: number;
  duplicate_tickets: number;
  ghost_tickets: number;
  new_buildings: number;
  new_vendors: number;
  erp_system: string;
  errors: string[];
}

// --- Master Data (Stammdaten) ---

export interface UnitMasterRecord {
  id: string;
  building_erp_id: string;
  unit_id: string;
  street_address: string | null;
  city: string | null;
  zip_code: string | null;
  full_address: string | null;
  tenant_id: string | null;
  tenant_name: string | null;
  tenant_email: string | null;
  tenant_phone: string | null;
}

export interface UnitMasterListResponse {
  items: UnitMasterRecord[];
  total: number;
  page: number;
  page_size: number;
}

export interface BuildingErpAliasRecord {
  id: string;
  building_id: string;
  erp_id: string;
  erp_system: string | null;
  created_at: string | null;
}

export interface PortfolioBuildingRecord {
  building_id: string;
  erp_id: string;
  address: string;
  unit_count: number;
  units_with_tenant: number;
  has_master_data: boolean;
  erp_aliases: BuildingErpAliasRecord[];
}

export interface AliasListResponse {
  aliases: BuildingErpAliasRecord[];
}

export interface CreateAliasRequest {
  building_id: string;
  erp_id: string;
  erp_system?: string | null;
}

export interface MergeBuildingsRequest {
  canonical_building_id: string;
  duplicate_building_id: string;
}

export interface MergeBuildingsResponse {
  success: boolean;
  tickets_moved: number;
  aliases_moved: number;
  units_moved: number;
}

export interface SyncPortfolioResponse {
  success: boolean;
  buildings_synced: number;
  units_created: number;
}

export interface PortfolioListResponse {
  items: PortfolioBuildingRecord[];
  total: number;
  page: number;
  page_size: number;
}

export interface MasterDataUploadResponse {
  success: boolean;
  total_rows: number;
  created: number;
  updated: number;
  errors: string[];
  buildings_created: number;
  buildings_enriched: number;
}

export interface MasterDataAnalyzeResponse {
  headers: string[];
  auto_mapped: FuzzyMatchItem[];
  needs_confirmation: FuzzyMatchItem[];
  unmatched: string[];
}

export interface MasterDataConfirmMappingRequest {
  erp_system_hint: string | null;
  mappings: { source_column: string; canonical_field: string }[];
}

// --- Data Health Score ---

export interface BuildingHealthItem {
  building_id: string;
  building_address: string;
  erp_id: string;
  overall_score: number;
  shield_level: 'active' | 'pending' | 'inactive';
  metadata_score: number;
  master_data_score: number;
  evidence_score: number;
  operational_score: number;
  action_items: string[];
  unit_count: number;
  units_with_master_data: number;
}

export interface DataHealthResponse {
  portfolio_score: number;
  portfolio_level: string;
  buildings: BuildingHealthItem[];
  total_buildings: number;
  active_count: number;
  pending_count: number;
  inactive_count: number;
}

// --- User Sync ---

export interface UserSyncResponse {
  created: number;
  updated: number;
  deactivated: number;
  reactivated: number;
  skipped: number;
  errors: number;
}

export interface OrgUserItem {
  id: string;
  email: string;
  name: string | null;
  role: string;
  is_active: boolean;
  last_login_at: string | null;
}

export interface OrgUsersResponse {
  users: OrgUserItem[];
}

// --- Onboarding Status ---

export interface OnboardingStatusResponse {
  has_buildings: boolean;
  has_master_data: boolean;
  has_inspections: boolean;
  building_count: number;
  unit_count: number;
  tenant_count: number;
  data_health_score: number;
}

