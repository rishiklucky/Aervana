import { NavLink } from 'react-router-dom';
import { MOBILE_BOTTOM_TABS } from './navItems';

export default function MobileBottomNav() {
  return (
    <nav
      aria-label="Mobile Navigation"
      className="md:hidden sticky bottom-0 z-30 glass-chrome border-t border-outline-variant px-xs py-xs grid grid-cols-5 items-center"
    >
      {MOBILE_BOTTOM_TABS.map(({ label, to, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) =>
            [
              'min-h-[44px] flex flex-col items-center justify-center gap-xs rounded-md px-xs transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary',
              isActive ? 'text-primary font-semibold' : 'text-on-surface-variant',
            ].join(' ')
          }
        >
          <Icon className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span className="font-label text-[11px] leading-tight truncate max-w-full">
            {label}
          </span>
        </NavLink>
      ))}
    </nav>
  );
}
