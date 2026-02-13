import { AlertTriangle, RefreshCw } from 'lucide-react';

interface ErrorFallbackProps {
  message?: string;
  onRetry?: () => void;
}

export function ErrorFallback({
  message = 'Something went wrong loading this data.',
  onRetry,
}: ErrorFallbackProps) {
  return (
    <div
      className="rounded-xl border p-8 flex flex-col items-center gap-4 text-center"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.3s ease-out',
      }}
    >
      <div
        className="p-3 rounded-full"
        style={{ backgroundColor: 'rgba(248, 113, 113, 0.15)' }}
      >
        <AlertTriangle size={24} style={{ color: 'var(--danger)' }} />
      </div>
      <div>
        <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
          Failed to load
        </p>
        <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
          {message}
        </p>
      </div>
      {onRetry && (
        <button
          onClick={onRetry}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors cursor-pointer"
          style={{
            backgroundColor: 'rgba(79, 140, 255, 0.15)',
            color: 'var(--accent)',
            border: '1px solid var(--accent)',
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.backgroundColor = 'rgba(79, 140, 255, 0.25)';
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.backgroundColor = 'rgba(79, 140, 255, 0.15)';
          }}
        >
          <RefreshCw size={14} />
          Try again
        </button>
      )}
    </div>
  );
}
