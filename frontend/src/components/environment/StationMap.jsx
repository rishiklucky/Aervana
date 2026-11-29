import 'leaflet/dist/leaflet.css';
import { MapPin } from 'lucide-react';
import { useEffect } from 'react';
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet';
import {
  SEVERITY_HEX,
  formatFreshness,
  formatLocalTime,
  getStationSeverity,
} from '../../utils/environmentFormatters';
import Card from '../common/Card';
import StatusBadge from '../common/StatusBadge';

function MapViewportSync({ center }) {
  const map = useMap();
  useEffect(() => {
    if (Array.isArray(center) && Number.isFinite(center[0]) && Number.isFinite(center[1])) {
      map.setView(center, map.getZoom(), { animate: true });
    }
  }, [center, map]);
  return null;
}

export default function StationMap({
  lat = 28.5494,
  lon = 77.2001,
  locationName = 'Selected Zone',
  stations = [],
  openaqStatus,
  openaqMessage,
}) {
  const validStations = (stations || []).filter(
    (st) =>
      typeof st.lat === 'number' &&
      typeof st.lon === 'number' &&
      Number.isFinite(st.lat) &&
      Number.isFinite(st.lon) &&
      st.lat >= -90 &&
      st.lat <= 90 &&
      st.lon >= -180 &&
      st.lon <= 180
  );

  const center = [lat, lon];

  return (
    <Card className="flex flex-col justify-between gap-md min-w-0">
      <div className="flex items-center justify-between gap-sm flex-wrap">
        <div className="min-w-0">
          <h2 className="font-title text-title-lg text-on-surface">Nearby Monitoring Stations</h2>
          <p className="font-body text-body-sm text-on-surface-variant">
            {validStations.length > 0
              ? `${validStations.length} real OpenAQ v3 station(s) plotted near ${locationName}`
              : openaqMessage || 'OpenStreetMap reference view — no OpenAQ station markers available'}
          </p>
        </div>
        <StatusBadge
          tone={validStations.length > 0 ? 'good' : 'info'}
          label={validStations.length > 0 ? 'OpenAQ v3 Live' : 'No Station Markers'}
          showIcon={false}
        />
      </div>

      <div
        role="region"
        aria-label={`Interactive air quality monitoring map near ${locationName}`}
        className="relative h-64 sm:h-72 w-full rounded-lg overflow-hidden border border-outline-variant bg-surface z-0"
      >
        <MapContainer
          center={center}
          zoom={11}
          scrollWheelZoom={false}
          className="h-full w-full z-0"
        >
          <MapViewportSync center={center} />
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <Circle
            center={center}
            radius={2500}
            pathOptions={{
              color: '#123C32',
              fillColor: '#1E6F56',
              fillOpacity: 0.08,
              weight: 1.5,
              dashArray: '4 4',
            }}
          />

          {validStations.map((station) => {
            const sev = getStationSeverity(station);
            const fillColor = SEVERITY_HEX[sev] || SEVERITY_HEX.info;
            return (
              <CircleMarker
                key={station.station_id}
                center={[station.lat, station.lon]}
                radius={9}
                pathOptions={{
                  color: '#FFFFFF',
                  weight: 2,
                  fillColor,
                  fillOpacity: 0.92,
                }}
              >
                <Popup>
                  <div className="min-w-[190px] max-w-[240px] flex flex-col gap-1 text-on-surface">
                    <strong className="font-title text-title-md">{station.name}</strong>
                    <span className="text-body-sm text-on-surface-variant">
                      {station.provider} · {station.distance_km} km away
                    </span>
                    <div className="border-t border-outline-variant pt-1 mt-1 flex flex-col gap-0.5">
                      {station.measurements.length > 0 ? (
                        station.measurements.slice(0, 4).map((m) => (
                          <div key={m.parameter} className="flex justify-between gap-2 text-body-sm">
                            <span>{m.display_name}</span>
                            <span className="font-mono">
                              {m.value} {m.unit}
                            </span>
                          </div>
                        ))
                      ) : (
                        <span className="text-body-sm text-on-surface-variant">
                          No recent pollutant readings
                        </span>
                      )}
                    </div>
                    {station.last_updated ? (
                      <span className="text-[11px] text-on-surface-variant">
                        Updated {formatLocalTime(station.last_updated)}
                      </span>
                    ) : null}
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}
        </MapContainer>

        {validStations.length === 0 ? (
          <div className="pointer-events-none absolute bottom-3 left-3 right-3 z-[400] glass-surface border border-outline-variant rounded-md px-md py-sm flex items-center gap-xs">
            <MapPin className="w-4 h-4 text-information-blue shrink-0" aria-hidden="true" />
            <span className="font-body text-body-sm text-on-surface">
              {openaqStatus === 'api_key_required'
                ? 'Configure OPENAQ_API_KEY in backend/.env to display verified monitoring station pins.'
                : openaqMessage}
            </span>
          </div>
        ) : null}
      </div>

      {/* Station List Table/Chips */}
      {validStations.length > 0 ? (
        <div
          role="list"
          aria-label="Nearby monitoring stations summary"
          className="grid grid-cols-1 sm:grid-cols-2 gap-sm"
        >
          {validStations.slice(0, 4).map((st) => {
            const pm25 = st.measurements.find((m) => m.parameter === 'pm25');
            return (
              <div
                key={st.station_id}
                role="listitem"
                className="p-sm rounded-md bg-surface border border-outline-variant flex items-center justify-between gap-sm min-w-0"
              >
                <div className="flex flex-col min-w-0">
                  <span className="font-title text-title-md text-on-surface truncate">
                    {st.name}
                  </span>
                  <span className="font-body text-body-sm text-on-surface-variant truncate">
                    {st.provider} · {st.distance_km} km ·{' '}
                    {formatFreshness(
                      pm25?.freshness_minutes,
                      Boolean(pm25?.is_stale)
                    )}
                  </span>
                </div>
                {pm25 ? (
                  <span className="font-mono text-mono-sm text-primary shrink-0 tabular-nums">
                    {pm25.value} {pm25.unit}
                  </span>
                ) : (
                  <span className="font-label text-label-sm text-on-surface-variant shrink-0">
                    No PM2.5
                  </span>
                )}
              </div>
            );
          })}
        </div>
      ) : null}

      <div className="flex items-center justify-between gap-sm text-body-sm text-on-surface-variant flex-wrap">
        <span>Map attribution: © OpenStreetMap contributors · Stations: OpenAQ v3</span>
        <span className="font-mono text-mono-sm">Radius 25 km</span>
      </div>
    </Card>
  );
}
