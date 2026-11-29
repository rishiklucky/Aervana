import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ErrorBoundary } from '../App';
import StructuredAiCard from '../components/ai/StructuredAiCard';
import CommunityChallengesSection from '../components/community/CommunityChallengesSection';
import PersonalGoalsAndBadges from '../components/community/PersonalGoalsAndBadges';
import StationMap from '../components/environment/StationMap';
import TrendChartPanel from '../components/environment/TrendChartPanel';
import SimulatorResultsCard from '../components/simulator/SimulatorResultsCard';
import RegisterPage from '../pages/RegisterPage';

vi.mock('../context/AuthContext', () => ({
  useAuth: () => ({
    register: vi.fn().mockRejectedValue({ message: 'Email already registered.' }),
    isAuthenticated: false,
    user: null,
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

afterEach(() => {
  cleanup();
});

describe('Accessibility Semantics & Modular Component Coverage', () => {
  it('renders StructuredAiCard with semantic h3 sections, follow-up group, and no commented badge clutter', () => {
    const onSelect = vi.fn();
    render(
      <StructuredAiCard
        message={{
          id: 'ai-1',
          structured: {
            badge: 'AQI 112 · Moderate-Sensitive',
            badge_tone: 'sensitive',
            short_answer: 'Keep outdoor walks moderate today.',
            environmental_context: 'Measured PM2.5 is 40.0 µg/m³.',
            recommended_actions: ['Run kitchen exhaust while cooking'],
            why_it_matters: 'Fine particles irritate airways during heavy exertion.',
            follow_up_suggestions: ['What about tonight?'],
            source_attribution: 'OpenAQ v3 · Live',
            wellness_disclaimer: 'Informational guidance only.',
          },
        }}
        onSelectFollowUp={onSelect}
      />
    );

    expect(screen.getByRole('article', { name: 'Structured environmental guidance' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Short answer' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 3, name: 'Recommended actions' })).toBeInTheDocument();
    const followGroup = screen.getByRole('group', { name: 'Suggested follow-up questions' });
    expect(followGroup).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'What about tonight?' }));
    expect(onSelect).toHaveBeenCalledWith('What about tonight?');
  });

  it('exposes accessible map landmark and keyboard-readable station list items in StationMap', () => {
    render(
      <StationMap
        lat={17.384}
        lon={78.4564}
        locationName="Hyderabad"
        openaqStatus="ok"
        openaqMessage="OK"
        stations={[
          {
            station_id: 1,
            name: 'Somajiguda TSPCB',
            provider: 'CPCB',
            lat: 17.42,
            lon: 78.45,
            distance_km: 4.1,
            measurements: [{ parameter: 'pm25', display_name: 'PM2.5', value: 27.9, unit: 'µg/m³', is_stale: false, freshness_minutes: 15 }],
          },
        ]}
      />
    );

    expect(screen.getByRole('region', { name: /Interactive air quality monitoring map near Hyderabad/i })).toBeInTheDocument();
    expect(screen.getByRole('list', { name: /Nearby monitoring stations summary/i })).toBeInTheDocument();
    expect(screen.getByRole('listitem')).toHaveTextContent('Somajiguda TSPCB');
  });

  it('renders TrendChartPanel figure caption summary for screen readers', () => {
    render(
      <TrendChartPanel
        trend24h={[{ timestamp: '2026-11-29T10:00:00Z', label: '10:00 UTC', pm25: 29.4, calculated_aqi: 88 }]}
        trend7d={[{ timestamp: '2026-11-29T00:00:00Z', label: 'Sun', pm25: 30.1, calculated_aqi: 90 }]}
      />
    );

    expect(screen.getByRole('figure', { name: /24-hour PM2\.5 \(µg\/m³\) trend chart/i })).toBeInTheDocument();
    expect(screen.getByText(/Showing 1 points for PM2\.5/i)).toBeInTheDocument();
  });

  it('renders accessible progressbars for challenges and personal goals', () => {
    render(
      <>
        <CommunityChallengesSection
          challenges={[
            {
              id: 'chal-1',
              title: 'Metro Week',
              category_label: 'Commute',
              description: 'Take metro 3 times',
              participant_count: 12,
              progress_count: 2,
              target_count: 4,
              unit: 'trips',
              progress_pct: 50,
              joined: true,
              completed: false,
            },
          ]}
          busyId={null}
          onToggleChallenge={vi.fn()}
          onLogProgress={vi.fn()}
        />
        <PersonalGoalsAndBadges
          categoryOptions={[{ value: 'active_travel', label: 'Walk' }]}
          goalForm={{ title: '', category: 'active_travel', target_value: 5, unit: 'trips' }}
          setGoalForm={vi.fn()}
          goals={[
            { id: 'g-1', title: 'Cycle local errands', current_value: 3, target_value: 5, unit: 'trips', progress_pct: 60, completed: false },
          ]}
          achievements={[]}
          busyId={null}
          onCreateGoal={vi.fn()}
          onIncrementGoal={vi.fn()}
          onDeleteGoal={vi.fn()}
        />
      </>
    );

    expect(screen.getByRole('progressbar', { name: 'Metro Week progress' })).toHaveAttribute('aria-valuenow', '50');
    expect(screen.getByRole('progressbar', { name: 'Cycle local errands progress' })).toHaveAttribute('aria-valuenow', '60');
  });

  it('renders accessible figure summaries and polite explanation container in SimulatorResultsCard', () => {
    render(
      <SimulatorResultsCard
        result={{
          id: 'sim-1',
          scenario_label: 'Metro Switch',
          commute_per_trip_base_kg: 1.54,
          commute_per_trip_alt_kg: 0.32,
          weekly_distance_km: 90,
          reduction_pct: 79,
          total_weekly_saved_kg: 14.5,
          total_monthly_saved_kg: 62.8,
          total_yearly_saved_kg: 754,
        }}
        loadingInit={false}
        modeChartData={[{ name: 'Petrol', weeklyCo2: 15.4, fill: '#E57B43' }]}
        breakdownChartData={[{ name: 'Commute', weeklyKg: 12.2, fill: '#123C32' }]}
        aiResult={{ explanation: 'Deterministic grounded savings summary.', ai_provider_status: 'fallback_deterministic', practical_takeaways: ['Use transit 3 days'] }}
        explaining={false}
        calculating={false}
        onExplainImpact={vi.fn()}
      />
    );

    expect(screen.getByRole('figure', { name: /Weekly commute CO2e across modes bar chart/i })).toBeInTheDocument();
    expect(screen.getByRole('figure', { name: /Weekly avoided CO2e breakdown bar chart/i })).toBeInTheDocument();
    expect(screen.getByText('Deterministic grounded savings summary.')).toBeInTheDocument();
  });

  it('catches unexpected UI exceptions cleanly via semantic ErrorBoundary alert', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const CrashWidget = () => {
      throw new Error('Simulated render crash');
    };
    render(
      <ErrorBoundary>
        <CrashWidget />
      </ErrorBoundary>
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Something went wrong');
    expect(screen.getByRole('button', { name: 'Reload Aervana' })).toBeInTheDocument();
    spy.mockRestore();
  });

  it('validates RegisterPage inputs accessibly before submission', () => {
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>
    );

    expect(screen.getByRole('heading', { level: 1, name: 'Join Aervana' })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Full name/i), { target: { value: 'Rishik' } });
    fireEvent.change(screen.getByLabelText(/Email address/i), { target: { value: 'rishik@example.com' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'weak' } });
    fireEvent.click(screen.getByRole('button', { name: /Create Account/i }));

    expect(screen.getByRole('alert')).toHaveTextContent(/at least 8 characters/i);
  });
});
