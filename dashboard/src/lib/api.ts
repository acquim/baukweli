import type {
  DashboardSummary,
  DashboardMapResponse,
  LiabilityShieldResponse,
  RiskTrendResponse,
  VendorAccountabilityResponse,
  VendorDeepDiveResponse,
  TicketEvidenceResponse,
  BuildingHeatmapResponse,
  BuildingListResponse,
  CaretakerListResponse,
  InspectorListResponse,
  DispatchTaskCreate,
  DispatchTaskResponse,
  TicketListResponse,
  MeResponse,
  OrganizationInfo,
  OrganizationUpdateRequest,
  ScimTokenListResponse,
  ScimTokenCreateRequest,
  ScimTokenCreateResponse,
  RoleMappingListResponse,
  RoleMappingCreateRequest,
  RoleMappingUpdateRequest,
  RoleMapping,
  SsoWizardStatus,
  DomainCheckRequest,
  DomainCheckResponse,
  DomainClaimRequest,
  DomainClaimResponse,
  ConnectionConfigRequest,
  ConnectionConfigResponse,
  TestConnectionResponse,
  SsoActivateResponse,
  SsoResetResponse,
  OrgListResponse,
  OrgCreateRequest,
  OrgListItem,
  VendorGovernanceSettings,
  VendorGovernanceUpdateRequest,
  VendorStatusUpdateRequest,
  VendorStatusResponse,
  SentinelResponse,
  TicketVendorUpdateResponse,
  Vendor,
  WebhookSettings,
  VendorAppealResponse,
  VendorAppealCreateRequest,
  VendorAppealReviewRequest,
  NotificationListResponse,
  UnreadCountResponse,
  SlaOverviewResponse,
  SlaSettings,
  BulkStatusUpdateRequest,
  BulkStatusUpdateResponse,
  BulkVendorUpdateRequest,
  BulkVendorUpdateResponse,
  RiskPredictionResponse,
  DigestSettings,
  ComplianceOverviewResponse,
  AuditActivityResponse,
  ComplianceGapsResponse,
  WarrantyListResponse,
  WarrantyEligibilityResponse,
  WarrantyCertificate,
  RiskCommandResponse,
  RiskHeatmapResponse,
  AnalyzeResponse,
  ConfirmMappingRequest,
  CustomMappingResponse,
  CSVIngestResponse,
  UnitMasterListResponse,
  PortfolioListResponse,
  MasterDataUploadResponse,
  MasterDataAnalyzeResponse,
  MasterDataConfirmMappingRequest,
  UserSyncResponse,
  OrgUsersResponse,
  AliasListResponse,
  CreateAliasRequest,
  BuildingErpAliasRecord,
  MergeBuildingsRequest,
  MergeBuildingsResponse,
  SyncPortfolioResponse,
  DataHealthResponse,
  OnboardingStatusResponse,
} from '@/types/api';

const BASE_URL = '/api/v1';
const DASH = `${BASE_URL}/dashboard`;

function withScope(url: string, scopeOrgId?: string | null): string {
  if (!scopeOrgId) return url;
  const sep = url.includes('?') ? '&' : '?';
  return `${url}${sep}scope_org_id=${scopeOrgId}`;
}

let tokenGetter: (() => Promise<string>) | null = null;

export function setTokenGetter(getter: () => Promise<string>) {
  tokenGetter = getter;
}

async function getAuthHeaders(): Promise<Record<string, string>> {
  if (!tokenGetter) return {};
  try {
    const token = await tokenGetter();
    return { Authorization: `Bearer ${token}` };
  } catch {
    return {};
  }
}

async function fetchJSON<T>(url: string, init?: RequestInit): Promise<T> {
  const authHeaders = await getAuthHeaders();
  const res = await fetch(url, {
    ...init,
    headers: {
      ...authHeaders,
      ...init?.headers,
    },
  });
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getMe: () => fetchJSON<MeResponse>(`${BASE_URL}/auth/me`),
  getSummary: (scopeOrgId?: string | null) =>
    fetchJSON<DashboardSummary>(withScope(`${DASH}/summary`, scopeOrgId)),
  getMap: (scopeOrgId?: string | null) =>
    fetchJSON<DashboardMapResponse>(withScope(`${DASH}/map`, scopeOrgId)),
  getLiabilityShield: (vendorId?: string, buildingId?: string, scopeOrgId?: string | null) => {
    const params = new URLSearchParams();
    if (vendorId) params.set('vendor_id', vendorId);
    if (buildingId) params.set('building_id', buildingId);
    const qs = params.toString();
    const url = qs ? `${DASH}/liability-shield?${qs}` : `${DASH}/liability-shield`;
    return fetchJSON<LiabilityShieldResponse>(withScope(url, scopeOrgId));
  },
  getVendorAccountability: (scopeOrgId?: string | null) =>
    fetchJSON<VendorAccountabilityResponse>(withScope(`${DASH}/vendor-accountability`, scopeOrgId)),
  getVendorDeepDive: (vendorId: string, scopeOrgId?: string | null) =>
    fetchJSON<VendorDeepDiveResponse>(withScope(`${DASH}/vendors/${vendorId}/deep-dive`, scopeOrgId)),
  generateVendorReport: async (vendorId: string, scopeOrgId?: string | null): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${DASH}/vendors/${vendorId}/report`, scopeOrgId), {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },
  getRiskTrend: (scopeOrgId?: string | null) =>
    fetchJSON<RiskTrendResponse>(withScope(`${DASH}/risk-trend`, scopeOrgId)),
  getTicketEvidence: (ticketId: string, scopeOrgId?: string | null) =>
    fetchJSON<TicketEvidenceResponse>(withScope(`${DASH}/tickets/${ticketId}/evidence`, scopeOrgId)),
  getBuildingHeatmap: (buildingId: string, scopeOrgId?: string | null) =>
    fetchJSON<BuildingHeatmapResponse>(withScope(`${BASE_URL}/buildings/${buildingId}/heatmap`, scopeOrgId)),
  updateTicketStatus: async (ticketId: string, status: string) => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/tickets/${ticketId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json();
  },
  getTicketAuditLog: (ticketId: string, scopeOrgId?: string | null) =>
    fetchJSON<{ entries: Array<{ id: string; action: string; user_email: string; details: Record<string, unknown> | null; created_at: string }> }>(withScope(`${DASH}/tickets/${ticketId}/audit-log`, scopeOrgId)),
  generateTicketReport: async (ticketId: string, scopeOrgId?: string | null): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${DASH}/tickets/${ticketId}/report`, scopeOrgId), {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },
  getTickets: (params: {
    building_id?: string;
    unit_id?: string;
    category?: string;
    status?: string;
    source_system?: string;
    search?: string;
    page?: number;
    page_size?: number;
    scopeOrgId?: string | null;
  }) => {
    const { scopeOrgId: scope, ...rest } = params;
    const urlParams = new URLSearchParams();
    for (const [key, val] of Object.entries(rest)) {
      if (val !== undefined) urlParams.set(key, String(val));
    }
    return fetchJSON<TicketListResponse>(withScope(`${BASE_URL}/tickets?${urlParams.toString()}`, scope));
  },
  getBuildings: (scopeOrgId?: string | null) =>
    fetchJSON<BuildingListResponse>(withScope(`${BASE_URL}/buildings`, scopeOrgId)),
  getCaretakers: (scopeOrgId?: string | null) =>
    fetchJSON<CaretakerListResponse>(withScope(`${BASE_URL}/dispatch/caretakers`, scopeOrgId)),
  getBuildingCaretakers: (buildingId: string, scopeOrgId?: string | null) =>
    fetchJSON<CaretakerListResponse>(withScope(`${BASE_URL}/dispatch/buildings/${buildingId}/caretakers`, scopeOrgId)),
  setBuildingCaretakers: async (buildingId: string, userIds: string[]): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/dispatch/buildings/${buildingId}/caretakers`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify({ user_ids: userIds }),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  },
  getInspectors: (buildingId?: string) => {
    const qs = buildingId ? `?building_id=${buildingId}` : '';
    return fetchJSON<InspectorListResponse>(`${BASE_URL}/dispatch/inspectors${qs}`);
  },
  createDispatchTask: async (payload: DispatchTaskCreate): Promise<DispatchTaskResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/dispatch/tasks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<DispatchTaskResponse>;
  },

  // Organization settings
  getOrganization: (scopeOrgId?: string | null) =>
    fetchJSON<OrganizationInfo>(withScope(`${BASE_URL}/organization`, scopeOrgId)),
  updateOrganization: async (data: OrganizationUpdateRequest): Promise<OrganizationInfo> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<OrganizationInfo>;
  },

  // User sync + user list
  syncUsers: async (scopeOrgId?: string | null): Promise<UserSyncResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${BASE_URL}/organization/sync-users`, scopeOrgId), {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<UserSyncResponse>;
  },
  getOrgUsers: (scopeOrgId?: string | null) =>
    fetchJSON<OrgUsersResponse>(withScope(`${BASE_URL}/organization/users`, scopeOrgId)),

  // SCIM token management
  getScimTokens: (scopeOrgId?: string | null) =>
    fetchJSON<ScimTokenListResponse>(withScope(`${BASE_URL}/scim-admin/tokens`, scopeOrgId)),
  createScimToken: async (data: ScimTokenCreateRequest): Promise<ScimTokenCreateResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/scim-admin/tokens`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<ScimTokenCreateResponse>;
  },
  revokeScimToken: async (id: string): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/scim-admin/tokens/${id}`, {
      method: 'DELETE',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  },

  // Role mappings
  getRoleMappings: (scopeOrgId?: string | null) =>
    fetchJSON<RoleMappingListResponse>(withScope(`${BASE_URL}/role-mappings`, scopeOrgId)),
  createRoleMapping: async (data: RoleMappingCreateRequest): Promise<RoleMapping> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/role-mappings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<RoleMapping>;
  },
  updateRoleMapping: async (id: string, data: RoleMappingUpdateRequest): Promise<RoleMapping> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/role-mappings/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<RoleMapping>;
  },
  deleteRoleMapping: async (id: string): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/role-mappings/${id}`, {
      method: 'DELETE',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  },

  // SSO Wizard
  getSsoStatus: () => fetchJSON<SsoWizardStatus>(`${BASE_URL}/organization/sso/status`),
  checkDomain: async (data: DomainCheckRequest): Promise<DomainCheckResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sso/check-domain`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<DomainCheckResponse>;
  },
  claimDomain: async (data: DomainClaimRequest): Promise<DomainClaimResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sso/claim-domain`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<DomainClaimResponse>;
  },
  configureConnection: async (data: ConnectionConfigRequest): Promise<ConnectionConfigResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sso/connection`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<ConnectionConfigResponse>;
  },
  testSsoConnection: async (): Promise<TestConnectionResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sso/test`, {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<TestConnectionResponse>;
  },
  activateSso: async (): Promise<SsoActivateResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sso/activate`, {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<SsoActivateResponse>;
  },
  resetSso: async (): Promise<SsoResetResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sso`, {
      method: 'DELETE',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<SsoResetResponse>;
  },

  // Vendor governance
  getVendorGovernance: (scopeOrgId?: string | null) =>
    fetchJSON<VendorGovernanceSettings>(withScope(`${BASE_URL}/organization/vendor-governance`, scopeOrgId)),
  updateVendorGovernance: async (data: VendorGovernanceUpdateRequest, scopeOrgId?: string | null): Promise<VendorGovernanceSettings> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${BASE_URL}/organization/vendor-governance`, scopeOrgId), {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<VendorGovernanceSettings>;
  },
  updateVendorStatus: async (vendorId: string, data: VendorStatusUpdateRequest, scopeOrgId?: string | null): Promise<VendorStatusResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${DASH}/vendors/${vendorId}/status`, scopeOrgId), {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<VendorStatusResponse>;
  },
  getVendorSentinel: (scopeOrgId?: string | null) =>
    fetchJSON<SentinelResponse>(withScope(`${DASH}/vendor-sentinel`, scopeOrgId)),

  // Vendor assignment
  updateTicketVendor: async (ticketId: string, vendorId: string | null): Promise<TicketVendorUpdateResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/tickets/${ticketId}/vendor`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify({ vendor_id: vendorId }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<TicketVendorUpdateResponse>;
  },
  getVendors: (scopeOrgId?: string | null) =>
    fetchJSON<{ vendors: Vendor[] }>(withScope(`${DASH}/vendors`, scopeOrgId)),

  // Webhooks
  getWebhooks: (scopeOrgId?: string | null) =>
    fetchJSON<WebhookSettings>(withScope(`${BASE_URL}/organization/webhooks`, scopeOrgId)),
  updateWebhooks: async (data: Partial<WebhookSettings>): Promise<WebhookSettings> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/webhooks`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<WebhookSettings>;
  },
  testWebhook: async (event: string): Promise<{ success: boolean; message: string }> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/webhooks/test`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify({ event }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<{ success: boolean; message: string }>;
  },

  // Vendor appeals
  createVendorAppeal: async (vendorId: string, data: VendorAppealCreateRequest): Promise<VendorAppealResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${DASH}/vendors/${vendorId}/appeals`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<VendorAppealResponse>;
  },
  getVendorAppeals: (vendorId: string, scopeOrgId?: string | null) =>
    fetchJSON<{ appeals: VendorAppealResponse[] }>(withScope(`${DASH}/vendors/${vendorId}/appeals`, scopeOrgId)),
  reviewVendorAppeal: async (appealId: string, data: VendorAppealReviewRequest): Promise<VendorAppealResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${DASH}/vendors/appeals/${appealId}/review`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<VendorAppealResponse>;
  },

  // Notification center
  getNotifications: (params?: { page?: number; page_size?: number; type?: string; is_read?: boolean }) => {
    const urlParams = new URLSearchParams();
    if (params?.page !== undefined) urlParams.set('page', String(params.page));
    if (params?.page_size !== undefined) urlParams.set('page_size', String(params.page_size));
    if (params?.type) urlParams.set('type', params.type);
    if (params?.is_read !== undefined) urlParams.set('is_read', String(params.is_read));
    const qs = urlParams.toString();
    return fetchJSON<NotificationListResponse>(qs ? `${BASE_URL}/notification-center?${qs}` : `${BASE_URL}/notification-center`);
  },
  markNotificationRead: async (id: string): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/notification-center/${id}/read`, {
      method: 'PATCH',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  },
  markAllNotificationsRead: async (): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/notification-center/read-all`, {
      method: 'PATCH',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  },
  getUnreadCount: () =>
    fetchJSON<UnreadCountResponse>(`${BASE_URL}/notification-center/unread-count`),

  // SLA tracking
  getSlaOverview: (scopeOrgId?: string | null) =>
    fetchJSON<SlaOverviewResponse>(withScope(`${DASH}/sla-overview`, scopeOrgId)),
  getSlaSettings: (scopeOrgId?: string | null) =>
    fetchJSON<SlaSettings>(withScope(`${BASE_URL}/organization/sla-settings`, scopeOrgId)),
  updateSlaSettings: async (data: Partial<SlaSettings>): Promise<SlaSettings> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/sla-settings`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<SlaSettings>;
  },

  // Bulk operations
  bulkUpdateTicketStatus: async (data: BulkStatusUpdateRequest): Promise<BulkStatusUpdateResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/tickets/bulk/status`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<BulkStatusUpdateResponse>;
  },
  bulkUpdateTicketVendor: async (data: BulkVendorUpdateRequest): Promise<BulkVendorUpdateResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/tickets/bulk/vendor`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<BulkVendorUpdateResponse>;
  },
  exportTickets: async (params?: Record<string, string>): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const urlParams = new URLSearchParams(params);
    const qs = urlParams.toString();
    const res = await fetch(qs ? `${BASE_URL}/tickets/export?${qs}` : `${BASE_URL}/tickets/export`, {
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },

  // Risk prediction
  getRiskPrediction: (scopeOrgId?: string | null) =>
    fetchJSON<RiskPredictionResponse>(withScope(`${DASH}/risk-prediction`, scopeOrgId)),

  // Digest settings
  getDigestSettings: (scopeOrgId?: string | null) =>
    fetchJSON<DigestSettings>(withScope(`${BASE_URL}/organization/digest-settings`, scopeOrgId)),
  updateDigestSettings: async (data: Partial<DigestSettings>): Promise<DigestSettings> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/digest-settings`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<DigestSettings>;
  },
  previewDigest: async (): Promise<string> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/organization/digest-preview`, {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    const data = await res.json();
    return data.html;
  },

  // Compliance / Auditor dashboard
  getComplianceOverview: (scopeOrgId?: string | null) =>
    fetchJSON<ComplianceOverviewResponse>(withScope(`${DASH}/compliance-overview`, scopeOrgId)),
  getAuditActivity: (params?: { page?: number; page_size?: number; action_category?: string; scopeOrgId?: string | null }) => {
    const urlParams = new URLSearchParams();
    if (params?.page !== undefined) urlParams.set('page', String(params.page));
    if (params?.page_size !== undefined) urlParams.set('page_size', String(params.page_size));
    if (params?.action_category) urlParams.set('action_category', params.action_category);
    const qs = urlParams.toString();
    const url = qs ? `${DASH}/audit-activity?${qs}` : `${DASH}/audit-activity`;
    return fetchJSON<AuditActivityResponse>(withScope(url, params?.scopeOrgId));
  },
  getComplianceGaps: (params?: { category?: string; criticality?: string; page?: number; page_size?: number; scopeOrgId?: string | null }) => {
    const urlParams = new URLSearchParams();
    if (params?.category) urlParams.set('category', params.category);
    if (params?.criticality) urlParams.set('criticality', params.criticality);
    if (params?.page !== undefined) urlParams.set('page', String(params.page));
    if (params?.page_size !== undefined) urlParams.set('page_size', String(params.page_size));
    const qs = urlParams.toString();
    const url = qs ? `${DASH}/compliance-gaps?${qs}` : `${DASH}/compliance-gaps`;
    return fetchJSON<ComplianceGapsResponse>(withScope(url, params?.scopeOrgId));
  },
  exportCompliancePdf: async (scopeOrgId?: string | null): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${DASH}/compliance-report`, scopeOrgId), {
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },
  exportCompliance: async (scopeOrgId?: string | null): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${DASH}/compliance-export`, scopeOrgId), {
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },
  exportVendorAccountability: async (scopeOrgId?: string | null): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(withScope(`${DASH}/vendor-accountability/export`, scopeOrgId), {
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },

  // Platform admin
  listOrganizations: (search?: string, status?: string) => {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (status) params.set('tenant_status', status);
    const qs = params.toString();
    return fetchJSON<OrgListResponse>(qs ? `${BASE_URL}/admin/organizations?${qs}` : `${BASE_URL}/admin/organizations`);
  },
  createOrganization: async (data: OrgCreateRequest): Promise<OrgListItem> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/admin/organizations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<OrgListItem>;
  },
  suspendOrganization: async (orgId: string): Promise<OrgListItem> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/admin/organizations/${orgId}/suspend`, {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<OrgListItem>;
  },
  activateOrganization: async (orgId: string): Promise<OrgListItem> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/admin/organizations/${orgId}/activate`, {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<OrgListItem>;
  },

  // --- Warranty Certificates ---

  getWarrantyCertificates: (params?: { status?: string; page?: number; page_size?: number; scopeOrgId?: string | null }): Promise<WarrantyListResponse> => {
    const qp = new URLSearchParams();
    if (params?.status) qp.set('status', params.status);
    if (params?.page) qp.set('page', String(params.page));
    if (params?.page_size) qp.set('page_size', String(params.page_size));
    const qs = qp.toString();
    return fetchJSON<WarrantyListResponse>(withScope(`${DASH}/warranty-certificates${qs ? `?${qs}` : ''}`, params?.scopeOrgId));
  },
  getBuildingWarrantyEligibility: (buildingId: string, scopeOrgId?: string | null): Promise<WarrantyEligibilityResponse> => {
    return fetchJSON<WarrantyEligibilityResponse>(withScope(`${DASH}/buildings/${buildingId}/warranty/eligibility`, scopeOrgId));
  },
  issueBuildingWarranty: async (buildingId: string, scopeOrgId?: string | null): Promise<WarrantyCertificate> => {
    const authHeaders = await getAuthHeaders();
    const url = withScope(`${DASH}/buildings/${buildingId}/warranty/issue`, scopeOrgId);
    const res = await fetch(url, { method: 'POST', headers: { ...authHeaders } });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<WarrantyCertificate>;
  },
  revokeCertificate: async (certId: string, reason: string, scopeOrgId?: string | null): Promise<WarrantyCertificate> => {
    const authHeaders = await getAuthHeaders();
    const url = withScope(`${DASH}/warranty-certificates/${certId}/revoke`, scopeOrgId);
    const res = await fetch(url, {
      method: 'POST',
      headers: { ...authHeaders, 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<WarrantyCertificate>;
  },
  downloadWarrantyPdf: async (buildingId: string, scopeOrgId?: string | null): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const url = withScope(`${DASH}/buildings/${buildingId}/warranty/pdf`, scopeOrgId);
    const res = await fetch(url, { headers: { ...authHeaders } });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.blob();
  },

  // Risk Command Center
  getRiskCommand: (params?: {
    vector?: string;
    category?: string;
    criticality?: string;
    strategic_filter?: string;
    building_id?: string;
    vendor_id?: string;
    page?: number;
    page_size?: number;
    sort_by?: string;
    sort_desc?: boolean;
    scopeOrgId?: string | null;
  }) => {
    const urlParams = new URLSearchParams();
    if (params?.vector) urlParams.set('vector', params.vector);
    if (params?.category) urlParams.set('category', params.category);
    if (params?.criticality) urlParams.set('criticality', params.criticality);
    if (params?.strategic_filter) urlParams.set('strategic_filter', params.strategic_filter);
    if (params?.building_id) urlParams.set('building_id', params.building_id);
    if (params?.vendor_id) urlParams.set('vendor_id', params.vendor_id);
    if (params?.page !== undefined) urlParams.set('page', String(params.page));
    if (params?.page_size !== undefined) urlParams.set('page_size', String(params.page_size));
    if (params?.sort_by) urlParams.set('sort_by', params.sort_by);
    if (params?.sort_desc !== undefined) urlParams.set('sort_desc', String(params.sort_desc));
    const qs = urlParams.toString();
    const url = qs ? `${DASH}/risk-command?${qs}` : `${DASH}/risk-command`;
    return fetchJSON<RiskCommandResponse>(withScope(url, params?.scopeOrgId));
  },
  getRiskHeatmap: (buildingId: string, scopeOrgId?: string | null) =>
    fetchJSON<RiskHeatmapResponse>(withScope(`${DASH}/risk-command/heatmap/${buildingId}`, scopeOrgId)),
  generateCorrelationReport: async (params?: { building_id?: string; vector?: string; scopeOrgId?: string | null }): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const urlParams = new URLSearchParams();
    if (params?.building_id) urlParams.set('building_id', params.building_id);
    if (params?.vector) urlParams.set('vector', params.vector);
    const qs = urlParams.toString();
    const url = qs ? `${DASH}/risk-command/correlation-report?${qs}` : `${DASH}/risk-command/correlation-report`;
    const res = await fetch(withScope(url, params?.scopeOrgId), {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.blob();
  },

  // CSV Import / Field Mapping
  analyzeColumns: async (file: File): Promise<AnalyzeResponse> => {
    const authHeaders = await getAuthHeaders();
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${BASE_URL}/field-mapping/analyze`, {
      method: 'POST',
      headers: { ...authHeaders },
      body: form,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<AnalyzeResponse>;
  },
  confirmMappings: async (data: ConfirmMappingRequest): Promise<CustomMappingResponse[]> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/field-mapping/confirm`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<CustomMappingResponse[]>;
  },
  ingestCsv: async (file: File, forceErp?: string): Promise<CSVIngestResponse> => {
    const authHeaders = await getAuthHeaders();
    const form = new FormData();
    form.append('file', file);
    if (forceErp) form.append('erp_system', forceErp);
    const res = await fetch(`${BASE_URL}/ingest/csv`, {
      method: 'POST',
      headers: { ...authHeaders },
      body: form,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<CSVIngestResponse>;
  },

  // --- Master Data ---
  uploadMasterData: async (file: File): Promise<MasterDataUploadResponse> => {
    const authHeaders = await getAuthHeaders();
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${BASE_URL}/master-data/upload`, {
      method: 'POST',
      headers: { ...authHeaders },
      body: form,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<MasterDataUploadResponse>;
  },
  analyzeMasterDataColumns: async (file: File): Promise<MasterDataAnalyzeResponse> => {
    const authHeaders = await getAuthHeaders();
    const form = new FormData();
    form.append('file', file);
    const res = await fetch(`${BASE_URL}/master-data/analyze`, {
      method: 'POST',
      headers: { ...authHeaders },
      body: form,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<MasterDataAnalyzeResponse>;
  },
  confirmMasterDataMappings: async (data: MasterDataConfirmMappingRequest): Promise<{ saved: number }> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/master-data/confirm-mapping`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<{ saved: number }>;
  },
  uploadMasterDataWithMapping: async (file: File, columnMapping: Record<string, string>): Promise<MasterDataUploadResponse> => {
    const authHeaders = await getAuthHeaders();
    const form = new FormData();
    form.append('file', file);
    form.append('column_mapping', JSON.stringify(columnMapping));
    const res = await fetch(`${BASE_URL}/master-data/upload`, {
      method: 'POST',
      headers: { ...authHeaders },
      body: form,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<MasterDataUploadResponse>;
  },
  getMasterDataUnits: (params?: { page?: number; page_size?: number; building_erp_id?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.page) qs.set('page', String(params.page));
    if (params?.page_size) qs.set('page_size', String(params.page_size));
    if (params?.building_erp_id) qs.set('building_erp_id', params.building_erp_id);
    if (params?.search) qs.set('search', params.search);
    const q = qs.toString();
    return fetchJSON<UnitMasterListResponse>(`${BASE_URL}/master-data/units${q ? `?${q}` : ''}`);
  },
  deleteMasterDataUnit: async (id: string): Promise<{ success: boolean }> => {
    return fetchJSON<{ success: boolean }>(`${BASE_URL}/master-data/units/${id}`, { method: 'DELETE' });
  },
  getPortfolioBuildings: (params?: { page?: number; page_size?: number; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.page) qs.set('page', String(params.page));
    if (params?.page_size) qs.set('page_size', String(params.page_size));
    if (params?.search) qs.set('search', params.search);
    const q = qs.toString();
    return fetchJSON<PortfolioListResponse>(`${BASE_URL}/master-data/portfolio${q ? `?${q}` : ''}`);
  },

  // --- Building Aliases ---
  getAliases: (buildingId: string) =>
    fetchJSON<AliasListResponse>(`${BASE_URL}/master-data/aliases?building_id=${buildingId}`),
  createAlias: async (data: CreateAliasRequest): Promise<BuildingErpAliasRecord> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/master-data/aliases`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<BuildingErpAliasRecord>;
  },
  deleteAlias: async (aliasId: string): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/master-data/aliases/${aliasId}`, {
      method: 'DELETE',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
  },
  mergeBuildings: async (data: MergeBuildingsRequest): Promise<MergeBuildingsResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/master-data/merge`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<MergeBuildingsResponse>;
  },

  syncPortfolio: async (): Promise<SyncPortfolioResponse> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/master-data/sync-portfolio`, {
      method: 'POST',
      headers: { ...authHeaders },
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail || `API error: ${res.status} ${res.statusText}`);
    }
    return res.json() as Promise<SyncPortfolioResponse>;
  },

  // --- Data Health ---
  getDataHealth: (scopeOrgId?: string | null) =>
    fetchJSON<DataHealthResponse>(withScope(`${DASH}/data-health`, scopeOrgId)),

  // --- Onboarding ---
  getOnboardingStatus: (scopeOrgId?: string | null) =>
    fetchJSON<OnboardingStatusResponse>(withScope(`${DASH}/onboarding-status`, scopeOrgId)),

  // --- Custom Column Mappings ---
  getCustomMappings: () =>
    fetchJSON<CustomMappingResponse[]>(`${BASE_URL}/field-mapping/custom`),
  deleteCustomMapping: async (id: string): Promise<void> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${BASE_URL}/field-mapping/custom/${id}`, {
      method: 'DELETE',
      headers: { ...authHeaders },
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
  },
};
