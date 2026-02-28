import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { RiskCommandOverview } from './RiskCommandOverview';
import type { RiskCommandResponse } from '@/types/api';

const mockData: RiskCommandResponse = {
  total_cases: 5,
  avg_evidence_completion: 45.0,
  global_shield_score: 45.0,
  critical_gap_count: 2,
  vectors: [
    { vector: 'legal_health', label: 'Legal / Health', total_cases: 2, critical_count: 1, avg_completion: 35.0, categories: ['LEGAL_MOLD'] },
    { vector: 'life_safety', label: 'Life Safety', total_cases: 2, critical_count: 1, avg_completion: 50.0, categories: ['SAFETY_FIRE', 'MEP_ELECTRIC'] },
    { vector: 'habitability', label: 'Habitability', total_cases: 1, critical_count: 0, avg_completion: 60.0, categories: ['MEP_PLUMBING'] },
  ],
  cases: [
    {
      ticket_id: 'ticket-1',
      building_id: 'building-1',
      building_address: 'Schillerstraße 12, Berlin',
      unit_id: '2-1',
      description: 'Mold in bathroom',
      category: 'LEGAL_MOLD',
      liability_vector: 'legal_health',
      liability_threat: 'BGB §536 — Rent Reduction / Health Hazard',
      status: 'detected',
      is_ghost: true,
      human_flagged: false,
      evidence_status: { inspection: true, moisture_reading: false, photos: false, gps_geotag: false, tenant_statement: false },
      evidence_completion_pct: 25.0,
      criticality: 'critical',
      missing_items: ['moisture_reading', 'photos', 'gps_geotag', 'tenant_statement'],
      riser_id: 'A',
      ghost_chain_length: 2,
      vendor_name: 'Test Vendor',
      ticket_created_at: '2024-01-15T10:00:00',
    },
    {
      ticket_id: 'ticket-2',
      building_id: 'building-1',
      building_address: 'Schillerstraße 12, Berlin',
      unit_id: '3-2',
      description: 'Fire alarm defective',
      category: 'SAFETY_FIRE',
      liability_vector: 'life_safety',
      liability_threat: 'Brandschutzverordnung — Life Safety',
      status: 'assigned',
      is_ghost: false,
      human_flagged: false,
      evidence_status: { inspection: false, photos: false, gps_geotag: false, tenant_statement: false },
      evidence_completion_pct: 0,
      criticality: 'high',
      missing_items: ['inspection', 'photos', 'gps_geotag', 'tenant_statement'],
      riser_id: 'B',
      ghost_chain_length: 0,
      vendor_name: null,
      ticket_created_at: '2024-01-20T10:00:00',
    },
  ],
  total_pages: 1,
  page: 1,
  page_size: 20,
};

function renderOverview(overrides?: Partial<Parameters<typeof RiskCommandOverview>[0]>) {
  const defaultProps = {
    data: mockData,
    vectorFilter: null,
    setVectorFilter: vi.fn(),
    strategicFilter: null,
    setStrategicFilter: vi.fn(),
    page: 1,
    setPage: vi.fn(),
    sortBy: 'criticality',
    setSortBy: vi.fn(),
    sortDesc: false,
    setSortDesc: vi.fn(),
    ...overrides,
  };
  return render(
    <MemoryRouter>
      <RiskCommandOverview {...defaultProps} />
    </MemoryRouter>,
  );
}

describe('RiskCommandOverview', () => {
  it('renders vector cards with correct counts', () => {
    renderOverview();

    // Vector labels appear in both progress bars and cards
    expect(screen.getAllByText('Legal / Health').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('Life Safety').length).toBeGreaterThanOrEqual(2);
    expect(screen.getAllByText('Habitability').length).toBeGreaterThanOrEqual(2);

    // Total open cases count
    expect(screen.getByText('5')).toBeInTheDocument();
    expect(screen.getByText('open cases')).toBeInTheDocument();
  });

  it('strategic filter chips toggle correctly', () => {
    const setStrategicFilter = vi.fn();
    renderOverview({ setStrategicFilter });

    const chip = screen.getByText('Unshielded Hazards');
    fireEvent.click(chip);
    expect(setStrategicFilter).toHaveBeenCalledWith('unshielded');
  });

  it('shows multi-category evidence matrix in table', () => {
    renderOverview();

    // LEGAL_MOLD case has inspection=true, so "Insp" badge should appear
    const inspBadges = screen.getAllByText('Insp');
    expect(inspBadges.length).toBeGreaterThanOrEqual(1);

    // Moisture badge
    const moistBadges = screen.getAllByText('Moist');
    expect(moistBadges.length).toBeGreaterThanOrEqual(1);
  });

  it('shows ghost indicator and vendor name', () => {
    renderOverview();

    // Ghost x2 for the first case — "Ghost Alert" chip also present, use getAllByText
    const ghostElements = screen.getAllByText(/Ghost/);
    expect(ghostElements.length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Test Vendor')).toBeInTheDocument();
  });
});
