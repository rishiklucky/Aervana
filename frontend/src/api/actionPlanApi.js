import { apiClient } from './client';

const AI_REQUEST_TIMEOUT_MS = 45000;

export async function fetchTodayActionPlan({ lat, lon, locationName } = {}) {
  const params = {};
  if (typeof lat === 'number') params.lat = lat;
  if (typeof lon === 'number') params.lon = lon;
  if (locationName) params.location_name = locationName;
  const { data } = await apiClient.get('/action-plan/today', {
    params,
    timeout: AI_REQUEST_TIMEOUT_MS,
  });
  return data;
}

export async function refreshActionPlan({ lat, lon, locationName } = {}) {
  const params = {};
  if (typeof lat === 'number') params.lat = lat;
  if (typeof lon === 'number') params.lon = lon;
  if (locationName) params.location_name = locationName;
  const { data } = await apiClient.post('/action-plan/refresh', null, {
    params,
    timeout: AI_REQUEST_TIMEOUT_MS,
  });
  return data;
}

export async function updateActionStatus(planId, actionId, status) {
  const { data } = await apiClient.patch(`/action-plan/${planId}/actions/${actionId}`, {
    status,
  });
  return data;
}

export async function explainPlanAction(planId, actionId) {
  const { data } = await apiClient.post(
    `/action-plan/${planId}/actions/${actionId}/explain`,
    null,
    { timeout: AI_REQUEST_TIMEOUT_MS }
  );
  return data;
}

export async function fetchActionPlanHistory(limit = 14) {
  const { data } = await apiClient.get('/action-plan/history', { params: { limit } });
  return data;
}
