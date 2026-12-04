// Leaflet + OpenStreetMap campus map. CircleMarkers avoid needing marker image assets.
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import { useEffect } from "react";

export const CAMPUS_CENTER = [27.605, 77.595];

function ClickToPick({ onPick }) {
  useMapEvents({ click: (event) => onPick?.({ latitude: event.latlng.lat, longitude: event.latlng.lng }) });
  return null;
}

function Recenter({ center }) {
  const map = useMap();
  useEffect(() => {
    if (center) map.setView(center, map.getZoom(), { animate: true });
  }, [center?.[0], center?.[1]]); // eslint-disable-line react-hooks/exhaustive-deps
  return null;
}

/**
 * markers: [{ id, latitude, longitude, color, radius, label, popup }]
 * picked:  { latitude, longitude } - the user's chosen point
 */
export default function CampusMap({ markers = [], picked, onPick, center, zoom = 17, className = "" }) {
  const view = center || (picked ? [picked.latitude, picked.longitude] : CAMPUS_CENTER);
  return (
    <div className={`map ${className}`}>
      <MapContainer center={view} zoom={zoom} style={{ height: "100%", width: "100%" }} scrollWheelZoom>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        {onPick && <ClickToPick onPick={onPick} />}
        {picked && <Recenter center={[picked.latitude, picked.longitude]} />}
        {markers
          .filter((m) => m.latitude != null && m.longitude != null)
          .map((m) => (
            <CircleMarker
              key={m.id}
              center={[m.latitude, m.longitude]}
              radius={m.radius || 8}
              pathOptions={{ color: "#fff", weight: 2, fillColor: m.color || "#3757d6", fillOpacity: m.opacity ?? 0.85 }}
              eventHandlers={m.onClick ? { click: m.onClick } : undefined}
            >
              {m.label && <Tooltip>{m.label}</Tooltip>}
              {m.popup && <Popup>{m.popup}</Popup>}
            </CircleMarker>
          ))}
        {picked && (
          <CircleMarker center={[picked.latitude, picked.longitude]} radius={11}
            pathOptions={{ color: "#fff", weight: 3, fillColor: "#3757d6", fillOpacity: 1 }}>
            <Tooltip permanent direction="top" offset={[0, -10]}>Problem location</Tooltip>
          </CircleMarker>
        )}
      </MapContainer>
    </div>
  );
}
