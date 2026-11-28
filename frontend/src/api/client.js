import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const serverError = error?.response?.data?.error;
    const normalizedMessage =
      serverError?.message ||
      error?.message ||
      'Unable to reach the Aervana service right now.';

    return Promise.reject({
      status: error?.response?.status || 0,
      code: serverError?.code || 'NETWORK_ERROR',
      message: normalizedMessage,
      details: serverError?.details || null,
    });
  }
);

export async function fetchHealth() {
  const { data } = await apiClient.get('/health');
  return data;
}

export async function fetchBootstrapMeta() {
  const { data } = await apiClient.get('/meta/bootstrap');
  return data;
}
