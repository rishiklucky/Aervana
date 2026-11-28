import { apiClient } from './client';

export async function updateAccountProfile(payload) {
  const { data } = await apiClient.patch('/profile/me', payload);
  return data;
}

export async function fetchFamilyProfile() {
  const { data } = await apiClient.get('/profile/family');
  return data;
}

export async function saveFamilyProfile(payload) {
  const { data } = await apiClient.put('/profile/family', payload);
  return data;
}

export async function fetchPreferences() {
  const { data } = await apiClient.get('/profile/preferences');
  return data;
}

export async function savePreferences(payload) {
  const { data } = await apiClient.put('/profile/preferences', payload);
  return data;
}
