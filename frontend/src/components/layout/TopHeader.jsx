import { Bell, ChevronDown, MapPin, Menu } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAppSession } from '../../context/AppSessionContext';
import BackendStatusPill from '../common/BackendStatusPill';

const PRESET_LOCATIONS = [
  'South Delhi · Hauz Khas',
  'Gurugram · DLF Phase IV',
  'Bengaluru · Indiranagar',
  'Mumbai · Bandra West',
];

export default function TopHeader({ title, onOpenDrawer }) {
  const { profile, updateLocation } = useAppSession();
  const [pickerOpen, setPickerOpen] = useState(false);
  const [query, setQuery] = useState('');

  const filteredLocations = PRESET_LOCATIONS.filter((loc) =>
    loc.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <header className="sticky top-0 z-30 glass-chrome border-b border-outline-variant">
      <div className="px-lg lg:px-xl py-md flex items-center justify-between gap-sm">
        <div className="flex items-center gap-sm lg:gap-md min-w-0">
          <button
            type="button"
            onClick={onOpenDrawer}
            aria-label="Open navigation menu"
            className="lg:hidden inline-flex items-center justify-center w-11 h-11 rounded-md bg-surface border border-outline-variant text-on-surface hover:bg-primary-container transition-colors duration-state-change shrink-0"
          >
            <Menu className="w-5 h-5" aria-hidden="true" />
          </button>

          <div className="flex flex-col sm:flex-row sm:items-center gap-xs sm:gap-md min-w-0">
            <h1 className="font-headline text-title-lg sm:text-headline-sm text-on-surface truncate">
              {title}
            </h1>
            <button
              type="button"
              onClick={() => setPickerOpen((prev) => !prev)}
              aria-expanded={pickerOpen}
              className="inline-flex items-center gap-xs px-md py-xs rounded-full bg-surface border border-outline-variant text-on-surface hover:border-secondary transition-colors duration-state-change self-start sm:self-auto max-w-full"
            >
              <MapPin className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
              <span className="font-label text-label-md truncate">{profile.location.name}</span>
              <ChevronDown className="w-3.5 h-3.5 text-on-surface-variant shrink-0" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div className="flex items-center gap-sm shrink-0">
          <div className="hidden xl:flex">
            <BackendStatusPill />
          </div>
          <span className="hidden md:inline font-mono text-mono-sm text-on-surface-variant tabular-nums">
            Sample · 06:05 AM
          </span>
          <Link
            to="/settings"
            aria-label="Notifications and alerts"
            className="relative inline-flex items-center justify-center w-10 h-10 rounded-full bg-surface border border-outline-variant text-on-surface hover:bg-primary-container transition-colors duration-state-change"
          >
            <Bell className="w-4 h-4" aria-hidden="true" />
            <span className="absolute top-2.5 right-2.5 w-2 h-2 rounded-full bg-warning-orange" />
          </Link>
          <Link
            to="/settings"
            aria-label="Profile and settings"
            className="w-10 h-10 rounded-full bg-primary text-on-primary font-headline text-title-md inline-flex items-center justify-center border border-outline-variant shrink-0"
          >
            {(profile.fullName || 'R').charAt(0).toUpperCase()}
          </Link>
        </div>
      </div>

      {pickerOpen ? (
        <div className="border-t border-outline-variant bg-surface-container-lowest px-lg lg:px-xl py-md">
          <div className="max-w-xl flex flex-col gap-sm">
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-sm">
              <label htmlFor="location-search-input" className="sr-only">
                Search neighborhood or monitoring zone
              </label>
              <input
                id="location-search-input"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search city or monitoring zone..."
                className="flex-1 min-h-[44px] px-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
              />
              <button
                type="button"
                onClick={() => setPickerOpen(false)}
                className="min-h-[44px] px-md py-sm rounded bg-surface-container-low text-on-surface-variant font-label text-label-md hover:text-on-surface"
              >
                Close
              </button>
            </div>
            <div className="flex flex-wrap gap-xs">
              {filteredLocations.map((loc) => (
                <button
                  key={loc}
                  type="button"
                  onClick={() => {
                    updateLocation(loc);
                    setPickerOpen(false);
                    setQuery('');
                  }}
                  className={[
                    'px-md py-xs rounded-full border font-label text-label-sm transition-colors duration-state-change',
                    loc === profile.location.name
                      ? 'bg-primary text-on-primary border-primary'
                      : 'bg-surface border-outline-variant text-on-surface hover:border-secondary',
                  ].join(' ')}
                >
                  {loc}
                </button>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </header>
  );
}
