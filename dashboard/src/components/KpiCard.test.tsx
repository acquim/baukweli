import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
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

  it('calls onClick when clicked', async () => {
    const user = userEvent.setup();
    const handleClick = vi.fn();
    render(<KpiCard title="Buildings" value={5} icon={Building2} onClick={handleClick} />);

    await user.click(screen.getByText('Buildings'));
    expect(handleClick).toHaveBeenCalledOnce();
  });

  it('applies active styles when isActive', () => {
    const { container } = render(
      <KpiCard title="Buildings" value={5} icon={Building2} isActive={true} />
    );

    const card = container.firstElementChild as HTMLElement;
    expect(card.style.borderLeftWidth).toBe('3px');
  });

  it('does not apply active border by default', () => {
    const { container } = render(
      <KpiCard title="Buildings" value={5} icon={Building2} />
    );

    const card = container.firstElementChild as HTMLElement;
    expect(card.style.borderLeftWidth).toBe('1px');
  });

  it('has cursor-pointer when onClick is provided', () => {
    const { container } = render(
      <KpiCard title="Buildings" value={5} icon={Building2} onClick={() => {}} />
    );

    const card = container.firstElementChild as HTMLElement;
    expect(card.className).toContain('cursor-pointer');
  });
});
