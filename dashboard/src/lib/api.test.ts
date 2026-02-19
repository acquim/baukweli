import { describe, it, expect, vi, beforeEach } from 'vitest';
import { api } from './api';

describe('api', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('getSummary fetches from correct URL', async () => {
    const mockData = { total_buildings: 5, total_tickets: 19 };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getSummary();

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/summary');
    expect(result).toEqual(mockData);
  });

  it('getMap fetches from correct URL', async () => {
    const mockData = { buildings: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getMap();

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/map');
    expect(result).toEqual(mockData);
  });

  it('getLiabilityShield fetches from correct URL', async () => {
    const mockData = { total_cases: 3, avg_evidence_completion: 55.0, cases: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getLiabilityShield();

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/liability-shield');
    expect(result).toEqual(mockData);
  });

  it('getVendorAccountability fetches from correct URL', async () => {
    const mockData = { vendors: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getVendorAccountability();

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/vendor-accountability');
    expect(result).toEqual(mockData);
  });

  it('getRiskTrend fetches from correct URL', async () => {
    const mockData = { trend: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getRiskTrend();

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/risk-trend');
    expect(result).toEqual(mockData);
  });

  it('getLiabilityShield with vendorId appends query param', async () => {
    const mockData = { total_cases: 1, avg_evidence_completion: 50.0, cases: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getLiabilityShield('vendor-123');

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/liability-shield?vendor_id=vendor-123');
    expect(result).toEqual(mockData);
  });

  it('getVendorDeepDive fetches from correct URL', async () => {
    const mockData = { vendor_id: 'v1', vendor_name: 'Test', total_tickets: 5 };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getVendorDeepDive('v1');

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/vendors/v1/deep-dive');
    expect(result).toEqual(mockData);
  });

  it('getTicketEvidence fetches from correct URL', async () => {
    const mockData = { ticket_id: 'abc-123', category: 'LEGAL_MOLD' };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getTicketEvidence('abc-123');

    expect(fetch).toHaveBeenCalledWith('/api/v1/dashboard/tickets/abc-123/evidence');
    expect(result).toEqual(mockData);
  });

  it('getBuildingHeatmap fetches from correct URL', async () => {
    const mockData = { building_id: 'bld-1', units: [] };
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: () => Promise.resolve(mockData),
    }));

    const result = await api.getBuildingHeatmap('bld-1');

    expect(fetch).toHaveBeenCalledWith('/api/v1/buildings/bld-1/heatmap');
    expect(result).toEqual(mockData);
  });

  it('throws on non-ok response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
    }));

    await expect(api.getSummary()).rejects.toThrow('API error: 500 Internal Server Error');
  });
});
