import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';
const TOKEN_STORAGE_KEY = 'aervana_access_token';

let unauthorizedHandler = null;

export function getAuthToken() {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors in restricted contexts
  }
}

export function registerUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    config.headers = config.headers || {};
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status || 0;
    const serverError = error?.response?.data?.error;
    const reqUrl = error?.config?.url || '';

    if (
      status === 401 &&
      !reqUrl.includes('/auth/login') &&
      !reqUrl.includes('/auth/register') &&
      typeof unauthorizedHandler === 'function'
    ) {
      unauthorizedHandler(serverError?.message || 'Your session expired. Please sign in again.');
    }

    const normalizedMessage =
      serverError?.message ||
      error?.message ||
      'Unable to reach the Aervana service right now.';

    return Promise.reject({
      status,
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
