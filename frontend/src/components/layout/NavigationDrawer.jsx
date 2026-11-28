import { LogOut, X } from 'lucide-react';
import { useEffect } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import BackendStatusPill from '../common/BackendStatusPill';
import BrandLogo from '../common/BrandLogo';
import { PRIMARY_NAV_ITEMS, SECONDARY_NAV_ITEMS } from './navItems';

export default function NavigationDrawer({ open, onClose }) {
  const { logout } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    if (!open) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const handleLogout = async () => {
    await logout();
    onClose();
    navigate('/login');
  };

  return (
    <div
      className="fixed inset-0 z-50 lg:hidden flex"
      role="dialog"
      aria-modal="true"
      aria-label="Navigation menu"
    >
      <div
        className="fixed inset-0 bg-primary/25 backdrop-blur-xs"
        onClick={onClose}
        aria-hidden="true"
      />
      <div className="relative w-72 max-w-[85vw] bg-surface-container-lowest border-r border-outline-variant h-full p-lg flex flex-col justify-between overflow-y-auto shadow-elevated">
        <div className="flex flex-col gap-xl">
          <div className="flex items-center justify-between gap-sm">
            <BrandLogo to="/" />
            <button
              type="button"
              onClick={onClose}
              aria-label="Close navigation menu"
              className="w-11 h-11 rounded-md inline-flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
            >
              <X className="w-5 h-5" aria-hidden="true" />
            </button>
          </div>

          <nav aria-label="Drawer Primary" className="flex flex-col gap-xs">
            {PRIMARY_NAV_ITEMS.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={onClose}
                className={({ isActive }) =>
                  [
                    'min-h-[44px] flex items-center gap-md px-md py-sm rounded-md font-label text-label-lg transition-colors duration-state-change',
                    isActive
                      ? 'bg-primary-container text-primary font-semibold'
                      : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface',
                  ].join(' ')
                }
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>

          <div className="pt-md border-t border-outline-variant flex flex-col gap-xs">
            {SECONDARY_NAV_ITEMS.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={onClose}
                className="min-h-[44px] flex items-center gap-md px-md py-sm rounded-md font-label text-label-md text-on-surface-variant hover:bg-surface-container-low"
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
            <button
              type="button"
              onClick={handleLogout}
              className="min-h-[44px] flex items-center gap-md px-md py-sm rounded-md font-label text-label-md text-on-surface-variant hover:bg-warning-orange/15 hover:text-on-surface text-left"
            >
              <LogOut className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>

        <div className="pt-md border-t border-outline-variant flex flex-col gap-sm">
          <BackendStatusPill showAction />
          <p className="font-body text-body-sm text-on-surface-variant">
            Account &amp; family context connected to MongoDB Atlas.
          </p>
        </div>
      </div>
    </div>
  );
}
