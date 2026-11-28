import { apiClient } from './client';

const AI_TIMEOUT_MS = 45000;

export async function fetchAiSuggestions() {
  const { data } = await apiClient.get('/ai/suggestions', { timeout: AI_TIMEOUT_MS });
  return data;
}

export async function fetchConversations(limit = 25) {
  const { data } = await apiClient.get('/ai/conversations', { params: { limit } });
  return data;
}

export async function createConversation(title) {
  const payload = title ? { title } : {};
  const { data } = await apiClient.post('/ai/conversations', payload);
  return data;
}

export async function fetchConversationDetail(conversationId) {
  const { data } = await apiClient.get(`/ai/conversations/${conversationId}`, {
    timeout: AI_TIMEOUT_MS,
  });
  return data;
}

export async function renameConversation(conversationId, title) {
  const { data } = await apiClient.patch(`/ai/conversations/${conversationId}`, { title });
  return data;
}

export async function deleteConversation(conversationId) {
  await apiClient.delete(`/ai/conversations/${conversationId}`);
}

export async function sendAiChatMessage({ conversationId, message, lat, lon, locationName }) {
  const payload = { message };
  if (conversationId) payload.conversation_id = conversationId;
  if (typeof lat === 'number') payload.lat = lat;
  if (typeof lon === 'number') payload.lon = lon;
  if (locationName) payload.location_name = locationName;

  const { data } = await apiClient.post('/ai/chat', payload, {
    timeout: AI_TIMEOUT_MS,
  });
  return data;
}
