import { apiClient } from './client';

const AI_TIMEOUT_MS = 45000;

export async function fetchSimulatorMethodology() {
  const { data } = await apiClient.get('/simulator/methodology');
  return data;
}

export async function calculateImpactSimulation(payload) {
  const { data } = await apiClient.post('/simulator/calculate', payload);
  return data;
}

export async function fetchSimulationHistory(limit = 20) {
  const { data } = await apiClient.get('/simulator/history', { params: { limit } });
  return data;
}

export async function deleteSimulation(simulationId) {
  await apiClient.delete(`/simulator/${simulationId}`);
}

export async function explainSimulation(simulationId) {
  const { data } = await apiClient.post(`/simulator/${simulationId}/explain`, null, {
    timeout: AI_TIMEOUT_MS,
  });
  return data;
}
