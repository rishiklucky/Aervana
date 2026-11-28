import { apiClient } from './client';

export async function fetchCurrentEnvironment({ lat, lon, locationName, refresh = false } = {}) {
  const params = {};
  if (typeof lat === 'number') params.lat = lat;
  if (typeof lon === 'number') params.lon = lon;
  if (locationName) params.location_name = locationName;
  if (refresh) params.refresh = true;
  const { data } = await apiClient.get('/environment/current', { params });
  return data;
}

export async function fetchNearbyStations({ lat, lon, radiusKm = 25, locationName } = {}) {
  const params = { radius_km: radiusKm };
  if (typeof lat === 'number') params.lat = lat;
  if (typeof lon === 'number') params.lon = lon;
  if (locationName) params.location_name = locationName;
  const { data } = await apiClient.get('/environment/stations', { params });
  return data;
}

export async function searchLocations(query) {
  const { data } = await apiClient.get('/locations/search', { params: { q: query } });
  return data;
}

export async function fetchAqiMethodology() {
  const { data } = await apiClient.get('/meta/aqi-methodology');
  return data;
}
