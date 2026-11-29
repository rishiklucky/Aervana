import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as actionPlanApi from '../api/actionPlanApi';
import * as aiApi from '../api/aiApi';
import * as authApi from '../api/authApi';
import { fetchBootstrapMeta, fetchHealth, setAuthToken } from '../api/client';
import * as communityApi from '../api/communityApi';
import * as envApi from '../api/environmentApi';
import * as profileApi from '../api/profileApi';
import * as simulatorApi from '../api/simulatorApi';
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

vi.mock('../api/aiApi', () => ({
  fetchAiSuggestions: vi.fn(),
  fetchConversations: vi.fn(),
  createConversation: vi.fn(),
  fetchConversationDetail: vi.fn(),
  renameConversation: vi.fn(),
  deleteConversation: vi.fn(),
  sendAiChatMessage: vi.fn(),
}));

vi.mock('../api/actionPlanApi', () => ({
  fetchTodayActionPlan: vi.fn(),
  refreshActionPlan: vi.fn(),
  updateActionStatus: vi.fn(),
  explainPlanAction: vi.fn(),
  fetchActionPlanHistory: vi.fn(),
}));

vi.mock('../api/simulatorApi', () => ({
  fetchSimulatorMethodology: vi.fn(),
  calculateImpactSimulation: vi.fn(),
  fetchSimulationHistory: vi.fn(),
  deleteSimulation: vi.fn(),
  explainSimulation: vi.fn(),
}));

vi.mock('../api/communityApi', () => ({
  fetchCommunityOverview: vi.fn(),
  joinCommunityChallenge: vi.fn(),
  leaveCommunityChallenge: vi.fn(),
  recordChallengeProgress: vi.fn(),
  createSustainabilityLog: vi.fn(),
  createPersonalGoal: vi.fn(),
  updatePersonalGoalProgress: vi.fn(),
  deletePersonalGoal: vi.fn(),
}));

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

const MOCK_ACTION_PLAN = {
  id: 'plan_phase4_1',
  user_id: 'user-1',
  plan_date: '2026-11-28',
  location_key: '28.55_77.20_south_delhi',
  location_name: 'South Delhi · Hauz Khas',
  plan_summary: 'Prepared 3 personalized actions for South Delhi · Hauz Khas under AQI 146.',
  ai_provider_status: 'fallback_deterministic',
  data_freshness: {
    status: 'live',
    label: 'Live telemetry (12m ago)',
    fetched_at: '2026-11-28T15:40:00Z',
    freshness_minutes: 12,
    is_stale: false,
  },
  supporting_environmental_info: {
    aqi_value: 146,
    aqi_category: 'Unhealthy for Sensitive Groups',
    aqi_tier: 2,
    dominant_pollutant: 'pm25',
    pm25_ugm3: 53.6,
    pm10_ugm3: 88.2,
    temperature_c: 16.4,
    humidity_pct: 74,
    wind_speed_kmh: 5.2,
    wind_compass: 'NW',
    precipitation_mm: 0.0,
    source: 'OpenAQ v3, Open-Meteo CAMS',
  },
  context_highlights: [
    'Location: South Delhi · Hauz Khas',
    'Household: 3 member(s)',
    'Routine: Hybrid',
  ],
  recommendations: [
    {
      id: 'act_1',
      rule_id: 'outdoor_time_window_optimization',
      title: 'Time outdoor walk during the cleanest dispersion window',
      category: 'outdoor_activity',
      priority: 'high',
      priority_score: 84,
      time_slot: 'morning',
      activity_group: 'outdoor',
      description: 'Schedule your walk when daytime mixing improves.',
      reasoning: 'Surface pollution peaks around calm early morning hours.',
      instructions: ['Choose green lanes 100 m off main arterials.', 'Pace lightly if hazy.'],
      expected_benefit: 'Trims traffic-peak fine particle exposure.',
      relevant_context: ['AQI: 146', 'Outdoor: morning walk'],
      supporting_environmental_info: {
        aqi_value: 146,
        aqi_category: 'Unhealthy for Sensitive Groups',
        aqi_tier: 2,
        pm25_ugm3: 53.6,
        wind_speed_kmh: 5.2,
        wind_compass: 'NW',
        source: 'OpenAQ v3',
      },
      data_freshness: { status: 'live', label: 'Live telemetry (12m ago)', is_stale: false },
      estimated_minutes: 25,
      estimated_co2_saved_kg: 0.0,
      status: 'pending',
      completed_at: null,
      ai_enhanced: false,
      ai_explanation: null,
    },
    {
      id: 'act_2',
      rule_id: 'transport_shift_mode_co2_reduction',
      title: 'Shift 2+ weekly trips toward Public transit / Metro',
      category: 'transportation',
      priority: 'medium',
      priority_score: 76,
      time_slot: 'afternoon',
      activity_group: 'travel',
      description: 'Replace petrol car trips twice per week to cut tailpipe emissions.',
      reasoning: 'Metro produces substantially fewer emissions per passenger-km.',
      instructions: ['Pre-load metro transit card tonight.'],
      expected_benefit: 'Saves ~2.4 kg CO2e per shifted commute day.',
      relevant_context: ['Commute: 15 km/day'],
      supporting_environmental_info: {
        aqi_value: 146,
        aqi_category: 'Unhealthy for Sensitive Groups',
        aqi_tier: 2,
        pm25_ugm3: 53.6,
        wind_speed_kmh: 5.2,
        wind_compass: 'NW',
        source: 'OpenAQ v3',
      },
      data_freshness: { status: 'live', label: 'Live telemetry (12m ago)', is_stale: false },
      estimated_minutes: 15,
      estimated_co2_saved_kg: 2.4,
      status: 'pending',
      completed_at: null,
      ai_enhanced: false,
      ai_explanation: null,
    },
    {
      id: 'act_3',
      rule_id: 'sustainability_zero_waste_reuse',
      title: 'Prep reusable bottles and cloth bags tonight',
      category: 'sustainable_lifestyle',
      priority: 'low',
      priority_score: 64,
      time_slot: 'evening',
      activity_group: 'sustainability',
      description: 'Cut single-use waste and downstream lifecycle emissions.',
      reasoning: 'Material reuse lowers everyday municipal waste footprint.',
      instructions: ['Stage reusable carryalls by the door.'],
      expected_benefit: 'Avoids ~0.7 kg CO2e in disposable waste.',
      relevant_context: ['Focus: Sustainable habits'],
      supporting_environmental_info: {
        aqi_value: 146,
        aqi_category: 'Unhealthy for Sensitive Groups',
        aqi_tier: 2,
        pm25_ugm3: 53.6,
        wind_speed_kmh: 5.2,
        wind_compass: 'NW',
        source: 'OpenAQ v3',
      },
      data_freshness: { status: 'live', label: 'Live telemetry (12m ago)', is_stale: false },
      estimated_minutes: 10,
      estimated_co2_saved_kg: 0.7,
      status: 'pending',
      completed_at: null,
      ai_enhanced: false,
      ai_explanation: null,
    },
  ],
  completion_summary: {
    total: 3,
    completed: 0,
    skipped: 0,
    pending: 3,
    completion_rate_pct: 0,
  },
  generated_at: '2026-11-28T15:40:00Z',
  updated_at: '2026-11-28T15:40:00Z',
};

beforeEach(() => {
  vi.clearAllMocks();
  setAuthToken(null);
  envApi.fetchCurrentEnvironment.mockResolvedValue(MOCK_SNAPSHOT);
  actionPlanApi.fetchTodayActionPlan.mockResolvedValue(MOCK_ACTION_PLAN);
  actionPlanApi.fetchActionPlanHistory.mockResolvedValue([
    {
      id: 'plan_phase4_1',
      plan_date: '2026-11-28',
      location_name: 'South Delhi · Hauz Khas',
      aqi_value: 146,
      aqi_category: 'Unhealthy for Sensitive Groups',
      completion_summary: { total: 3, completed: 0, skipped: 0, pending: 3, completion_rate_pct: 0 },
      generated_at: '2026-11-28T15:40:00Z',
    },
  ]);
  actionPlanApi.updateActionStatus.mockResolvedValue({
    ...MOCK_ACTION_PLAN,
    recommendations: MOCK_ACTION_PLAN.recommendations.map((rec, idx) =>
      idx === 0 ? { ...rec, status: 'completed' } : rec
    ),
    completion_summary: {
      total: 3,
      completed: 1,
      skipped: 0,
      pending: 2,
      completion_rate_pct: 33,
    },
  });
  actionPlanApi.explainPlanAction.mockResolvedValue({
    action_id: 'act_1',
    rule_id: 'outdoor_time_window_optimization',
    ai_provider_status: 'fallback_deterministic',
    explanation: 'Tailored guidance explaining calm inversion dispersion in South Delhi.',
    practical_alternatives: ['Walk indoors cleanly for 20 minutes.'],
  });
  aiApi.fetchAiSuggestions.mockResolvedValue({
    location_name: 'South Delhi · Hauz Khas',
    data_quality: 'live',
    context_summary: ['Location: South Delhi · Hauz Khas', 'AQI: 146 (Unhealthy for Sensitive Groups)'],
    suggested_questions: [
      'How is air quality in my location?',
      'What should my family do today?',
      'Should I plan outdoor exercise?',
    ],
  });
  aiApi.fetchConversations.mockResolvedValue([]);
  simulatorApi.fetchSimulatorMethodology.mockResolvedValue({
    transport_factors: {},
    vehicle_size_multipliers: {},
    grid_intensity_factors: {},
    plant_meal_swap_kg_co2e: 2.5,
    ev_kwh_per_km: 0.15,
    formulas: ['Weekly Commute Avoided = max(0, EF_base - EF_alt) * Distance * Trips'],
    scientific_boundaries: [],
  });
  simulatorApi.fetchSimulationHistory.mockResolvedValue([]);
  communityApi.fetchCommunityOverview.mockResolvedValue({
    summary: {
      completed_actions_total: 0,
      total_plan_actions: 0,
      action_completion_rate_pct: 0,
      challenges_joined: 0,
      challenges_completed: 0,
      community_participants_total: 0,
      goals_total: 0,
      goals_completed: 0,
      simulator_scenarios_count: 0,
      co2_from_actions_kg: 0,
      co2_from_logs_kg: 0,
      total_verified_co2_saved_kg: 0,
    },
    challenges: [],
    goals: [],
    achievements: [],
    weekly_progress: [],
    monthly_progress: [],
    activity_history: [],
    recommendation_history: [],
    honesty_note: 'All metrics reflect real stored database records.',
  });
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
  it('renders LandingPage with tagline cleanly without header API badge', async () => {
    await renderApp('/');
    expect(
      await screen.findByRole('heading', { name: 'Breathe Better. Live Brighter.' })
    ).toBeInTheDocument();
    expect(screen.queryByText(/API Connected/i)).not.toBeInTheDocument();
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
      await screen.findByRole(
        'heading',
        { level: 1, name: 'Air Quality Monitoring' },
        { timeout: 4000 }
      )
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

  it('renders My Daily Action Plan, filters by time & focus, persists completion, and opens explanation', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    await renderApp('/my-plan');
    expect(
      await screen.findByRole(
        'heading',
        { level: 1, name: 'My Daily Action Plan' },
        { timeout: 4000 }
      )
    ).toBeInTheDocument();
    expect(
      await screen.findByText('Time outdoor walk during the cleanest dispersion window')
    ).toBeInTheDocument();
    expect(screen.getByText('Action Plan History')).toBeInTheDocument();

    // Filter to Sustainability lens
    fireEvent.click(screen.getByRole('button', { name: 'Sustainability' }));
    expect(screen.getByText('Prep reusable bottles and cloth bags tonight')).toBeInTheDocument();
    expect(
      screen.queryByText('Time outdoor walk during the cleanest dispersion window')
    ).not.toBeInTheDocument();

    // Reset filter and complete first action
    fireEvent.click(screen.getByRole('button', { name: 'All Focuses' }));
    fireEvent.click(
      screen.getByRole('button', {
        name: 'Complete Time outdoor walk during the cleanest dispersion window',
      })
    );
    await waitFor(() => {
      expect(actionPlanApi.updateActionStatus).toHaveBeenCalledWith(
        'plan_phase4_1',
        'act_1',
        'completed'
      );
    });
    expect(await screen.findByText('1/3 (33%)')).toBeInTheDocument();

    // Trigger explanation drawer
    fireEvent.click(screen.getAllByRole('button', { name: /Explain Why & Alternatives/i })[0]);
    expect(
      await screen.findByText('Tailored guidance explaining calm inversion dispersion in South Delhi.')
    ).toBeInTheDocument();
  });

  it('syncs OverviewPage checklist with persisted Today Action Plan actions', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    await renderApp('/dashboard');
    expect(
      await screen.findByText('Time outdoor walk during the cleanest dispersion window')
    ).toBeInTheDocument();

    const checkboxes = screen.getAllByRole('checkbox');
    fireEvent.click(checkboxes[0]);
    await waitFor(() => {
      expect(actionPlanApi.updateActionStatus).toHaveBeenCalledWith(
        'plan_phase4_1',
        'act_1',
        'completed'
      );
    });
  });

  it('renders AI Assistant, sends grounded prompt, handles follow-ups, errors, and conversation management', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    const convCreated = {
      id: 'conv_test_1',
      user_id: 'user-1',
      title: 'How is air quality in my location?',
      location_name: 'South Delhi · Hauz Khas',
      messages: [
        {
          id: 'm1',
          role: 'user',
          content: 'How is air quality in my location?',
          created_at: '2026-11-28T18:00:00Z',
        },
        {
          id: 'm2',
          role: 'assistant',
          content: 'South Delhi AQI is 146 (Unhealthy for Sensitive Groups).',
          ai_provider_status: 'gemini_validated',
          ai_model: 'gemini-4-hydrogen',
          created_at: '2026-11-28T18:00:02Z',
          structured: {
            badge: 'AQI 146 · Unhealthy for Sensitive Groups',
            badge_tone: 'sensitive',
            short_answer: 'South Delhi AQI is 146 (Unhealthy for Sensitive Groups).',
            environmental_context: 'Measured US EPA AQI 146, PM2.5 53.6 µg/m³.',
            recommended_actions: ['Time outdoor exercise indoors or post-afternoon mixing.'],
            why_it_matters: 'PM2.5 stays suspended under light 5.2 km/h winds.',
            follow_up_suggestions: ['Should I plan outdoor exercise?'],
            source_attribution: 'OpenAQ v3 · Live telemetry (12m ago)',
            wellness_disclaimer: 'Environmental lifestyle guidance only; not medical advice.',
          },
        },
      ],
      suggested_questions: ['What should my family do today?'],
      context_summary: ['Location: South Delhi · Hauz Khas', 'AQI: 146'],
      created_at: '2026-11-28T18:00:00Z',
      updated_at: '2026-11-28T18:00:02Z',
    };

    aiApi.sendAiChatMessage.mockResolvedValueOnce({
      conversation: convCreated,
      assistant_message: convCreated.messages[1],
      suggested_questions: ['What should my family do today?'],
    });
    aiApi.renameConversation.mockResolvedValue({ ...convCreated, title: 'Renamed Delhi Chat' });
    aiApi.deleteConversation.mockResolvedValue(undefined);

    await renderApp('/ai-assistant');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Your Personal Air Quality Assistant' }, { timeout: 4000 })
    ).toBeInTheDocument();

    // Click suggested prompt chip
    fireEvent.click(await screen.findByRole('button', { name: 'How is air quality in my location?' }));
    expect(
      await screen.findByText('Measured US EPA AQI 146, PM2.5 53.6 µg/m³.')
    ).toBeInTheDocument();
    expect(screen.getByText('AQI 146 · Unhealthy for Sensitive Groups')).toBeInTheDocument();

    // Test API failure error notice and input recovery
    aiApi.sendAiChatMessage.mockRejectedValueOnce({ message: 'AI quota temporarily saturated.' });
    const chatInput = screen.getByLabelText(/Ask about air quality/i);
    fireEvent.change(chatInput, { target: { value: 'Should I plan outdoor exercise?' } });
    fireEvent.click(screen.getByRole('button', { name: 'Send message' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('AI quota temporarily saturated.');
    expect(chatInput).toHaveValue('Should I plan outdoor exercise?');

    // Rename and delete conversation
    fireEvent.click(screen.getByRole('button', { name: /Rename How is air quality/i }));
    const renameBox = screen.getByLabelText('Rename conversation title');
    fireEvent.change(renameBox, { target: { value: 'Renamed Delhi Chat' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save title' }));
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Renamed Delhi Chat' })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Delete Renamed Delhi Chat' }));
    await waitFor(() => {
      expect(aiApi.deleteConversation).toHaveBeenCalledWith('conv_test_1');
    });
  });

  it('renders ImpactSimulatorPage, computes & saves scenario, shows charts, boundaries, explanation & deletes history', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    const mockSimResult = {
      id: 'sim_test_1',
      user_id: 'user-1',
      scenario_label: 'Petrol to Transit Commute',
      inputs: {
        scenario_label: 'Petrol to Transit Commute',
        baseline_mode: 'petrol_car',
        alternative_mode: 'metro_transit',
        trip_distance_km: 9,
        trips_per_week: 10,
        baseline_passengers: 1,
        alternative_passengers: 1,
        vehicle_size: 'standard',
        grid_profile: 'mixed_average',
        electricity_kwh_saved_weekly: 10,
        plant_forward_meals_weekly: 2,
        save_to_history: true,
      },
      baseline_factor: 0.192,
      alternative_factor: 0.035,
      weekly_distance_km: 90,
      commute_per_trip_base_kg: 1.73,
      commute_per_trip_alt_kg: 0.32,
      baseline_weekly_total_kg: 17.28,
      alternative_weekly_total_kg: 3.15,
      commute_weekly_saved_kg: 14.13,
      electricity_weekly_saved_kg: 4.33,
      lifestyle_weekly_saved_kg: 5.0,
      total_weekly_saved_kg: 23.46,
      total_monthly_saved_kg: 101.6,
      total_yearly_saved_kg: 1219.9,
      reduction_pct: 82,
      mode_comparisons: [
        { mode: 'petrol_car', label: 'Petrol vehicle', effective_factor_kg_per_km: 0.192, weekly_co2_kg: 17.28, yearly_co2_kg: 898.6 },
        { mode: 'metro_transit', label: 'Public transportation', effective_factor_kg_per_km: 0.035, weekly_co2_kg: 3.15, yearly_co2_kg: 163.8 },
      ],
      assumptions: [
        {
          name: 'Baseline transport factor',
          value: '0.192',
          unit: 'kg CO2e/p-km',
          source: 'UK DESNZ / DEFRA & US EPA Emission Factors Hub',
          notes: 'Petrol vehicle (standard, 1 pax)',
        },
      ],
      scientific_boundaries: {
        carbon_emissions: 'Estimated 23.46 kg CO2e/week avoided.',
        local_pollutants: 'Cuts direct tailpipe NOx and exhaust PM2.5 along travel routes.',
        personal_exposure: 'Quieter parallel lanes minimize traffic inhalation.',
        ambient_aqi: 'Individual trips do not alter neighborhood ambient AQI station readings in isolation.',
      },
      saved: true,
      created_at: '2026-11-28T18:30:00Z',
    };

    simulatorApi.calculateImpactSimulation.mockResolvedValue(mockSimResult);
    simulatorApi.fetchSimulationHistory
      .mockResolvedValueOnce([])
      .mockResolvedValueOnce([
        {
          id: 'sim_test_1',
          scenario_label: 'Petrol to Transit Commute',
          baseline_mode: 'petrol_car',
          alternative_mode: 'metro_transit',
          trip_distance_km: 9,
          trips_per_week: 10,
          total_weekly_saved_kg: 23.46,
          total_yearly_saved_kg: 1219.9,
          reduction_pct: 82,
          created_at: '2026-11-28T18:30:00Z',
        },
      ]);
    simulatorApi.explainSimulation.mockResolvedValue({
      simulation_id: 'sim_test_1',
      ai_provider_status: 'fallback_deterministic',
      explanation: 'Grounded explanation citing 23.46 kg CO2e/week avoided cleanly.',
      practical_takeaways: ['Commute shift saves 14.13 kg CO2e/week.'],
    });
    simulatorApi.deleteSimulation.mockResolvedValue(undefined);

    await renderApp('/impact-simulator');
    expect(
      await screen.findByRole(
        'heading',
        { level: 1, name: 'Sustainable Lifestyle & Impact Simulator' },
        { timeout: 4000 }
      )
    ).toBeInTheDocument();

    expect(await screen.findByText('23.46 kg')).toBeInTheDocument();
    expect(screen.getByText('Scientific Impact Boundaries')).toBeInTheDocument();
    expect(screen.getAllByTestId('recharts-barchart').length).toBeGreaterThanOrEqual(2);

    // Save scenario into history & generate explanation
    fireEvent.click(screen.getByRole('button', { name: /Calculate & Save Scenario/i }));
    expect(await screen.findByText('1 saved scenario(s)')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Explain Calculated Impact/i }));
    expect(
      await screen.findByText('Grounded explanation citing 23.46 kg CO2e/week avoided cleanly.')
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Delete scenario Petrol to Transit Commute/i }));
    await waitFor(() => {
      expect(simulatorApi.deleteSimulation).toHaveBeenCalledWith('sim_test_1');
    });
  });

  it('renders CommunityPage analytics, real challenges, goals, achievements & history', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);

    const baseOverview = {
      summary: {
        completed_actions_total: 3,
        total_plan_actions: 5,
        action_completion_rate_pct: 60,
        challenges_joined: 1,
        challenges_completed: 0,
        community_participants_total: 1,
        goals_total: 1,
        goals_completed: 0,
        simulator_scenarios_count: 1,
        co2_from_actions_kg: 2.4,
        co2_from_logs_kg: 1.54,
        total_verified_co2_saved_kg: 3.94,
      },
      challenges: [
        {
          id: 'chal_walk_cycle',
          slug: 'walk-cycle-short-trips',
          title: 'Walk or cycle for short trips',
          description: 'Replace short car trips with walking or cycling.',
          category: 'active_travel',
          category_label: 'Active Travel',
          unit: 'short trips',
          target_count: 4,
          co2_per_unit_kg: 0.77,
          participant_count: 1,
          joined: false,
          progress_count: 0,
          progress_pct: 0,
          completed: false,
        },
      ],
      goals: [
        {
          id: 'goal_1',
          user_id: 'user-1',
          title: 'Walk local errands',
          category: 'active_travel',
          target_value: 4,
          current_value: 2,
          unit: 'trips',
          progress_pct: 50,
          completed: false,
          created_at: '2026-11-28T10:00:00Z',
          updated_at: '2026-11-28T10:00:00Z',
        },
      ],
      achievements: [
        {
          id: 'first_clean_step',
          title: 'First Clean Step',
          description: 'Completed your first eco action.',
          criteria: '1+ action or log',
          unlocked: true,
          progress_label: '1 / 1',
        },
      ],
      weekly_progress: [
        { label: 'Sat 28', completed_actions: 3, activity_checkins: 2, co2_saved_kg: 3.94 },
      ],
      monthly_progress: [
        { label: 'This Wk', completed_actions: 3, activity_checkins: 2, co2_saved_kg: 3.94 },
      ],
      activity_history: [
        {
          id: 'log_1',
          activity_type: 'active_travel',
          title: 'Walked for groceries',
          units: 2,
          co2_saved_kg: 1.54,
          date: '2026-11-28',
          created_at: '2026-11-28T12:00:00Z',
        },
      ],
      recommendation_history: [
        {
          id: 'plan_1',
          plan_date: '2026-11-28',
          location_name: 'South Delhi · Hauz Khas',
          aqi_value: 146,
          aqi_category: 'Unhealthy for Sensitive Groups',
          completed: 3,
          total: 5,
          completion_rate_pct: 60,
        },
      ],
      honesty_note: 'All metrics reflect real stored database records only.',
    };

    communityApi.fetchCommunityOverview.mockResolvedValue(baseOverview);
    communityApi.joinCommunityChallenge.mockResolvedValue({ ...baseOverview.challenges[0], joined: true, participant_count: 1 });
    communityApi.createPersonalGoal.mockResolvedValue(baseOverview.goals[0]);

    await renderApp('/community');
    expect(
      await screen.findByRole(
        'heading',
        { level: 1, name: 'Community, Challenges & Analytics' },
        { timeout: 4000 }
      )
    ).toBeInTheDocument();

    expect(await screen.findByText('3.94 kg')).toBeInTheDocument();
    expect(screen.getByText('First Clean Step')).toBeInTheDocument();
    expect(screen.getByText('Walked for groceries')).toBeInTheDocument();
    expect(screen.getByText('All metrics reflect real stored database records only.')).toBeInTheDocument();

    // Join challenge & create goal
    fireEvent.click(screen.getByRole('button', { name: 'Join Challenge' }));
    await waitFor(() => {
      expect(communityApi.joinCommunityChallenge).toHaveBeenCalledWith('chal_walk_cycle');
    });

    fireEvent.change(screen.getByLabelText('New goal title'), {
      target: { value: 'Take bicycle to metro' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Add Goal/i }));
    await waitFor(() => {
      expect(communityApi.createPersonalGoal).toHaveBeenCalled();
    });
  });

  it('exposes Phase 8 accessibility landmarks, Escape closes header location dialog, and settings status announces alerts', async () => {
    setAuthToken('valid-token');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);
    profileApi.updateAccountProfile.mockRejectedValue(new Error('Network validation error'));
    profileApi.savePreferences.mockResolvedValue({ ...MOCK_BUNDLE.preferences });

    await renderApp('/settings');
    expect(
      await screen.findByRole('heading', { level: 1, name: 'Profile & Settings' }, { timeout: 4000 })
    ).toBeInTheDocument();

    // Skip link & main target
    const skipLink = screen.getByRole('link', { name: /Skip to main content/i });
    expect(skipLink).toHaveAttribute('href', '#main-content');
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');

    // Location picker opens dialog & closes on Escape
    const locBtn = screen.getByRole('button', { name: /Change monitoring location/i });
    fireEvent.click(locBtn);
    expect(screen.getByRole('dialog', { name: 'Change monitoring location' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => {
      expect(
        screen.queryByRole('dialog', { name: 'Change monitoring location' })
      ).not.toBeInTheDocument();
    });

    // Settings failure announces role="alert" with error styling; success announces role="status"
    fireEvent.click(screen.getByRole('button', { name: 'Save Account' }));
    const alertBanner = await screen.findByRole('alert');
    expect(alertBanner).toHaveTextContent('Network validation error');

    fireEvent.click(screen.getByRole('button', { name: 'Save Preferences' }));
    const statusBanner = await screen.findByRole('status');
    expect(statusBanner).toHaveTextContent('Preferences saved.');
  });

  it('shows honest rate-limited diagnostics instead of false Live Telemetry when Open-Meteo throttles', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);
    envApi.fetchCurrentEnvironment.mockResolvedValue({
      ...MOCK_SNAPSHOT,
      weather: {
        ...MOCK_SNAPSHOT.weather,
        temperature_c: null,
        apparent_temperature_c: null,
        humidity_pct: null,
        wind_speed_kmh: null,
        wind_direction_deg: null,
        wind_compass: '—',
        precipitation_mm: null,
        weather_label: 'Weather telemetry unavailable',
        measured_at: null,
        freshness_minutes: null,
        is_available: false,
        hourly_forecast: [],
      },
      trend_24h: [],
      trend_7d: [],
      diagnostics: {
        ...MOCK_SNAPSHOT.diagnostics,
        openmeteo_aq_status: 'rate_limited',
        openmeteo_weather_status: 'rate_limited',
        is_stale: false,
        cache_hit: false,
      },
    });

    await renderApp('/air-quality');
    expect(await screen.findByText('Partial Feed · Retrying Soon')).toBeInTheDocument();
    expect(screen.getByText('Rate-Limited · Retrying')).toBeInTheDocument();
    expect(
      screen.getByText(
        /Open-Meteo CAMS historical feed is temporarily rate-limited; automatic retry will restore curves shortly\./i
      )
    ).toBeInTheDocument();
  });

  it('shows MET Norway Live and Backup Feed Live when weather & trends fall back to healthy backups', async () => {
    setAuthToken('jwt-abc');
    authApi.fetchCurrentSession.mockResolvedValue(MOCK_BUNDLE);
    envApi.fetchCurrentEnvironment.mockResolvedValue({
      ...MOCK_SNAPSHOT,
      weather: {
        ...MOCK_SNAPSHOT.weather,
        temperature_c: 25.2,
        source: 'MET Norway Locationforecast 2.0 (CC BY 4.0)',
        is_available: true,
      },
      diagnostics: {
        ...MOCK_SNAPSHOT.diagnostics,
        openmeteo_aq_status: 'rate_limited',
        openmeteo_weather_status: 'rate_limited',
        is_stale: false,
        cache_hit: false,
      },
    });

    await renderApp('/air-quality');
    expect(await screen.findByText('Backup Feed Live')).toBeInTheDocument();
    expect(screen.getByText('MET Norway Live')).toBeInTheDocument();
    expect(screen.getByText(/OpenAQ measured station history \(CAMS backup\)/i)).toBeInTheDocument();
  });
});
