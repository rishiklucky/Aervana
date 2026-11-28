import { apiClient } from './client';

export async function fetchTodayActionPlan({ lat, lon, locationName } = {}) {
  const params = {};
  if (typeof lat === 'number') params.lat = lat;
  if (typeof lon === 'number') params.lon = lon;
  if (locationName) params.location_name = locationName;
  const { data } = await apiClient.get('/action-plan/today', { params });
  return data;
}

export async function refreshActionPlan({ lat, lon, locationName } = {}) {
  const params = {};
  if (typeof lat === 'number') params.lat = lat;
  if (typeof lon === 'number') params.lon = lon;
  if (locationName) params.location_name = locationName;
  const { data } = await apiClient.post('/action-plan/refresh', null, { params });
  return data;
}

export async function updateActionStatus(planId, actionId, status) {
  const { data } = await apiClient.patch(`/action-plan/${planId}/actions/${actionId}`, {
    status,
  });
  return data;
}

export async function explainPlanAction(planId, actionId) {
  const { data } = await apiClient.post(`/action-plan/${planId}/actions/${actionId}/explain`);
  return data;
}

export async function fetchActionPlanHistory(limit = 14) {
  const { data } = await apiClient.get('/action-plan/history', { params: { limit } });
  return data;
}
