import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LiabilityShieldView } from './LiabilityShield';
import type { LiabilityCase } from '@/types/api';

const mockCases: LiabilityCase[] = [
  {
    ticket_id: 'ticket-1',
    building_id: 'building-1',
    building_address: 'Schillerstraße 12, 10625 Berlin',
    unit_id: '301',
    description: 'Starke Schimmelbildung im Bad',
    status: 'assigned',
    is_ghost: true,
    human_flagged: true,
    has_inspection: true,
    has_moisture_reading: true,
    has_photos: true,
    evidence_completion_pct: 100,
    ticket_created_at: '2024-01-15T10:00:00Z',
  },
  {
    ticket_id: 'ticket-2',
    building_id: 'building-1',
    building_address: 'Schillerstraße 12, 10625 Berlin',
    unit_id: null,
    description: 'Schimmelflecken an der Decke',
    status: 'detected',
    is_ghost: false,
    human_flagged: false,
    has_inspection: true,
    has_moisture_reading: false,
    has_photos: false,
    evidence_completion_pct: 33.3,
    ticket_created_at: '2024-01-10T10:00:00Z',
  },
];

describe('LiabilityShieldView', () => {
  it('renders the title', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText('LEGAL_MOLD Evidence Tracker')).toBeInTheDocument();
  });

  it('shows case count and fully documented count', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    // "2 cases · 1 fully documented" — middot is a special char
    expect(screen.getByText(/2 cases/)).toBeInTheDocument();
    expect(screen.getByText(/1 fully documented/)).toBeInTheDocument();
  });

  it('shows evidence warning when avg completion < 80', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText('Evidence gaps expose liability risk')).toBeInTheDocument();
  });

  it('hides evidence warning when avg completion >= 80', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={85} /></MemoryRouter>);

    expect(screen.queryByText('Evidence gaps expose liability risk')).not.toBeInTheDocument();
  });

  it('renders case descriptions in table', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText('Starke Schimmelbildung im Bad')).toBeInTheDocument();
    expect(screen.getByText('Schimmelflecken an der Decke')).toBeInTheDocument();
  });

  it('shows unit info for cases with unit_id', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText(/Unit 301/)).toBeInTheDocument();
  });

  it('shows "Building-wide" for cases without unit_id', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText(/Building-wide/)).toBeInTheDocument();
  });

  it('renders evidence badges', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    // Both cases have evidence badges (Inspection, Moisture, Photos per case)
    const inspectionBadges = screen.getAllByText('Inspection');
    expect(inspectionBadges).toHaveLength(2);

    const moistureBadges = screen.getAllByText('Moisture');
    expect(moistureBadges).toHaveLength(2);
  });

  it('renders completion percentage', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText('100%')).toBeInTheDocument();
    expect(screen.getByText('33%')).toBeInTheDocument();
  });

  it('renders table headers', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    expect(screen.getByText('Building / Unit')).toBeInTheDocument();
    expect(screen.getByText('Description')).toBeInTheDocument();
    expect(screen.getByText('Status')).toBeInTheDocument();
    expect(screen.getByText('Evidence')).toBeInTheDocument();
    expect(screen.getByText('Completion')).toBeInTheDocument();
  });

  it('shows ghost indicator for ghost cases', () => {
    render(<MemoryRouter><LiabilityShieldView cases={mockCases} avgCompletion={66.7} /></MemoryRouter>);

    // Ghost indicator uses middot entity
    expect(screen.getByText(/Ghost/)).toBeInTheDocument();
  });
});
