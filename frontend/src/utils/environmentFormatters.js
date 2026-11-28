export const SEVERITY_HEX = {
  good: '#1E6F56',
  moderate: '#E9AA4A',
  sensitive: '#E57B43',
  unhealthy: '#D9534F',
  info: '#4D7B8A',
};

export function formatTemperature(tempC, unit = 'celsius') {
  if (tempC === null || tempC === undefined || Number.isNaN(Number(tempC))) {
    return { value: '—', unit: unit === 'fahrenheit' ? '°F' : '°C' };
  }
  const c = Number(tempC);
  if (unit === 'fahrenheit') {
    return { value: ((c * 9) / 5 + 32).toFixed(1), unit: '°F' };
  }
  return { value: c.toFixed(1), unit: '°C' };
}

export function formatFreshness(minutes, isStale = false) {
  if (minutes === null || minutes === undefined) return 'Timestamp unavailable';
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return isStale ? `Stale · ${hours}h ago` : `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return isStale ? `Stale · ${days}d ago` : `${days}d ago`;
}

export function formatLocalTime(isoTimestamp) {
  if (!isoTimestamp) return 'Unavailable';
  const dt = new Date(isoTimestamp);
  if (Number.isNaN(dt.getTime())) return 'Unavailable';
  return dt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

export function getStationSeverity(station) {
  const pm25 = station?.measurements?.find((m) => m.parameter === 'pm25');
  if (!pm25 || pm25.is_stale) return 'info';
  const v = Number(pm25.value);
  if (v <= 9.0) return 'good';
  if (v <= 35.4) return 'moderate';
  if (v <= 55.4) return 'sensitive';
  return 'unhealthy';
}
