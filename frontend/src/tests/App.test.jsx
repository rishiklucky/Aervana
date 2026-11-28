import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import { fetchBootstrapMeta, fetchHealth, setAuthToken } from '../api/client';
import * as profileApi from '../api/profileApi';
import { AuthProvider } from '../context/AuthContext';
import AppRouter from '../router';

vi.mock('../api/client', async () => {
  const actual = await vi.importActual('../api/client');
  return {
    ...actual,
    fetchHealth: vi.fn().mockResolvedValue({
      status: 'ok',
      app: 'Aervana',
      version: '0.1.0',
      environment: 'test',
      database: { configured: true, status: 'connected' },
    }),
    fetchBootstrapMeta: vi.fn().mockResolvedValue({
      app: 'Aervana',
      tagline: 'Breathe Better. Live Brighter.',
      phase: 'Phase 2',
      aqi_standard: 'US EPA 40 CFR Part 58 Appendix G',
    }),
  };
});

vi.mock('../api/authApi', () => ({
  registerUser: vi.fn(),
  loginUser: vi.fn(),
  logoutUser: vi.fn().mockResolvedValue({ message: 'Signed out successfully.' }),
  fetchCurrentSession: vi.fn(),
}));

vi.mock('../api/profileApi', () => ({
  updateAccountProfile: vi.fn(),
  fetchFamilyProfile: vi.fn(),
  saveFamilyProfile: vi.fn(),
  fetchPreferences: vi.fn(),
  savePreferences: vi.fn(),
}));

vi.mock('recharts', () => ({
  ResponsiveContainer: ({ children }) => <div style={{ width: 600, height: 240 }}>{children}</div>,
  BarChart: ({ children }) => <div data-testid="recharts-barchart">{children}</div>,
  AreaChart: ({ children }) => <div data-testid="recharts-areachart">{children}</div>,
  Bar: () => null,
  Area: () => null,
  Cell: () => null,
  CartesianGrid: () => null,
  Tooltip: () => null,
  XAxis: () => null,
  YAxis: () => null,
}));

const MOCK_BUNDLE = {
  user: {
    id: 'user-1',
    email: 'rishik@example.com',
    full_name: 'Rishik Sharma',
    active_location: {
      name: 'South Delhi · Hauz Khas',
      city: 'New Delhi',
      zone: 'Hauz Khas',
      country: 'India',
    },
    onboarding_completed: true,
    created_at: '2026-11-28T10:00:00Z',
    updated_at: '2026-11-28T10:00:00Z',
  },
  family_profile: {
    id: 'fam-1',
    user_id: 'user-1',
    location: {
      name: 'South Delhi · Hauz Khas',
      city: 'New Delhi',
      zone: 'Hauz Khas',
      country: 'India',
    },
    family_size: 4,
    age_groups: ['children', 'adults', 'older_adults'],
    home_type: 'apartment',
    work_study_routine: 'hybrid',
    daily_commute: { distance_km: 18, days_per_week: 5, time_window: 'morning_peak' },
    transportation_preference: 'petrol_car',
    outdoor_activity_habits: ['morning_walk'],
    indoor_air_purifier: { available: true, purifier_count: 1, has_kitchen_exhaust: true },
    sustainability_preferences: ['low_emission_commute'],
    updated_at: '2026-11-28T10:00:00Z',
  },
  preferences: {
    id: 'pref-1',
    user_id: 'user-1',
    temperature_unit: 'celsius',
    aqi_standard: 'US_EPA',
    aqi_alert_threshold: 101,
    notifications_enabled: true,
    daily_summary_opt_in: false,
    privacy_minimal_mode: true,
    updated_at: '2026-11-28T10:00:00Z',
  },
};

beforeEach(() => {
  vi.clearAllMocks();
  setAuthToken(null);
});

afterEach(() => {
  cleanup();
  setAuthToken(null);
});

async function renderApp(route) {
  render(
    <AuthProvider>
      <MemoryRouter
        initialEntries={[route]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>
    </AuthProvider>
  );
  await waitFor(() => {
    expect(fetchHealth).toHaveBeenCalled();
    expect(fetchBootstrapMeta).toHaveBeenCalled();
  });
}

describe('Phase 2 Frontend Auth, Protected Routes & Profile Flows', () => {
  it('renders LandingPage with tagline and connected API pill', async () => {
    await renderApp('/');
    expect(
      await screen.findByRole('heading', { name: 'Breathe Better. Live Brighter.' })
    ).toBeInTheDocument();
    expect(await screen.findByText(/API Connected/i)).toBeInTheDocument();
  });

  it('redirects unauthenticated access to protected /dashboard back to /login', async () => {
    await renderApp('/dashboard');
    expect(await screen.findByRole('heading', { name: 'Sign in to Aervana' })).toBeInTheDocument();
  });

  it('allows valid login and loads authenticated dashboard', async () => {
    authApi.loginUser.mockResolvedValue({
      access_token: 'jwt-abc',
      token_type: 'bearer',
      expires_in: 3600,
      user: MOCK_BUNDLE.user,
    });
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    await renderApp('/login');
    fireEvent.change(await screen.findByLabelText(/Email address/i), {
      target: { value: 'rishik@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'CleanAir2026' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));

    expect(
      await screen.findByRole('heading', { level: 1, name: /Good morning, Rishik!/i })
    ).toBeInTheDocument();
  });

  it('displays server rejection on invalid login credentials', async () => {
    authApi.loginUser.mockRejectedValue({ message: 'Invalid email or password.' });

    await renderApp('/login');
    fireEvent.change(await screen.findByLabelText(/Email address/i), {
      target: { value: 'wrong@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'BadPassword1' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Sign In/i }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.');
  });

  it('registers new account and navigates into 4-step Onboarding', async () => {
    const newBundle = {
      ...MOCK_BUNDLE,
      user: { ...MOCK_BUNDLE.user, onboarding_completed: false },
    };
    authApi.registerUser.mockResolvedValue({
      access_token: 'jwt-new',
      token_type: 'bearer',
      expires_in: 3600,
      user: newBundle.user,
    });
    authApi.fetchCurrentSession.mockResolvedValue(newBundle);

    await renderApp('/register');
    fireEvent.change(await screen.findByLabelText(/Full name/i), {
      target: { value: 'Rishik Sharma' },
    });
    fireEvent.change(screen.getByLabelText(/Email address/i), {
      target: { value: 'rishik@example.com' },
    });
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'CleanAir2026' },
    });
    fireEvent.change(screen.getByLabelText(/Confirm password/i), {
      target: { value: 'CleanAir2026' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Create Account/i }));

    expect(
      await screen.findByRole('heading', { name: 'Location & Household Profile' })
    ).toBeInTheDocument();
  });

  it('steps through 4-step Onboarding and saves family profile', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);
    profileApi.saveFamilyProfile.mockResolvedValue(MOCK_BUNDLE.family_profile);

    await renderApp('/onboarding');
    expect(
      await screen.findByRole('heading', { name: 'Location & Household Profile' })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));
    expect(
      await screen.findByRole('heading', { name: 'Home Type & Indoor Air Equipment' })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));
    expect(
      await screen.findByRole('heading', { name: 'Work Routine & Daily Commute' })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));
    expect(
      await screen.findByRole('heading', { name: 'Outdoor Habits & Sustainability Goals' })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Save & Open Dashboard/i }));
    await waitFor(() => {
      expect(profileApi.saveFamilyProfile).toHaveBeenCalled();
    });
  });

  it('saves preferences and logs out from Profile & Settings', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);
    profileApi.savePreferences.mockResolvedValue({
      ...MOCK_BUNDLE.preferences,
      temperature_unit: 'fahrenheit',
    });

    await renderApp('/settings');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Profile & Settings' })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Save Preferences/i }));
    expect(await screen.findByText('Preferences saved.')).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('button', { name: /Sign Out/i })[0]);
    expect(await screen.findByRole('heading', { name: 'Sign in to Aervana' })).toBeInTheDocument();
  });
});
