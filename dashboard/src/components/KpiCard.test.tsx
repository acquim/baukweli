import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Building2 } from 'lucide-react';
import { KpiCard } from './KpiCard';

describe('KpiCard', () => {
  it('renders title and value', () => {
    render(<KpiCard title="Buildings" value={5} icon={Building2} />);

    expect(screen.getByText('Buildings')).toBeInTheDocument();
    expect(screen.getByText('5')).toBeInTheDocument();
  });

  it('renders subtitle when provided', () => {
    render(<KpiCard title="Buildings" value={5} subtitle="2 high risk" icon={Building2} />);

    expect(screen.getByText('2 high risk')).toBeInTheDocument();
  });

  it('does not render subtitle when not provided', () => {
    render(<KpiCard title="Buildings" value={5} icon={Building2} />);

    expect(screen.queryByText('high risk')).not.toBeInTheDocument();
  });

  it('renders string values', () => {
    render(<KpiCard title="Score" value="72.5" icon={Building2} />);

    expect(screen.getByText('72.5')).toBeInTheDocument();
  });
});
