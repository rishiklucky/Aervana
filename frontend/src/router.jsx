import { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { GuestOnlyRoute, ProtectedRoute } from './components/auth/ProtectedRoute';

const LandingPage = lazy(() => import('./pages/LandingPage'));
const LoginPage = lazy(() => import('./pages/LoginPage'));
const RegisterPage = lazy(() => import('./pages/RegisterPage'));
const OnboardingPage = lazy(() => import('./pages/OnboardingPage'));
const OverviewPage = lazy(() => import('./pages/OverviewPage'));
const AirQualityPage = lazy(() => import('./pages/AirQualityPage'));
const DailyActionPlanPage = lazy(() => import('./pages/DailyActionPlanPage'));
const AiAssistantPage = lazy(() => import('./pages/AiAssistantPage'));
const ImpactSimulatorPage = lazy(() => import('./pages/ImpactSimulatorPage'));
const CommunityPage = lazy(() => import('./pages/CommunityPage'));
const ProfileSettingsPage = lazy(() => import('./pages/ProfileSettingsPage'));

function RouteLoader() {
  return (
    <div className="min-h-screen bg-surface flex items-center justify-center p-lg">
      <div className="px-lg py-md rounded-lg bg-surface-container-lowest border border-outline-variant shadow-subtle font-label text-label-md text-on-surface-variant">
        Loading Aervana...
      </div>
    </div>
  );
}

export default function AppRouter() {
  return (
    <Suspense fallback={<RouteLoader />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />

        <Route element={<GuestOnlyRoute />}>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
        </Route>

        <Route element={<ProtectedRoute />}>
          <Route path="/onboarding" element={<OnboardingPage />} />
          <Route path="/dashboard" element={<OverviewPage />} />
          <Route path="/overview" element={<Navigate to="/dashboard" replace />} />
          <Route path="/air-quality" element={<AirQualityPage />} />
          <Route path="/my-plan" element={<DailyActionPlanPage />} />
          <Route path="/action-plan" element={<Navigate to="/my-plan" replace />} />
          <Route path="/ai-assistant" element={<AiAssistantPage />} />
          <Route path="/ai" element={<Navigate to="/ai-assistant" replace />} />
          <Route path="/impact-simulator" element={<ImpactSimulatorPage />} />
          <Route path="/simulator" element={<Navigate to="/impact-simulator" replace />} />
          <Route path="/community" element={<CommunityPage />} />
          <Route path="/settings" element={<ProfileSettingsPage />} />
          <Route path="/profile" element={<Navigate to="/settings" replace />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
