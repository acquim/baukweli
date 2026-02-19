import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Skeleton, KpiCardSkeleton, ChartSkeleton, MapSkeleton, TableSkeleton, RingSkeleton } from './Skeleton';

describe('Skeleton', () => {
  it('renders with default variant', () => {
    const { container } = render(<Skeleton />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass('h-4', 'rounded');
  });

  it('renders circle variant', () => {
    const { container } = render(<Skeleton variant="circle" />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass('rounded-full');
  });

  it('renders card variant', () => {
    const { container } = render(<Skeleton variant="card" />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass('rounded-xl');
  });

  it('applies custom className', () => {
    const { container } = render(<Skeleton className="w-32 h-8" />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass('w-32', 'h-8');
  });

  it('has pulse animation style', () => {
    const { container } = render(<Skeleton />);
    const el = container.firstChild as HTMLElement;
    expect(el.style.animation).toContain('pulse');
  });
});

describe('KpiCardSkeleton', () => {
  it('renders without crashing', () => {
    const { container } = render(<KpiCardSkeleton />);
    expect(container.firstChild).toBeTruthy();
  });
});

describe('ChartSkeleton', () => {
  it('renders without crashing', () => {
    const { container } = render(<ChartSkeleton />);
    expect(container.firstChild).toBeTruthy();
  });
});

describe('MapSkeleton', () => {
  it('renders without crashing', () => {
    const { container } = render(<MapSkeleton />);
    expect(container.firstChild).toBeTruthy();
  });
});

describe('TableSkeleton', () => {
  it('renders correct number of rows', () => {
    render(<TableSkeleton rows={3} cols={4} />);
    // 1 header row + 3 data rows
    expect(screen.getAllByRole('row')).toHaveLength(4);
  });
});

describe('RingSkeleton', () => {
  it('renders without crashing', () => {
    const { container } = render(<RingSkeleton />);
    expect(container.firstChild).toBeTruthy();
  });
});
