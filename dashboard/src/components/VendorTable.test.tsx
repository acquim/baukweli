import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { VendorTable } from './VendorTable';
import type { VendorAccountability } from '@/types/api';

const mockVendors: VendorAccountability[] = [
  {
    vendor_id: 'v-1',
    vendor_name: 'SchimmelEx Sanierung',
    total_tickets: 5,
    ghost_count: 4,
    ghost_rate_pct: 80,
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
    categories: [
      { category: 'MEP_PLUMBING', count: 4 },
      { category: 'MEP_HEATING', count: 2 },
    ],
  },
];

describe('VendorTable', () => {
  it('renders vendor names', () => {
    render(<VendorTable vendors={mockVendors} />);

    expect(screen.getByText('SchimmelEx Sanierung')).toBeInTheDocument();
    expect(screen.getByText('Rohrfrei GmbH')).toBeInTheDocument();
  });

  it('renders ticket counts', () => {
    render(<VendorTable vendors={mockVendors} />);

    expect(screen.getByText('5')).toBeInTheDocument();
    expect(screen.getByText('6')).toBeInTheDocument();
  });

  it('renders ghost counts', () => {
    render(<VendorTable vendors={mockVendors} />);

    expect(screen.getByText('4')).toBeInTheDocument();
    expect(screen.getByText('1')).toBeInTheDocument();
  });

  it('renders ghost rate percentages', () => {
    render(<VendorTable vendors={mockVendors} />);

    expect(screen.getByText('80%')).toBeInTheDocument();
    expect(screen.getByText('16.7%')).toBeInTheDocument();
  });

  it('renders category breakdowns', () => {
    render(<VendorTable vendors={mockVendors} />);

    expect(screen.getByText('LEGAL MOLD (5)')).toBeInTheDocument();
    expect(screen.getByText('MEP PLUMBING (4)')).toBeInTheDocument();
    expect(screen.getByText('MEP HEATING (2)')).toBeInTheDocument();
  });

  it('renders table headers', () => {
    render(<VendorTable vendors={mockVendors} />);

    expect(screen.getByText('Vendor')).toBeInTheDocument();
    expect(screen.getByText('Total Tickets')).toBeInTheDocument();
    expect(screen.getByText('Ghost')).toBeInTheDocument();
    expect(screen.getByText('Ghost Rate')).toBeInTheDocument();
    expect(screen.getByText('Categories')).toBeInTheDocument();
  });

  it('defaults to sorting by ghost rate desc (SchimmelEx first)', () => {
    render(<VendorTable vendors={mockVendors} />);

    const rows = screen.getAllByRole('row');
    // row[0] is header, row[1] is first data row
    expect(rows[1]).toHaveTextContent('SchimmelEx Sanierung');
    expect(rows[2]).toHaveTextContent('Rohrfrei GmbH');
  });

  it('toggles sort direction when clicking same column', async () => {
    const user = userEvent.setup();
    render(<VendorTable vendors={mockVendors} />);

    // Click Ghost Rate header to toggle to ascending
    await user.click(screen.getByText('Ghost Rate'));

    const rows = screen.getAllByRole('row');
    // After toggle: Rohrfrei (16.7%) first, SchimmelEx (80%) second
    expect(rows[1]).toHaveTextContent('Rohrfrei GmbH');
    expect(rows[2]).toHaveTextContent('SchimmelEx Sanierung');
  });

  it('changes sort column when clicking different header', async () => {
    const user = userEvent.setup();
    render(<VendorTable vendors={mockVendors} />);

    // Click "Total Tickets" to sort by tickets desc
    await user.click(screen.getByText('Total Tickets'));

    const rows = screen.getAllByRole('row');
    // Rohrfrei (6 tickets) first, SchimmelEx (5 tickets) second
    expect(rows[1]).toHaveTextContent('Rohrfrei GmbH');
    expect(rows[2]).toHaveTextContent('SchimmelEx Sanierung');
  });

  it('renders empty table without crashing', () => {
    render(<VendorTable vendors={[]} />);

    expect(screen.getByText('Vendor')).toBeInTheDocument();
    // Only the header row
    expect(screen.getAllByRole('row')).toHaveLength(1);
  });
});
