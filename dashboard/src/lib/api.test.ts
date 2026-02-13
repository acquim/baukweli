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

  it('throws on non-ok response', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
    }));

    await expect(api.getSummary()).rejects.toThrow('API error: 500 Internal Server Error');
  });
});
