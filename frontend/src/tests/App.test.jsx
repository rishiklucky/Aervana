import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as authApi from '../api/authApi';
import { fetchBootstrapMeta, fetchHealth, setAuthToken } from '../api/client';
import * as envApi from '../api/environmentApi';
import * as profileApi from '../api/profileApi';
import { AuthProvider } from '../context/AuthContext';
import { EnvironmentProvider } from '../context/EnvironmentContext';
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
      phase: 'Phase 3',
      aqi_standard: 'US EPA 40 CFR Part 58 Appendix G (2024 PM2.5)',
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

vi.mock('../api/environmentApi', () => ({
  fetchCurrentEnvironment: vi.fn(),
  fetchNearbyStations: vi.fn(),
  searchLocations: vi.fn(),
  fetchAqiMethodology: vi.fn().mockResolvedValue({
    standard: 'US EPA AQI (40 CFR Part 58 Appendix G, 2024 PM2.5)',
    formula: 'Ip = ...',
    unit_notes: ['PM2.5 in µg/m³'],
    breakpoints: {},
  }),
}));

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }) => <div data-testid="leaflet-map">{children}</div>,
  TileLayer: () => <div data-testid="osm-tiles" />,
  Circle: () => <div data-testid="zone-circle" />,
  CircleMarker: ({ children }) => <div data-testid="station-marker">{children}</div>,
  Popup: ({ children }) => <div>{children}</div>,
  useMap: () => ({ setView: vi.fn(), getZoom: () => 11 }),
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
      lat: 28.5494,
      lon: 77.2001,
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
      lat: 28.5494,
      lon: 77.2001,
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

const MOCK_SNAPSHOT = {
  location_key: '28.55_77.20',
  location_name: 'South Delhi · Hauz Khas',
  lat: 28.5494,
  lon: 77.2001,
  aqi: {
    value: 146,
    category: 'Unhealthy for Sensitive Groups',
    severity: 'sensitive',
    tier: 2,
    guidance: 'Limit prolonged outdoor exertion.',
    dominant_pollutant: 'pm25',
    sub_indices: { pm25: 146, pm10: 78 },
    standard: 'US EPA AQI (40 CFR Part 58 Appendix G, 2024 PM2.5)',
    is_calculated: true,
  },
  pollutants: [
    {
      parameter: 'pm25',
      display_name: 'PM2.5',
      value: 53.6,
      unit: 'µg/m³',
      sub_index_aqi: 146,
      category: 'Unhealthy for Sensitive Groups',
      severity: 'sensitive',
      is_available: true,
      is_stale: false,
      measured_at: '2026-11-28T15:30:00Z',
      freshness_minutes: 12,
      source: 'Sirifort, Delhi - CPCB (CPCB)',
      source_type: 'station_measured',
      description: 'Fine inhalable particles.',
    },
    {
      parameter: 'co',
      display_name: 'CO',
      value: null,
      unit: 'mg/m³',
      sub_index_aqi: null,
      category: 'No reading',
      severity: 'info',
      is_available: false,
      is_stale: false,
      measured_at: null,
      freshness_minutes: null,
      source: 'Measurement unavailable',
      source_type: 'unavailable',
      description: 'CO reading is currently unavailable.',
    },
  ],
  weather: {
    temperature_c: 17.3,
    apparent_temperature_c: 16.5,
    humidity_pct: 74,
    wind_speed_kmh: 4.5,
    wind_direction_deg: 45,
    wind_compass: 'NE',
    precipitation_mm: 0.0,
    weather_code: 2,
    weather_label: 'Partly cloudy',
    measured_at: '2026-11-28T15:30:00Z',
    freshness_minutes: 10,
    source: 'Open-Meteo Weather Forecast API (CC BY 4.0)',
    is_available: true,
    hourly_forecast: [
      { timestamp: '2026-11-28T16:00:00Z', temperature_c: 16.9, humidity_pct: 75, wind_speed_kmh: 4.8 },
    ],
  },
  stations: [
    {
      station_id: 101,
      name: 'Sirifort, Delhi - CPCB',
      provider: 'CPCB',
      lat: 28.5504,
      lon: 77.2159,
      distance_km: 1.55,
      measurements: [
        { parameter: 'pm25', display_name: 'PM2.5', value: 53.6, unit: 'µg/m³', freshness_minutes: 12, is_stale: false },
      ],
      last_updated: '2026-11-28T15:30:00Z',
      source: 'OpenAQ v3 · CPCB',
    },
  ],
  trend_24h: [{ timestamp: '2026-11-28T14:00:00Z', label: '14:00 UTC', pm25: 51.0, calculated_aqi: 141 }],
  trend_7d: [{ timestamp: '2026-11-28T00:00:00Z', label: 'Sat', pm25: 53.6, calculated_aqi: 146 }],
  diagnostics: {
    openaq_status: 'ok',
    openaq_message: 'Retrieved 1 nearby OpenAQ v3 station(s).',
    openmeteo_aq_status: 'ok',
    openmeteo_weather_status: 'ok',
    cache_hit: false,
    is_stale: false,
    fetched_at: '2026-11-28T15:40:00Z',
    expires_at: '2026-11-28T16:00:00Z',
    attributions: ['OpenAQ API v3 Monitoring Stations', 'Open-Meteo Air Quality & Weather (CC BY 4.0)'],
  },
};

beforeEach(() => {
  vi.clearAllMocks();
  setAuthToken(null);
  envApi.fetchCurrentEnvironment.mockResolvedValue(MOCK_SNAPSHOT);
});

afterEach(() => {
  cleanup();
  setAuthToken(null);
});

async function renderApp(route) {
  render(
    <AuthProvider>
      <EnvironmentProvider>
        <MemoryRouter
          initialEntries={[route]}
          future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
        >
          <AppRouter />
        </MemoryRouter>
      </EnvironmentProvider>
    </AuthProvider>
  );
  await waitFor(() => {
    expect(fetchHealth).toHaveBeenCalled();
    expect(fetchBootstrapMeta).toHaveBeenCalled();
  });
}

describe('Phase 2 & 3 Auth, Environmental Telemetry, Charts & Leaflet Map', () => {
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

  it('allows valid login and displays live environmental dashboard', async () => {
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
    expect(await screen.findByText('146')).toBeInTheDocument();
    expect(await screen.findByText(/Sirifort, Delhi - CPCB/i)).toBeInTheDocument();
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

  it('renders AirQualityPage with pollutants, missing CO state, weather, trend chart, and station map markers', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    await renderApp('/air-quality');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Air Quality Monitoring' })
    ).toBeInTheDocument();

    expect(await screen.findByText('146')).toBeInTheDocument();
    expect(screen.getByText('53.6')).toBeInTheDocument();
    expect(screen.getByText('Measurement unavailable')).toBeInTheDocument();
    expect(screen.getByText('17.3')).toBeInTheDocument();
    expect(screen.getByTestId('leaflet-map')).toBeInTheDocument();
    expect(screen.getAllByTestId('station-marker')).toHaveLength(1);
    expect(screen.getByTestId('recharts-areachart')).toBeInTheDocument();
  });

  it('displays error banner and retry button when live environmental API fails', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);
    envApi.fetchCurrentEnvironment.mockRejectedValueOnce({
      message: 'Live air quality and weather providers are temporarily unreachable.',
    });

    await renderApp('/air-quality');
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Unable to refresh live telemetry'
    );

    envApi.fetchCurrentEnvironment.mockResolvedValueOnce(MOCK_SNAPSHOT);
    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));
    expect(await screen.findByTestId('leaflet-map')).toBeInTheDocument();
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
