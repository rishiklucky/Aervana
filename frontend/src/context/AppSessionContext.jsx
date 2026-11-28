import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchBootstrapMeta, fetchHealth } from '../api/client';

const AppSessionContext = createContext(null);

const DEFAULT_PROFILE = {
  fullName: 'Rishik',
  email: 'rishik@example.com',
  location: {
    name: 'South Delhi · Hauz Khas',
    city: 'New Delhi',
    zone: 'Hauz Khas',
  },
  householdSize: 4,
  sensitivities: ['Children (Ages 6–10)', 'Older Adults (65+)'],
  hasHepaPurifier: true,
  hasKitchenExhaust: true,
  commuteMode: 'Petrol car',
  dailyDistanceKm: 18,
  onboardingCompleted: false,
};

export function AppSessionProvider({ children }) {
  const [profile, setProfile] = useState(DEFAULT_PROFILE);
  const [backendState, setBackendState] = useState({
    status: 'checking',
    data: null,
    meta: null,
    error: null,
  });

  const refreshBackendStatus = useCallback(async () => {
    setBackendState((prev) => ({ ...prev, status: 'checking', error: null }));
    try {
      const [health, meta] = await Promise.all([fetchHealth(), fetchBootstrapMeta()]);
      setBackendState({
        status: 'connected',
        data: health,
        meta,
        error: null,
      });
    } catch (err) {
      setBackendState({
        status: 'offline',
        data: null,
        meta: null,
        error: err?.message || 'Backend connection unavailable.',
      });
    }
  }, []);

  useEffect(() => {
    refreshBackendStatus();
  }, [refreshBackendStatus]);

  const updateLocation = (nextLocationName) => {
    setProfile((prev) => ({
      ...prev,
      location: {
        ...prev.location,
        name: nextLocationName,
      },
    }));
  };

  const updateProfile = (partial) => {
    setProfile((prev) => ({ ...prev, ...partial }));
  };

  return (
    <AppSessionContext.Provider
      value={{
        profile,
        updateProfile,
        updateLocation,
        backendState,
        refreshBackendStatus,
      }}
    >
      {children}
    </AppSessionContext.Provider>
  );
}

export function useAppSession() {
  const context = useContext(AppSessionContext);
  if (!context) {
    throw new Error('useAppSession must be used within AppSessionProvider');
  }
  return context;
}
