import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Users } from 'lucide-react';
import { EmptyState } from './EmptyState';

describe('EmptyState', () => {
  it('renders title', () => {
    render(<EmptyState icon={Users} title="No data found" />);
    expect(screen.getByText('No data found')).toBeInTheDocument();
  });

  it('renders description when provided', () => {
    render(<EmptyState icon={Users} title="No data" description="Check back later" />);
    expect(screen.getByText('Check back later')).toBeInTheDocument();
  });

  it('does not render description when not provided', () => {
    render(<EmptyState icon={Users} title="No data" />);
    expect(screen.queryByText('Check back later')).not.toBeInTheDocument();
  });
});
