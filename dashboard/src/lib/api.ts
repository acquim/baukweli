import type {
  DashboardSummary,
  DashboardMapResponse,
  LiabilityShieldResponse,
  RiskTrendResponse,
  VendorAccountabilityResponse,
  VendorDeepDiveResponse,
  TicketEvidenceResponse,
  BuildingHeatmapResponse,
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
  getLiabilityShield: (vendorId?: string) =>
    fetchJSON<LiabilityShieldResponse>(
      vendorId ? `${DASH}/liability-shield?vendor_id=${vendorId}` : `${DASH}/liability-shield`,
    ),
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
};
