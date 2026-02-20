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
} from '@/types/api';

const BASE_URL = '/api/v1';
const DASH = `${BASE_URL}/dashboard`;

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
  getSummary: () => fetchJSON<DashboardSummary>(`${DASH}/summary`),
  getMap: () => fetchJSON<DashboardMapResponse>(`${DASH}/map`),
  getLiabilityShield: (vendorId?: string, buildingId?: string) => {
    const params = new URLSearchParams();
    if (vendorId) params.set('vendor_id', vendorId);
    if (buildingId) params.set('building_id', buildingId);
    const qs = params.toString();
    return fetchJSON<LiabilityShieldResponse>(
      qs ? `${DASH}/liability-shield?${qs}` : `${DASH}/liability-shield`,
    );
  },
  getVendorAccountability: () => fetchJSON<VendorAccountabilityResponse>(`${DASH}/vendor-accountability`),
  getVendorDeepDive: (vendorId: string) =>
    fetchJSON<VendorDeepDiveResponse>(`${DASH}/vendors/${vendorId}/deep-dive`),
  getRiskTrend: () => fetchJSON<RiskTrendResponse>(`${DASH}/risk-trend`),
  getTicketEvidence: (ticketId: string) =>
    fetchJSON<TicketEvidenceResponse>(`${DASH}/tickets/${ticketId}/evidence`),
  getBuildingHeatmap: (buildingId: string) =>
    fetchJSON<BuildingHeatmapResponse>(`${BASE_URL}/buildings/${buildingId}/heatmap`),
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
  getTicketAuditLog: (ticketId: string) =>
    fetchJSON<{ entries: Array<{ id: string; action: string; user_email: string; details: Record<string, unknown> | null; created_at: string }> }>(`${DASH}/tickets/${ticketId}/audit-log`),
  generateTicketReport: async (ticketId: string): Promise<Blob> => {
    const authHeaders = await getAuthHeaders();
    const res = await fetch(`${DASH}/tickets/${ticketId}/report`, {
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
    page?: number;
    page_size?: number;
  }) => {
    const urlParams = new URLSearchParams();
    for (const [key, val] of Object.entries(params)) {
      if (val !== undefined) urlParams.set(key, String(val));
    }
    return fetchJSON<TicketListResponse>(`${BASE_URL}/tickets?${urlParams.toString()}`);
  },
  getBuildings: () => fetchJSON<BuildingListResponse>(`${BASE_URL}/buildings`),
  getCaretakers: () => fetchJSON<CaretakerListResponse>(`${BASE_URL}/dispatch/caretakers`),
  getBuildingCaretakers: (buildingId: string) =>
    fetchJSON<CaretakerListResponse>(`${BASE_URL}/dispatch/buildings/${buildingId}/caretakers`),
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
  getOrganization: () => fetchJSON<OrganizationInfo>(`${BASE_URL}/organization`),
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

  // SCIM token management
  getScimTokens: () => fetchJSON<ScimTokenListResponse>(`${BASE_URL}/scim-admin/tokens`),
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
  getRoleMappings: () => fetchJSON<RoleMappingListResponse>(`${BASE_URL}/role-mappings`),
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
};
