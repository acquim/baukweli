interface SkeletonProps {
  className?: string;
  variant?: 'text' | 'circle' | 'card';
}

export function Skeleton({ className = '', variant = 'text' }: SkeletonProps) {
  const baseStyle = {
    backgroundColor: 'var(--border)',
    animation: 'pulse 1.8s ease-in-out infinite',
  };

  const variantClasses: Record<string, string> = {
    text: 'h-4 rounded',
    circle: 'rounded-full',
    card: 'rounded-xl',
  };

  return (
    <div
      className={`${variantClasses[variant]} ${className}`}
      style={baseStyle}
    />
  );
}

/* Pre-built skeleton layouts for each page */

export function KpiCardSkeleton() {
  return (
    <div
      className="rounded-xl p-5 border"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <Skeleton className="h-3 w-20 mb-3" />
          <Skeleton className="h-8 w-16 mb-2" />
          <Skeleton className="h-3 w-24" />
        </div>
        <Skeleton variant="card" className="h-10 w-10" />
      </div>
    </div>
  );
}

export function ChartSkeleton() {
  return (
    <div
      className="rounded-xl border p-5"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <Skeleton className="h-3 w-32 mb-6" />
      <div className="flex items-end gap-3 h-[200px] pt-4">
        {[60, 80, 45, 90, 55, 70].map((h, i) => (
          <Skeleton key={i} variant="card" className="flex-1" style={{ height: `${h}%` }} />
        ))}
      </div>
    </div>
  );
}

export function MapSkeleton() {
  return (
    <div
      className="rounded-xl border overflow-hidden h-[300px] md:h-[420px]"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
    >
      <div className="h-full flex items-center justify-center">
        <Skeleton className="h-4 w-32" />
      </div>
    </div>
  );
}

export function TableRowSkeleton({ cols = 5 }: { cols?: number }) {
  return (
    <tr style={{ borderColor: 'var(--border)' }} className="border-t">
      {Array.from({ length: cols }).map((_, i) => (
        <td key={i} className="px-4 py-3">
          <Skeleton className={`h-4 ${i === 0 ? 'w-32' : 'w-16'}`} />
        </td>
      ))}
    </tr>
  );
}

export function TableSkeleton({ rows = 4, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div
      className="rounded-xl border overflow-hidden"
      style={{ borderColor: 'var(--border)' }}
    >
      <table className="w-full text-sm">
        <thead>
          <tr style={{ backgroundColor: 'var(--bg-card)' }}>
            {Array.from({ length: cols }).map((_, i) => (
              <th key={i} className="text-left px-4 py-3">
                <Skeleton className="h-3 w-20" />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: rows }).map((_, i) => (
            <TableRowSkeleton key={i} cols={cols} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RingSkeleton() {
  return (
    <div className="flex flex-col items-center gap-2">
      <Skeleton variant="circle" className="h-[140px] w-[140px]" />
    </div>
  );
}
