import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import * as authApi from '../api/authApi';
import {
  fetchBootstrapMeta,
  fetchHealth,
  getAuthToken,
  registerUnauthorizedHandler,
  setAuthToken,
} from '../api/client';
import * as profileApi from '../api/profileApi';
import { buildLocationObject } from '../utils/profileOptions';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [familyProfile, setFamilyProfile] = useState(null);
  const [preferences, setPreferences] = useState(null);
  const [isAuthLoading, setIsAuthLoading] = useState(true);
  const [authNotice, setAuthNotice] = useState('');
  const [backendState, setBackendState] = useState({
    status: 'checking',
    data: null,
    meta: null,
    error: null,
  });

  const clearSessionState = useCallback((notice = '') => {
    setAuthToken(null);
    setUser(null);
    setFamilyProfile(null);
    setPreferences(null);
    if (notice) setAuthNotice(notice);
  }, []);

  const refreshBackendStatus = useCallback(async () => {
    setBackendState((prev) => ({ ...prev, status: 'checking', error: null }));
    try {
      const [health, meta] = await Promise.all([fetchHealth(), fetchBootstrapMeta()]);
      setBackendState({ status: 'connected', data: health, meta, error: null });
    } catch (err) {
      setBackendState({
        status: 'offline',
        data: null,
        meta: null,
        error: err?.message || 'Backend connection unavailable.',
      });
    }
  }, []);

  const hydrateSession = useCallback(async () => {
    const token = getAuthToken();
    if (!token) {
      setIsAuthLoading(false);
      return;
    }
    setIsAuthLoading(true);
    try {
      const bundle = await authApi.fetchCurrentSession();
      setUser(bundle.user);
      setFamilyProfile(bundle.family_profile);
      setPreferences(bundle.preferences);
    } catch {
      clearSessionState();
    } finally {
      setIsAuthLoading(false);
    }
  }, [clearSessionState]);

  useEffect(() => {
    registerUnauthorizedHandler((msg) => {
      clearSessionState(msg);
    });
    refreshBackendStatus();
    hydrateSession();
    return () => registerUnauthorizedHandler(null);
  }, [clearSessionState, hydrateSession, refreshBackendStatus]);

  const register = async (payload) => {
    setAuthNotice('');
    const authRes = await authApi.registerUser(payload);
    setAuthToken(authRes.access_token);
    const bundle = await authApi.fetchCurrentSession();
    setUser(bundle.user);
    setFamilyProfile(bundle.family_profile);
    setPreferences(bundle.preferences);
    return bundle;
  };

  const login = async (payload) => {
    setAuthNotice('');
    const authRes = await authApi.loginUser(payload);
    setAuthToken(authRes.access_token);
    const bundle = await authApi.fetchCurrentSession();
    setUser(bundle.user);
    setFamilyProfile(bundle.family_profile);
    setPreferences(bundle.preferences);
    return bundle;
  };

  const logout = async () => {
    try {
      if (getAuthToken()) {
        await authApi.logoutUser();
      }
    } catch {
      // Clear local session regardless of network failure
    } finally {
      clearSessionState('');
    }
  };

  const updateAccount = async (payload) => {
    const updatedUser = await profileApi.updateAccountProfile(payload);
    setUser(updatedUser);
    if (payload.active_location && familyProfile) {
      setFamilyProfile((prev) => (prev ? { ...prev, location: updatedUser.active_location } : prev));
    }
    return updatedUser;
  };

  const updateLocation = async (locationNameOrObj) => {
    const locObj = buildLocationObject(locationNameOrObj);
    return updateAccount({ active_location: locObj });
  };

  const saveFamilyProfile = async (payload) => {
    const saved = await profileApi.saveFamilyProfile(payload);
    setFamilyProfile(saved);
    setUser((prev) =>
      prev
        ? {
            ...prev,
            active_location: saved.location,
            onboarding_completed: payload.complete_onboarding ? true : prev.onboarding_completed,
          }
        : prev
    );
    return saved;
  };

  const saveUserPreferences = async (payload) => {
    const saved = await profileApi.savePreferences(payload);
    setPreferences(saved);
    return saved;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        familyProfile,
        preferences,
        isAuthenticated: Boolean(user),
        isAuthLoading,
        authNotice,
        clearAuthNotice: () => setAuthNotice(''),
        backendState,
        refreshBackendStatus,
        register,
        login,
        logout,
        updateAccount,
        updateLocation,
        saveFamilyProfile,
        saveUserPreferences,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
}
