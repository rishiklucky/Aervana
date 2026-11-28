import { apiClient } from './client';

export async function fetchCommunityOverview() {
  const { data } = await apiClient.get('/community/overview');
  return data;
}

export async function joinCommunityChallenge(challengeId) {
  const { data } = await apiClient.post(`/community/challenges/${challengeId}/join`);
  return data;
}

export async function leaveCommunityChallenge(challengeId) {
  const { data } = await apiClient.post(`/community/challenges/${challengeId}/leave`);
  return data;
}

export async function recordChallengeProgress(challengeId, increment = 1, note) {
  const payload = { increment };
  if (note) payload.note = note;
  const { data } = await apiClient.post(`/community/challenges/${challengeId}/progress`, payload);
  return data;
}

export async function createSustainabilityLog(payload) {
  const { data } = await apiClient.post('/community/logs', payload);
  return data;
}

export async function createPersonalGoal(payload) {
  const { data } = await apiClient.post('/community/goals', payload);
  return data;
}

export async function updatePersonalGoalProgress(goalId, payload) {
  const { data } = await apiClient.patch(`/community/goals/${goalId}`, payload);
  return data;
}

export async function deletePersonalGoal(goalId) {
  await apiClient.delete(`/community/goals/${goalId}`);
}
