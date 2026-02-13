import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet';
import type { MapBuilding } from '@/types/api';
import { getRiskColor, formatCategory } from '@/lib/utils';

interface PortfolioMapProps {
  buildings: MapBuilding[];
}

export function PortfolioMap({ buildings }: PortfolioMapProps) {
  const validBuildings = buildings.filter((b) => b.latitude != null && b.longitude != null);

  return (
    <div
      className="rounded-xl border overflow-hidden"
      style={{ borderColor: 'var(--border)', height: 420 }}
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
        {validBuildings.map((b) => (
          <CircleMarker
            key={b.id}
            center={[b.latitude!, b.longitude!]}
            radius={Math.max(8, Math.min(20, b.open_ticket_count * 4 + 6))}
            pathOptions={{
              color: getRiskColor(b.risk_score),
              fillColor: getRiskColor(b.risk_score),
              fillOpacity: 0.7,
              weight: 2,
            }}
          >
            <Popup>
              <div style={{ color: '#1a1a2e', minWidth: 180 }}>
                <strong>{b.erp_id}</strong>
                <br />
                <span style={{ fontSize: 12 }}>{b.address}</span>
                <hr style={{ margin: '6px 0', borderColor: '#ccc' }} />
                <div style={{ fontSize: 12 }}>
                  Risk: <strong>{b.risk_score}</strong><br />
                  Open tickets: <strong>{b.open_ticket_count}</strong><br />
                  Ghost tickets: <strong>{b.ghost_ticket_count}</strong><br />
                  {b.top_category && <>Top issue: <strong>{formatCategory(b.top_category)}</strong></>}
                </div>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
