import { useState } from 'react';
import MobileBottomNav from './MobileBottomNav';
import NavigationDrawer from './NavigationDrawer';
import Sidebar from './Sidebar';
import TopHeader from './TopHeader';

export default function AppShell({ title, children }) {
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-surface text-on-surface">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:min-h-[44px] focus:inline-flex focus:items-center focus:px-lg focus:py-sm focus:rounded-md focus:bg-primary focus:text-on-primary focus:font-label focus:text-label-md focus:shadow-card focus:outline-none focus:ring-2 focus:ring-secondary"
      >
        Skip to main content
      </a>
      <Sidebar />
      <NavigationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0">
        <TopHeader title={title} onOpenDrawer={() => setDrawerOpen(true)} />
        <main
          id="main-content"
          tabIndex={-1}
          className="flex-1 p-lg lg:p-xl max-w-[1360px] w-full mx-auto flex flex-col gap-xl min-w-0 focus:outline-none"
        >
          {children}
        </main>
        <MobileBottomNav />
      </div>
    </div>
  );
}
