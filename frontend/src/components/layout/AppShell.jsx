import { useState } from 'react';
import MobileBottomNav from './MobileBottomNav';
import NavigationDrawer from './NavigationDrawer';
import Sidebar from './Sidebar';
import TopHeader from './TopHeader';

export default function AppShell({ title, children }) {
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-surface text-on-surface">
      <Sidebar />
      <NavigationDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} />

      <div className="flex-1 flex flex-col min-w-0">
        <TopHeader title={title} onOpenDrawer={() => setDrawerOpen(true)} />
        <main className="flex-1 p-lg lg:p-xl max-w-[1360px] w-full mx-auto flex flex-col gap-xl min-w-0">
          {children}
        </main>
        <MobileBottomNav />
      </div>
    </div>
  );
}
