import type { LucideIcon } from 'lucide-react';

interface KpiCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  accentColor?: string;
}

export function KpiCard({ title, value, subtitle, icon: Icon, accentColor = 'var(--accent)' }: KpiCardProps) {
  return (
    <div
      className="rounded-xl p-5 border transition-colors"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>{title}</p>
          <p className="text-3xl font-bold mt-1" style={{ color: accentColor }}>{value}</p>
          {subtitle && (
            <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>{subtitle}</p>
          )}
        </div>
        <div className="p-2.5 rounded-lg" style={{ backgroundColor: `color-mix(in srgb, ${accentColor} 15%, transparent)` }}>
          <Icon size={20} style={{ color: accentColor }} />
        </div>
      </div>
    </div>
  );
}
