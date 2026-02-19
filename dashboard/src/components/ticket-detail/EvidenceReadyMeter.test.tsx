import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { EvidenceReadyMeter } from './EvidenceReadyMeter';
import type { EvidenceReadiness } from '@/types/api';

function makeReadiness(overrides: Partial<EvidenceReadiness> = {}): EvidenceReadiness {
  return {
    has_inspection: false,
    has_moisture_reading: false,
    has_photos: false,
    has_tenant_statement: false,
    completion_pct: 0,
    level: 'red',
    ...overrides,
  };
}

describe('EvidenceReadyMeter', () => {
  it('renders completion percentage', () => {
    render(<EvidenceReadyMeter readiness={makeReadiness({ completion_pct: 75, level: 'green' })} />);
    expect(screen.getByText('75%')).toBeDefined();
  });

  it('renders all 4 evidence badges', () => {
    render(<EvidenceReadyMeter readiness={makeReadiness()} />);
    expect(screen.getByText('Inspection')).toBeDefined();
    expect(screen.getByText('Moisture Reading')).toBeDefined();
    expect(screen.getByText('Photos')).toBeDefined();
    expect(screen.getByText('Tenant Statement')).toBeDefined();
  });

  it('shows Defense Ready for green level', () => {
    render(<EvidenceReadyMeter readiness={makeReadiness({ level: 'green', completion_pct: 100 })} />);
    expect(screen.getByText('Defense Ready')).toBeDefined();
  });

  it('shows Partial Evidence for yellow level', () => {
    render(<EvidenceReadyMeter readiness={makeReadiness({ level: 'yellow', completion_pct: 50 })} />);
    expect(screen.getByText('Partial Evidence')).toBeDefined();
  });

  it('shows Insufficient for red level', () => {
    render(<EvidenceReadyMeter readiness={makeReadiness({ level: 'red', completion_pct: 0 })} />);
    expect(screen.getByText('Insufficient')).toBeDefined();
  });
});
