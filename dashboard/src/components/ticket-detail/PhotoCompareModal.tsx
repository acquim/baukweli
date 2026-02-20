import { useState } from 'react';
import { X, ChevronLeft, ChevronRight } from 'lucide-react';

interface PhotoCompareModalProps {
  olderDate: string;
  newerDate: string;
  olderPhotos: string[];
  newerPhotos: string[];
  onClose: () => void;
}

function PhotoCarousel({ photos, label }: { photos: string[]; label: string }) {
  const [idx, setIdx] = useState(0);
  const hasPrev = idx > 0;
  const hasNext = idx < photos.length - 1;

  return (
    <div className="flex-1 flex flex-col items-center gap-2">
      <span className="text-xs font-medium" style={{ color: 'var(--text-muted)' }}>
        {label}
      </span>
      <div className="relative w-full flex items-center justify-center" style={{ minHeight: 280 }}>
        {hasPrev && (
          <button
            onClick={() => setIdx(idx - 1)}
            className="absolute left-1 z-10 p-1.5 rounded-full cursor-pointer"
            style={{ backgroundColor: 'rgba(0,0,0,0.5)', color: '#fff', border: 'none' }}
          >
            <ChevronLeft size={16} />
          </button>
        )}
        <img
          src={photos[idx]}
          alt={`${label} ${idx + 1}`}
          className="max-h-72 max-w-full rounded-lg object-contain"
        />
        {hasNext && (
          <button
            onClick={() => setIdx(idx + 1)}
            className="absolute right-1 z-10 p-1.5 rounded-full cursor-pointer"
            style={{ backgroundColor: 'rgba(0,0,0,0.5)', color: '#fff', border: 'none' }}
          >
            <ChevronRight size={16} />
          </button>
        )}
      </div>
      <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
        {idx + 1} / {photos.length}
      </span>
    </div>
  );
}

export function PhotoCompareModal({
  olderDate,
  newerDate,
  olderPhotos,
  newerPhotos,
  onClose,
}: PhotoCompareModalProps) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ backgroundColor: 'rgba(0,0,0,0.8)', animation: 'fadeIn 0.2s ease-out' }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        className="rounded-xl border p-6 max-w-4xl w-full max-h-[90vh] overflow-auto"
        style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
      >
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
            Photo Comparison
          </h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg cursor-pointer"
            style={{ color: 'var(--text-muted)', backgroundColor: 'rgba(255,255,255,0.05)', border: 'none' }}
          >
            <X size={18} />
          </button>
        </div>

        <div className="flex gap-6">
          <PhotoCarousel photos={olderPhotos} label={`Before — ${olderDate}`} />
          <div className="w-px self-stretch" style={{ backgroundColor: 'var(--border)' }} />
          <PhotoCarousel photos={newerPhotos} label={`After — ${newerDate}`} />
        </div>
      </div>
    </div>
  );
}
