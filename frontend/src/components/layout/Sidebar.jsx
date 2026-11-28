import { LogOut } from 'lucide-react';
import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import BrandLogo from '../common/BrandLogo';
import { PRIMARY_NAV_ITEMS, SECONDARY_NAV_ITEMS } from './navItems';

export default function Sidebar() {
  const { logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <>
      {/* Tablet Compact Rail (768px - 1023px) */}
      <aside
        aria-label="Compact tablet navigation"
        className="hidden md:flex lg:hidden w-[76px] shrink-0 flex-col items-center justify-between bg-surface-container-lowest border-r border-outline-variant sticky top-0 h-screen py-lg px-sm z-20"
      >
        <div className="flex flex-col items-center gap-lg w-full">
          <NavLink
            to="/"
            aria-label="Aervana Home"
            className="w-10 h-10 rounded-md flex items-center justify-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
          >
            <img
              src="/assets/aervana-logo.svg"
              alt="Aervana logo"
              className="w-8 h-8 rounded-sm border border-outline-variant"
            />
          </NavLink>
          <nav className="flex flex-col items-center gap-xs w-full" aria-label="Tablet Primary">
            {PRIMARY_NAV_ITEMS.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                title={label}
                aria-label={label}
                className={({ isActive }) =>
                  [
                    'w-11 h-11 rounded-md flex items-center justify-center transition-colors duration-state-change',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary',
                    isActive
                      ? 'bg-primary-container text-primary shadow-subtle'
                      : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface',
                  ].join(' ')
                }
              >
                <Icon className="w-5 h-5" aria-hidden="true" />
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="flex flex-col items-center gap-xs w-full">
          {SECONDARY_NAV_ITEMS.map(({ label, to, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              title={label}
              aria-label={label}
              className="w-11 h-11 rounded-md flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface transition-colors duration-state-change"
            >
              <Icon className="w-5 h-5" aria-hidden="true" />
            </NavLink>
          ))}
          <button
            type="button"
            onClick={handleLogout}
            title="Sign Out"
            aria-label="Sign Out"
            className="w-11 h-11 rounded-md flex items-center justify-center text-on-surface-variant hover:bg-warning-orange/15 hover:text-on-surface transition-colors duration-state-change"
          >
            <LogOut className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>
      </aside>

      {/* Desktop Full Sidebar (1024px+) */}
      <aside
        aria-label="Desktop sidebar navigation"
        className="hidden lg:flex lg:w-[260px] lg:shrink-0 lg:flex-col lg:justify-between bg-surface-container-lowest border-r border-outline-variant sticky top-0 h-screen p-lg z-20"
      >
        <div className="flex flex-col gap-xl overflow-y-auto">
          <div className="px-sm">
            <BrandLogo to="/" showTagline />
          </div>

          <nav aria-label="Primary" className="flex flex-col gap-xs">
            {PRIMARY_NAV_ITEMS.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  [
                    'flex items-center gap-md px-md py-sm rounded-md font-label text-label-lg transition-colors duration-state-change',
                    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary',
                    isActive
                      ? 'bg-primary-container text-primary font-semibold'
                      : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface',
                  ].join(' ')
                }
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{label}</span>
              </NavLink>
            ))}
          </nav>

          <div className="pt-md border-t border-outline-variant flex flex-col gap-xs">
            <span className="px-md font-label text-label-sm text-on-surface-variant">
              Workspace Setup
            </span>
            {SECONDARY_NAV_ITEMS.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  [
                    'flex items-center gap-md px-md py-sm rounded-md font-label text-label-md transition-colors duration-state-change',
                    isActive
                      ? 'bg-primary-container text-primary'
                      : 'text-on-surface-variant hover:bg-surface-container-low hover:text-on-surface',
                  ].join(' ')
                }
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{label}</span>
              </NavLink>
            ))}
            <button
              type="button"
              onClick={handleLogout}
              className="flex items-center gap-md px-md py-sm rounded-md font-label text-label-md text-on-surface-variant hover:bg-warning-orange/15 hover:text-on-surface transition-colors duration-state-change text-left"
            >
              <LogOut className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>

        <div className="bg-surface border border-outline-variant rounded-md p-md flex flex-col gap-xs">
          <span className="font-label text-label-sm text-on-surface">
            Sample environmental data
          </span>
          <span className="font-body text-body-sm text-on-surface-variant">
            Account &amp; family context persisted. Live air telemetry connects in Phase 3.
          </span>
        </div>
      </aside>
    </>
  );
}
