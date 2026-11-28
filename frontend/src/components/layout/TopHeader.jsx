import { Bell, ChevronDown, MapPin, Menu, RefreshCw, Search } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { searchLocations } from '../../api/environmentApi';
import { useAuth } from '../../context/AuthContext';
import { useEnvironment } from '../../context/EnvironmentContext';
import { formatLocalTime } from '../../utils/environmentFormatters';
import { LOCATION_PRESETS } from '../../utils/profileOptions';
import BackendStatusPill from '../common/BackendStatusPill';

export default function TopHeader({ title, onOpenDrawer }) {
  const { user, updateLocation } = useAuth();
  const { snapshot, loading: envLoading, refreshEnvironment } = useEnvironment();
  const [pickerOpen, setPickerOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [geoResults, setGeoResults] = useState([]);
  const [geoLoading, setGeoLoading] = useState(false);
  const [geoError, setGeoError] = useState('');
  const [savingLocation, setSavingLocation] = useState(false);
  const locTriggerRef = useRef(null);

  useEffect(() => {
    if (!pickerOpen) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setPickerOpen(false);
        locTriggerRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [pickerOpen]);

  const activeLocationName = user?.active_location?.name || 'South Delhi · Hauz Khas';
  const filteredPresets = LOCATION_PRESETS.filter((loc) =>
    loc.name.toLowerCase().includes(query.trim().toLowerCase())
  );

  useEffect(() => {
    const q = query.trim();
    if (!pickerOpen || q.length < 2) {
      setGeoResults([]);
      setGeoError('');
      return undefined;
    }

    const timer = setTimeout(async () => {
      setGeoLoading(true);
      setGeoError('');
      try {
        const items = await searchLocations(q);
        setGeoResults(items);
      } catch (err) {
        setGeoResults([]);
        setGeoError(err?.message || 'No matching cities found.');
      } finally {
        setGeoLoading(false);
      }
    }, 350);

    return () => clearTimeout(timer);
  }, [pickerOpen, query]);

  const handleSelectLocation = async (locObj) => {
    setSavingLocation(true);
    try {
      await updateLocation(locObj);
      setPickerOpen(false);
      setQuery('');
      setGeoResults([]);
    } finally {
      setSavingLocation(false);
    }
  };

  const fetchedLabel = snapshot?.diagnostics?.fetched_at
    ? `Updated ${formatLocalTime(snapshot.diagnostics.fetched_at)}`
    : 'Syncing telemetry...';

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
              ref={locTriggerRef}
              type="button"
              onClick={() => setPickerOpen((prev) => !prev)}
              aria-expanded={pickerOpen}
              aria-label={`Change monitoring location (${activeLocationName})`}
              className="inline-flex items-center gap-xs min-h-[44px] px-md py-xs rounded-full bg-surface border border-outline-variant text-on-surface hover:border-secondary transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary self-start sm:self-auto max-w-full"
            >
              <MapPin className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
              <span className="font-label text-label-md truncate">{activeLocationName}</span>
              <ChevronDown className="w-3.5 h-3.5 text-on-surface-variant shrink-0" aria-hidden="true" />
            </button>
          </div>
        </div>

        <div className="flex items-center gap-xs sm:gap-sm shrink-0">
          <div className="hidden xl:flex">
            <BackendStatusPill />
          </div>
          <span className="hidden md:inline font-mono text-mono-sm text-on-surface-variant tabular-nums">
            {fetchedLabel}
          </span>
          <button
            type="button"
            onClick={refreshEnvironment}
            disabled={envLoading}
            aria-label="Refresh environmental telemetry"
            className="inline-flex items-center justify-center w-11 h-11 rounded-full bg-surface border border-outline-variant text-on-surface hover:bg-primary-container transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${envLoading ? 'animate-spin' : ''}`} aria-hidden="true" />
          </button>
          <Link
            to="/settings"
            aria-label="Notifications and alerts"
            className="relative inline-flex items-center justify-center w-11 h-11 rounded-full bg-surface border border-outline-variant text-on-surface hover:bg-primary-container transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
          >
            <Bell className="w-4 h-4" aria-hidden="true" />
            <span aria-hidden="true" className="absolute top-2.5 right-2.5 w-2 h-2 rounded-full bg-warning-orange" />
          </Link>
          <Link
            to="/settings"
            aria-label="Profile and settings"
            className="w-11 h-11 rounded-full bg-primary text-on-primary font-headline text-title-md inline-flex items-center justify-center border border-outline-variant focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary shrink-0"
          >
            {(user?.full_name || 'A').charAt(0).toUpperCase()}
          </Link>
        </div>
      </div>

      {pickerOpen ? (
        <div
          role="dialog"
          aria-label="Change monitoring location"
          className="border-t border-outline-variant bg-surface-container-lowest px-lg lg:px-xl py-md"
        >
          <div className="max-w-2xl flex flex-col gap-sm">
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-sm">
              <div className="relative flex-1 flex items-center">
                <Search className="w-4 h-4 text-on-surface-variant absolute left-3 pointer-events-none" />
                <label htmlFor="location-search-input" className="sr-only">
                  Search city or neighborhood globally
                </label>
                <input
                  id="location-search-input"
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search any city worldwide (e.g., Delhi, London, Tokyo)..."
                  className="w-full min-h-[44px] pl-10 pr-md py-sm rounded bg-surface border border-outline-variant text-body-md text-on-surface focus:outline-none focus:border-secondary"
                />
              </div>
              <button
                type="button"
                onClick={() => setPickerOpen(false)}
                className="min-h-[44px] px-md py-sm rounded bg-surface-container-low text-on-surface-variant font-label text-label-md hover:text-on-surface"
              >
                Close
              </button>
            </div>

            {geoLoading ? (
              <span className="font-body text-body-sm text-on-surface-variant">
                Searching Open-Meteo geocoding directory...
              </span>
            ) : geoError ? (
              <span className="font-body text-body-sm text-warning-orange">{geoError}</span>
            ) : null}

            {geoResults.length > 0 ? (
              <div className="flex flex-col gap-xs">
                <span className="font-label text-label-sm text-secondary">
                  Geocoding Results (Select to switch live monitoring)
                </span>
                <div className="flex flex-wrap gap-xs">
                  {geoResults.map((item) => (
                    <button
                      key={`${item.name}-${item.lat}-${item.lon}`}
                      type="button"
                      disabled={savingLocation}
                      onClick={() => handleSelectLocation(item)}
                      className="min-h-[44px] lg:min-h-[38px] px-md py-xs rounded-full border border-outline-variant bg-surface hover:border-secondary font-label text-label-sm text-on-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary"
                    >
                      {item.name}, {item.country}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}

            <div className="flex flex-col gap-xs">
              <span className="font-label text-label-sm text-on-surface-variant">
                Quick Presets
              </span>
              <div className="flex flex-wrap gap-xs">
                {filteredPresets.map((loc) => (
                  <button
                    key={loc.name}
                    type="button"
                    disabled={savingLocation}
                    onClick={() => handleSelectLocation(loc)}
                    className={[
                      'min-h-[44px] lg:min-h-[36px] px-md py-xs rounded-full border font-label text-label-sm transition-colors duration-state-change focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary',
                      loc.name === activeLocationName
                        ? 'bg-primary text-on-primary border-primary'
                        : 'bg-surface border-outline-variant text-on-surface hover:border-secondary',
                    ].join(' ')}
                  >
                    {loc.name}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </header>
  );
}
