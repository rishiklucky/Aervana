import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { fetchBootstrapMeta, fetchHealth } from '../api/client';
import { AppSessionProvider } from '../context/AppSessionContext';
import AppRouter from '../router';

vi.mock('../api/client', () => ({
  fetchHealth: vi.fn().mockResolvedValue({
    status: 'ok',
    app: 'Aervana',
    version: '0.1.0',
    environment: 'test',
    database: { configured: false, status: 'not_configured' },
  }),
  fetchBootstrapMeta: vi.fn().mockResolvedValue({
    app: 'Aervana',
    tagline: 'Breathe Better. Live Brighter.',
    phase: 'Phase 1 — Foundation & UI Shell',
    aqi_standard: 'US EPA 40 CFR Part 58 Appendix G',
  }),
}));

vi.mock('recharts', async () => {
  const actual = await vi.importActual('recharts');
  return {
    ...actual,
    ResponsiveContainer: ({ children }) => (
      <div style={{ width: 600, height: 240 }}>{children}</div>
    ),
  };
});

afterEach(() => {
  cleanup();
});

async function renderAt(route) {
  render(
    <AppSessionProvider>
      <MemoryRouter
        initialEntries={[route]}
        future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
      >
        <AppRouter />
      </MemoryRouter>
    </AppSessionProvider>
  );
  await waitFor(() => {
    expect(fetchHealth).toHaveBeenCalled();
    expect(fetchBootstrapMeta).toHaveBeenCalled();
  });
}

describe('Phase 1 Initial Pages & Routing', () => {
  it('renders LandingPage with tagline and connected backend pill', async () => {
    await renderAt('/');
    expect(
      await screen.findByRole('heading', { name: 'Breathe Better. Live Brighter.' })
    ).toBeInTheDocument();
    expect(await screen.findByText(/API Connected/i)).toBeInTheDocument();
  });

  it.each([
    ['/dashboard', /Good morning/i],
    ['/air-quality', 'Air Quality Monitoring'],
    ['/my-plan', 'Daily Action Plan'],
    ['/ai-assistant', 'Your Personal Air Quality Assistant'],
    ['/impact-simulator', 'Environmental Impact Simulator'],
    ['/community', 'Community Challenges'],
    ['/settings', 'Profile & Settings'],
  ])('renders %s route with expected heading', async (route, expectedHeading) => {
    await renderAt(route);
    expect(
      await screen.findByRole('heading', { level: 1, name: expectedHeading })
    ).toBeInTheDocument();
  });

  it('renders LoginPage and RegisterPage cleanly', async () => {
    await renderAt('/login');
    expect(await screen.findByRole('heading', { name: 'Sign in to Aervana' })).toBeInTheDocument();
    cleanup();
    await renderAt('/register');
    expect(await screen.findByRole('heading', { name: 'Join Aervana' })).toBeInTheDocument();
  });

  it('steps through OnboardingPage wizard', async () => {
    await renderAt('/onboarding');
    expect(await screen.findByText('Where do you monitor air quality?')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));
    expect(screen.getByText('Who lives in your household?')).toBeInTheDocument();
  });

  it('recalculates commute emissions live on ImpactSimulatorPage', async () => {
    await renderAt('/impact-simulator');
    expect(await screen.findByText('734.8 kg')).toBeInTheDocument();
    const sliders = screen.getAllByRole('slider');
    fireEvent.change(sliders[0], { target: { value: '30' } });
    expect(screen.getByText('30 km')).toBeInTheDocument();
  });
});
