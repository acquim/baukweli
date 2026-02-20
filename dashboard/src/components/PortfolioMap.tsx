import { useEffect, useRef } from 'react';
import { MapContainer, TileLayer, CircleMarker, Popup, useMap } from 'react-leaflet';
import type { CircleMarker as LeafletCircleMarker } from 'leaflet';
import type { MapBuilding } from '@/types/api';
import { getRiskColor, formatCategory, formatTimeAgo } from '@/lib/utils';

export type ActiveFilter = 'buildings' | 'open_tickets' | 'ghost_tickets' | 'avg_risk' | null;

interface PortfolioMapProps {
  buildings: MapBuilding[];
  activeFilter?: ActiveFilter;
  focusBuildingId?: string | null;
  onFocusComplete?: () => void;
}

function FlyToBuilding({
  buildingId,
  buildings,
  markerRefs,
  onComplete,
}: {
  buildingId: string | null | undefined;
  buildings: MapBuilding[];
  markerRefs: React.MutableRefObject<Map<string, LeafletCircleMarker>>;
  onComplete?: () => void;
}) {
  const map = useMap();

  useEffect(() => {
    if (!buildingId) return;

    const building = buildings.find((b) => b.id === buildingId);
    if (!building || building.latitude == null || building.longitude == null) return;

    map.flyTo([building.latitude, building.longitude], 16, { duration: 1.2 });

    // Open the popup after the fly animation completes
    const timer = setTimeout(() => {
      const marker = markerRefs.current.get(buildingId);
      if (marker) {
        marker.openPopup();
      }
      onComplete?.();
    }, 1300);

    return () => clearTimeout(timer);
  }, [buildingId, buildings, map, markerRefs, onComplete]);

  return null;
}

export function PortfolioMap({ buildings, activeFilter, focusBuildingId, onFocusComplete }: PortfolioMapProps) {
  const validBuildings = buildings.filter((b) => b.latitude != null && b.longitude != null);
  const markerRefs = useRef<Map<string, LeafletCircleMarker>>(new Map());

  function getMarkerOpacity(b: MapBuilding): number {
    if (activeFilter === 'buildings') {
      return b.risk_score > 70 ? 0.8 : 0.12;
    }
    if (activeFilter === 'ghost_tickets') {
      return b.ghost_ticket_count > 0 ? 0.8 : 0.12;
    }
    return 0.7;
  }

  function getMarkerClassName(b: MapBuilding): string | undefined {
    if (activeFilter === 'ghost_tickets' && b.ghost_ticket_count > 0) {
      return 'ghost-marker';
    }
    return undefined;
  }

  return (
    <div
      className="rounded-xl border overflow-hidden h-[300px] md:h-[420px]"
      style={{
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.2s both',
      }}
    >
      <MapContainer
        center={[52.52, 13.405]}
        zoom={12}
        style={{ height: '100%', width: '100%' }}
        scrollWheelZoom={true}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FlyToBuilding
          buildingId={focusBuildingId}
          buildings={validBuildings}
          markerRefs={markerRefs}
          onComplete={onFocusComplete}
        />
        {validBuildings.map((b) => (
          <CircleMarker
            key={b.id}
            ref={(ref) => {
              if (ref) {
                markerRefs.current.set(b.id, ref);
              } else {
                markerRefs.current.delete(b.id);
              }
            }}
            center={[b.latitude!, b.longitude!]}
            radius={Math.max(8, Math.min(20, b.open_ticket_count * 4 + 6))}
            pathOptions={{
              color: getRiskColor(b.risk_score),
              fillColor: getRiskColor(b.risk_score),
              fillOpacity: getMarkerOpacity(b),
              weight: 2,
              className: getMarkerClassName(b),
            }}
          >
            <Popup>
              <div style={{ color: '#111B26', minWidth: 200 }}>
                <strong>{b.erp_id}</strong>
                <br />
                <span style={{ fontSize: 12 }}>{b.address}</span>

                {b.ghost_ticket_count > 0 && (
                  <div style={{
                    marginTop: 4,
                    padding: '2px 6px',
                    borderRadius: 4,
                    backgroundColor: 'rgba(255,59,48,0.1)',
                    color: '#FF3B30',
                    fontSize: 10,
                    fontWeight: 600,
                    display: 'inline-block',
                  }}>
                    Recurring Issues
                  </div>
                )}

                <hr style={{ margin: '6px 0', borderColor: '#ccc' }} />
                <div style={{ fontSize: 12 }}>
                  Risk: <strong>{b.risk_score}</strong><br />
                  Open tickets: <strong>{b.open_ticket_count}</strong><br />
                  Ghost tickets: <strong>{b.ghost_ticket_count}</strong><br />
                  {b.top_category && <>Top issue: <strong>{formatCategory(b.top_category)}</strong><br /></>}
                  <span style={{ color: '#666', fontStyle: 'italic' }}>
                    Last inspected: {formatTimeAgo(b.last_inspection_date)}
                  </span>
                </div>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
