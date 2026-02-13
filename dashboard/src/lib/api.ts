import type {
  DashboardSummary,
  DashboardMapResponse,
  LiabilityShieldResponse,
  VendorAccountabilityResponse,
} from '@/types/api';

const BASE_URL = '/api/v1/dashboard';

async function fetchJSON<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getSummary: () => fetchJSON<DashboardSummary>(`${BASE_URL}/summary`),
  getMap: () => fetchJSON<DashboardMapResponse>(`${BASE_URL}/map`),
  getLiabilityShield: () => fetchJSON<LiabilityShieldResponse>(`${BASE_URL}/liability-shield`),
  getVendorAccountability: () => fetchJSON<VendorAccountabilityResponse>(`${BASE_URL}/vendor-accountability`),
};
