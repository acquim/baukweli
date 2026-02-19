import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { VendorTable } from './VendorTable';
import type { VendorAccountability } from '@/types/api';

const mockVendors: VendorAccountability[] = [
  {
    vendor_id: 'v-1',
    vendor_name: 'SchimmelEx Sanierung',
    total_tickets: 5,
    ghost_count: 4,
    ghost_rate_pct: 80,
    estimated_ghost_cost: 3500,
    categories: [
      { category: 'LEGAL_MOLD', count: 5 },
    ],
  },
  {
    vendor_id: 'v-2',
    vendor_name: 'Rohrfrei GmbH',
    total_tickets: 6,
    ghost_count: 1,
    ghost_rate_pct: 16.7,
    estimated_ghost_cost: null,
    categories: [
      { category: 'MEP_PLUMBING', count: 4 },
      { category: 'MEP_HEATING', count: 2 },
    ],
  },
];

function renderTable(vendors = mockVendors, onVendorClick = vi.fn()) {
  return render(
    <MemoryRouter>
      <VendorTable vendors={vendors} onVendorClick={onVendorClick} />
    </MemoryRouter>,
  );
}

describe('VendorTable', () => {
  it('renders vendor names', () => {
    renderTable();

    expect(screen.getByText('SchimmelEx Sanierung')).toBeInTheDocument();
    expect(screen.getByText('Rohrfrei GmbH')).toBeInTheDocument();
  });

  it('renders ticket counts', () => {
    renderTable();

    expect(screen.getByText('5')).toBeInTheDocument();
    expect(screen.getByText('6')).toBeInTheDocument();
  });

  it('renders ghost rate percentages', () => {
    renderTable();

    expect(screen.getByText('80%')).toBeInTheDocument();
    expect(screen.getByText('16.7%')).toBeInTheDocument();
  });

  it('renders category breakdowns', () => {
    renderTable();

    expect(screen.getByText('LEGAL MOLD (5)')).toBeInTheDocument();
    expect(screen.getByText('MEP PLUMBING (4)')).toBeInTheDocument();
    expect(screen.getByText('MEP HEATING (2)')).toBeInTheDocument();
  });

  it('renders table headers including Est. Leakage', () => {
    renderTable();

    expect(screen.getByText('Vendor')).toBeInTheDocument();
    expect(screen.getByText('Total Tickets')).toBeInTheDocument();
    expect(screen.getByText('Ghost')).toBeInTheDocument();
    expect(screen.getByText('Ghost Rate')).toBeInTheDocument();
    expect(screen.getByText('Est. Leakage')).toBeInTheDocument();
    expect(screen.getByText('Categories')).toBeInTheDocument();
  });

  it('defaults to sorting by ghost rate desc (SchimmelEx first)', () => {
    renderTable();

    const rows = screen.getAllByRole('row');
    // row[0] is header, row[1] is first data row
    expect(rows[1]).toHaveTextContent('SchimmelEx Sanierung');
    expect(rows[2]).toHaveTextContent('Rohrfrei GmbH');
  });

  it('toggles sort direction when clicking same column', async () => {
    const user = userEvent.setup();
    renderTable();

    // Click Ghost Rate header to toggle to ascending
    await user.click(screen.getByText('Ghost Rate'));

    const rows = screen.getAllByRole('row');
    // After toggle: Rohrfrei (16.7%) first, SchimmelEx (80%) second
    expect(rows[1]).toHaveTextContent('Rohrfrei GmbH');
    expect(rows[2]).toHaveTextContent('SchimmelEx Sanierung');
  });

  it('changes sort column when clicking different header', async () => {
    const user = userEvent.setup();
    renderTable();

    // Click "Total Tickets" to sort by tickets desc
    await user.click(screen.getByText('Total Tickets'));

    const rows = screen.getAllByRole('row');
    // Rohrfrei (6 tickets) first, SchimmelEx (5 tickets) second
    expect(rows[1]).toHaveTextContent('Rohrfrei GmbH');
    expect(rows[2]).toHaveTextContent('SchimmelEx Sanierung');
  });

  it('renders empty table without crashing', () => {
    renderTable([]);

    expect(screen.getByText('Vendor')).toBeInTheDocument();
    // Only the header row
    expect(screen.getAllByRole('row')).toHaveLength(1);
  });

  it('renders risk badges', () => {
    renderTable();

    const badges = screen.getAllByTestId('risk-badge');
    expect(badges).toHaveLength(2);
    // SchimmelEx (80%) → High, Rohrfrei (16.7%) → Low
    expect(badges[0]).toHaveTextContent('High');
    expect(badges[1]).toHaveTextContent('Low');
  });

  it('renders Est. Leakage column with formatted values', () => {
    renderTable();

    // SchimmelEx has estimated_ghost_cost 3500 → should show euro value
    expect(screen.getByText(/3.500/)).toBeInTheDocument();
    // Rohrfrei has null → should show em dash
    expect(screen.getByText('\u2014')).toBeInTheDocument();
  });

  it('ghost count is a link to liability page', () => {
    renderTable();

    // Ghost count "4" for SchimmelEx should be a link
    const ghostLink = screen.getByRole('link', { name: '4' });
    expect(ghostLink).toHaveAttribute('href', '/liability?vendor_id=v-1');
  });

  it('calls onVendorClick when row is clicked', async () => {
    const onVendorClick = vi.fn();
    const user = userEvent.setup();
    renderTable(mockVendors, onVendorClick);

    // Click the first data row
    const rows = screen.getAllByRole('row');
    await user.click(rows[1]);

    expect(onVendorClick).toHaveBeenCalledWith('v-1');
  });
});
