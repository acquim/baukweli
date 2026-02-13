import type {
  DashboardSummary,
  DashboardMapResponse,
  LiabilityShieldResponse,
  RiskTrendResponse,
  VendorAccountabilityResponse,
  VendorDeepDiveResponse,
  TicketEvidenceResponse,
  BuildingHeatmapResponse,
  InspectorListResponse,
  DispatchTaskCreate,
  DispatchTaskResponse,
  TicketListResponse,
} from '@/types/api';

const BASE_URL = '/api/v1';
const DASH = `${BASE_URL}/dashboard`;

async function fetchJSON<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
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
    const res = await fetch(`${BASE_URL}/tickets/${ticketId}/status`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status }),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json();
  },
  generateTicketReport: async (ticketId: string): Promise<Blob> => {
    const res = await fetch(`${DASH}/tickets/${ticketId}/report`, { method: 'POST' });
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
  getInspectors: () => fetchJSON<InspectorListResponse>(`${BASE_URL}/dispatch/inspectors`),
  createDispatchTask: async (payload: DispatchTaskCreate): Promise<DispatchTaskResponse> => {
    const res = await fetch(`${BASE_URL}/dispatch/tasks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`API error: ${res.status} ${res.statusText}`);
    return res.json() as Promise<DispatchTaskResponse>;
  },
};
