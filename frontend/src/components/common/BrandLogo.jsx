import { Link } from 'react-router-dom';

export default function BrandLogo({ to = '/', showTagline = false, size = 'md' }) {
  const imgSize = size === 'sm' ? 'w-7 h-7' : 'w-8 h-8';
  return (
    <Link
      to={to}
      className="inline-flex min-h-[44px] py-1 items-center gap-sm rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-secondary shrink-0"
    >
      <img
        src="/assets/aervana-logo.svg"
        alt="Aervana logo"
        className={`${imgSize} rounded-sm object-contain border border-outline-variant bg-surface-container-lowest`}
      />
      <div className="flex flex-col leading-none">
        <span className="font-headline text-title-lg text-primary tracking-tight">Aervana</span>
        {showTagline ? (
          <span className="font-body text-body-sm text-on-surface-variant hidden sm:inline">
            Breathe Better. Live Brighter.
          </span>
        ) : null}
      </div>
    </Link>
  );
}
