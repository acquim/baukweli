import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AlertsFeed } from './AlertsFeed';
import type { MapBuilding } from '@/types/api';

const highRiskBuilding: MapBuilding = {
  id: '1',
  erp_id: 'B1',
  address: 'High Risk St 1, Berlin',
  latitude: 52,
  longitude: 13,
  risk_score: 80,
  open_ticket_count: 5,
  ghost_ticket_count: 3,
  top_category: 'LEGAL_MOLD',
  last_inspection_date: null,
};

const safeBuilding: MapBuilding = {
  id: '2',
  erp_id: 'B2',
  address: 'Safe St 2, Berlin',
  latitude: 52.1,
  longitude: 13.1,
  risk_score: 20,
  open_ticket_count: 1,
  ghost_ticket_count: 0,
  top_category: null,
  last_inspection_date: new Date().toISOString(),
};

describe('AlertsFeed', () => {
  it('renders alert count in header', () => {
    render(<AlertsFeed buildings={[highRiskBuilding]} />);
    // High risk + recurring + no inspection = 3 alerts
    expect(screen.getByText(/Alerts \(3\)/)).toBeInTheDocument();
  });

  it('shows high risk alert', () => {
    render(<AlertsFeed buildings={[highRiskBuilding]} />);
    expect(screen.getByText(/High risk: High Risk St 1/)).toBeInTheDocument();
  });

  it('shows recurring issues alert for ghost_ticket_count > 2', () => {
    render(<AlertsFeed buildings={[highRiskBuilding]} />);
    expect(screen.getByText(/Recurring issues at High Risk St 1/)).toBeInTheDocument();
  });

  it('shows no inspection alert', () => {
    render(<AlertsFeed buildings={[highRiskBuilding]} />);
    expect(screen.getByText(/No inspections recorded at High Risk St 1/)).toBeInTheDocument();
  });

  it('renders zero alerts for safe buildings', () => {
    render(<AlertsFeed buildings={[safeBuilding]} />);
    expect(screen.getByText(/Alerts \(0\)/)).toBeInTheDocument();
    expect(screen.getByText(/No alerts/)).toBeInTheDocument();
  });

  it('toggles expanded/collapsed on click', async () => {
    const user = userEvent.setup();
    render(<AlertsFeed buildings={[highRiskBuilding]} />);

    // Initially expanded — alerts visible
    expect(screen.getByText(/High risk/)).toBeVisible();

    // Click to collapse
    await user.click(screen.getByText(/Alerts \(3\)/));

    // Alerts should no longer be visible
    expect(screen.queryByText(/High risk: High Risk St 1/)).not.toBeInTheDocument();
  });
});
