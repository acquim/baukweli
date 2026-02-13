import type { LucideIcon } from 'lucide-react';

interface KpiCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  icon: LucideIcon;
  accentColor?: string;
  animationDelay?: string;
  isActive?: boolean;
  onClick?: () => void;
}

export function KpiCard({ title, value, subtitle, icon: Icon, accentColor = 'var(--accent)', animationDelay = '0ms', isActive, onClick }: KpiCardProps) {
  return (
    <div
      className={`rounded-xl p-5 border transition-all duration-200 ${onClick ? 'cursor-pointer' : ''}`}
      style={{
        backgroundColor: isActive
          ? `color-mix(in srgb, ${accentColor} 8%, var(--bg-card))`
          : 'var(--bg-card)',
        borderColor: isActive ? accentColor : 'var(--border)',
        borderLeftWidth: isActive ? 3 : 1,
        animation: `scaleIn 0.4s ease-out ${animationDelay} both`,
      }}
      onClick={onClick}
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
