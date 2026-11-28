import {
  Calculator,
  Home,
  LayoutDashboard,
  Leaf,
  ListChecks,
  Settings,
  SlidersHorizontal,
  Sparkles,
  User,
  Users,
  Wind,
} from 'lucide-react';

export const PRIMARY_NAV_ITEMS = [
  { label: 'Dashboard', shortLabel: 'Home', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Air Quality', shortLabel: 'Air Quality', to: '/air-quality', icon: Wind },
  { label: 'My Plan', shortLabel: 'My Plan', to: '/my-plan', icon: ListChecks },
  { label: 'AI Assistant', shortLabel: 'AI', to: '/ai-assistant', icon: Sparkles },
  { label: 'Impact Simulator', shortLabel: 'Simulator', to: '/impact-simulator', icon: Calculator },
  { label: 'Community', shortLabel: 'Community', to: '/community', icon: Users },
  { label: 'Profile & Settings', shortLabel: 'Settings', to: '/settings', icon: Settings },
];

export const SECONDARY_NAV_ITEMS = [
  { label: 'Household Setup', to: '/onboarding', icon: SlidersHorizontal },
  { label: 'Landing Page', to: '/', icon: Leaf },
];

export const MOBILE_BOTTOM_TABS = [
  { label: 'Home', to: '/dashboard', icon: Home },
  { label: 'Air Quality', to: '/air-quality', icon: Wind },
  { label: 'My Plan', to: '/my-plan', icon: ListChecks },
  { label: 'AI', to: '/ai-assistant', icon: Sparkles },
  { label: 'Profile', to: '/settings', icon: User },
];
