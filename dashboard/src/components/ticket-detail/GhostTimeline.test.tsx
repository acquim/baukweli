import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { GhostTimeline } from './GhostTimeline';
import type { GhostTimelineEntry } from '@/types/api';

function makeEntry(overrides: Partial<GhostTimelineEntry> = {}): GhostTimelineEntry {
  return {
    ticket_id: 'abc-123',
    description: 'Schimmel im Bad',
    category: 'LEGAL_MOLD',
    status: 'assigned',
    ticket_created_at: '2025-01-15T10:00:00Z',
    vendor_name: 'TestVendor',
    has_inspection: true,
    inspection_notes: 'Inspection done',
    inspection_date: '2025-01-16T10:00:00Z',
    nlp_keywords: ['schimmel'],
    ...overrides,
  };
}

function renderWithRouter(ui: React.ReactElement) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

describe('GhostTimeline', () => {
  it('renders nothing when timeline is empty', () => {
    const { container } = renderWithRouter(
      <GhostTimeline timeline={[]} currentTicketId="abc" />
    );
    expect(container.innerHTML).toBe('');
  });

  it('renders timeline entries', () => {
    const entries = [
      makeEntry({ ticket_id: 'old-1', description: 'First occurrence' }),
      makeEntry({ ticket_id: 'current', description: 'Current occurrence' }),
    ];
    renderWithRouter(<GhostTimeline timeline={entries} currentTicketId="current" />);
    expect(screen.getByText('First occurrence')).toBeDefined();
    expect(screen.getByText('Current occurrence')).toBeDefined();
    expect(screen.getByText('2 occurrences')).toBeDefined();
  });

  it('highlights current ticket with Current badge', () => {
    const entries = [makeEntry({ ticket_id: 'current' })];
    renderWithRouter(<GhostTimeline timeline={entries} currentTicketId="current" />);
    expect(screen.getByText('Current')).toBeDefined();
  });

  it('shows vendor name', () => {
    const entries = [makeEntry({ vendor_name: 'SchimmelEx GmbH' })];
    renderWithRouter(<GhostTimeline timeline={entries} currentTicketId="x" />);
    expect(screen.getByText('Vendor: SchimmelEx GmbH')).toBeDefined();
  });
});
