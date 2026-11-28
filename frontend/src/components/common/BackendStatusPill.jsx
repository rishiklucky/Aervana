import { RefreshCw, Wifi, WifiOff } from 'lucide-react';
import { useAppSession } from '../../context/AppSessionContext';

export default function BackendStatusPill({ showAction = false }) {
  const { backendState, refreshBackendStatus } = useAppSession();
  const isConnected = backendState.status === 'connected';
  const isChecking = backendState.status === 'checking';

  return (
    <div className="inline-flex items-center gap-xs flex-wrap">
      <span
        className={[
          'inline-flex items-center gap-xs px-md py-xs rounded-full border font-label text-label-sm',
          isConnected
            ? 'bg-primary-container text-on-primary-container border-tertiary/50'
            : isChecking
              ? 'bg-surface-container-low text-on-surface-variant border-outline-variant'
              : 'bg-warning-orange/15 text-on-surface border-warning-orange/40',
        ].join(' ')}
      >
        {isConnected ? (
          <Wifi className="w-3.5 h-3.5 text-secondary shrink-0" aria-hidden="true" />
        ) : isChecking ? (
          <RefreshCw className="w-3.5 h-3.5 animate-spin text-secondary shrink-0" aria-hidden="true" />
        ) : (
          <WifiOff className="w-3.5 h-3.5 text-warning-orange shrink-0" aria-hidden="true" />
        )}
        <span>
          {isConnected
            ? `API Connected (${backendState.data?.app || 'FastAPI'})`
            : isChecking
              ? 'Connecting API...'
              : 'API Offline'}
        </span>
      </span>
      {showAction ? (
        <button
          type="button"
          onClick={refreshBackendStatus}
          className="inline-flex items-center gap-xs px-sm py-xs rounded text-label-sm font-label text-secondary hover:bg-primary-container transition-colors duration-state-change"
        >
          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Retry</span>
        </button>
      ) : null}
    </div>
  );
}
