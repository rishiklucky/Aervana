import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

export function ProtectedRoute() {
  const { isAuthenticated, isAuthLoading } = useAuth();
  const location = useLocation();

  if (isAuthLoading) {
    return (
      <div className="min-h-screen bg-surface flex items-center justify-center p-lg">
        <div
          role="status"
          aria-live="polite"
          className="px-lg py-md rounded-lg bg-surface-container-lowest border border-outline-variant shadow-subtle font-label text-label-md text-on-surface-variant"
        >
          Verifying your Aervana session...
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <Outlet />;
}

export function GuestOnlyRoute() {
  const { isAuthenticated, isAuthLoading, user } = useAuth();

  if (isAuthLoading) {
    return (
      <div className="min-h-screen bg-surface flex items-center justify-center p-lg">
        <div
          role="status"
          aria-live="polite"
          className="px-lg py-md rounded-lg bg-surface-container-lowest border border-outline-variant shadow-subtle font-label text-label-md text-on-surface-variant"
        >
          Loading Aervana...
        </div>
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to={user?.onboarding_completed ? '/dashboard' : '/onboarding'} replace />;
  }

  return <Outlet />;
}
