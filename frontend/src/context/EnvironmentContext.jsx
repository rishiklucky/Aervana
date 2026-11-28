import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchCurrentEnvironment } from '../api/environmentApi';
import { useAuth } from './AuthContext';

const EnvironmentContext = createContext(null);

export function EnvironmentProvider({ children }) {
  const { isAuthenticated, user } = useAuth();
  const [snapshot, setSnapshot] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const activeLoc = user?.active_location;
  const lat = activeLoc?.lat;
  const lon = activeLoc?.lon;
  const locationName = activeLoc?.name;

  const loadEnvironment = useCallback(
    async ({ refresh = false } = {}) => {
      if (!isAuthenticated) {
        setSnapshot(null);
        setError('');
        return;
      }
      setLoading(true);
      setError('');
      try {
        const data = await fetchCurrentEnvironment({
          lat: typeof lat === 'number' ? lat : undefined,
          lon: typeof lon === 'number' ? lon : undefined,
          locationName,
          refresh,
        });
        setSnapshot(data);
      } catch (err) {
        setError(err?.message || 'Unable to load live air quality and weather telemetry.');
      } finally {
        setLoading(false);
      }
    },
    [isAuthenticated, lat, lon, locationName]
  );

  useEffect(() => {
    if (!isAuthenticated) {
      setSnapshot(null);
      setError('');
      return;
    }
    loadEnvironment({ refresh: false });
  }, [isAuthenticated, loadEnvironment]);

  return (
    <EnvironmentContext.Provider
      value={{
        snapshot,
        loading,
        error,
        refreshEnvironment: () => loadEnvironment({ refresh: true }),
      }}
    >
      {children}
    </EnvironmentContext.Provider>
  );
}

export function useEnvironment() {
  const ctx = useContext(EnvironmentContext);
  if (!ctx) {
    throw new Error('useEnvironment must be used within EnvironmentProvider');
  }
  return ctx;
}
