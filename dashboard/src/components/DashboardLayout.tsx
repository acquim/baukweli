import { useState, useEffect } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth0 } from '@auth0/auth0-react';
import { useQuery } from '@tanstack/react-query';
import { LayoutDashboard, Shield, Users, Building2, Menu, X, LogOut, Settings, Globe, AlertTriangle, RefreshCw, Ticket, ClipboardCheck, Upload, Compass, GitMerge } from 'lucide-react';
import { NotificationBell } from '@/components/NotificationBell';
import { api } from '@/lib/api';
import { PlatformProvider, usePlatform } from '@/contexts/PlatformContext';
import { OrgSelector } from '@/components/OrgSelector';

function BaukweliCube({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="240 110 320 330" fill="none" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="bc-top" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#2A3F52" /><stop offset="100%" stopColor="#1A2B3C" />
        </linearGradient>
        <linearGradient id="bc-left" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#142230" /><stop offset="100%" stopColor="#0E1A26" />
        </linearGradient>
        <linearGradient id="bc-right" x1="100%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#1E3344" /><stop offset="100%" stopColor="#152636" />
        </linearGradient>
        <clipPath id="bc-clipTop"><polygon points="400,125 540,205 400,285 260,205" /></clipPath>
        <clipPath id="bc-clipLeft"><polygon points="260,205 400,285 400,425 260,345" /></clipPath>
        <clipPath id="bc-clipRight"><polygon points="400,285 540,205 540,345 400,425" /></clipPath>
      </defs>
      {/* Cube faces */}
      <polygon points="400,125 540,205 400,285 260,205" fill="url(#bc-top)" opacity="0.95" />
      <polygon points="260,205 400,285 400,425 260,345" fill="url(#bc-left)" opacity="0.95" />
      <polygon points="400,285 540,205 540,345 400,425" fill="url(#bc-right)" opacity="0.95" />
      {/* Edge lines */}
      <g stroke="#00F2FF" strokeOpacity="0.3" strokeWidth="1.2" fill="none">
        <line x1="400" y1="125" x2="540" y2="205" /><line x1="540" y1="205" x2="400" y2="285" />
        <line x1="400" y1="285" x2="260" y2="205" /><line x1="260" y1="205" x2="400" y2="125" />
        <line x1="260" y1="205" x2="260" y2="345" /><line x1="260" y1="345" x2="400" y2="425" />
        <line x1="400" y1="285" x2="400" y2="425" /><line x1="540" y1="205" x2="540" y2="345" />
        <line x1="540" y1="345" x2="400" y2="425" />
      </g>
      {/* Circuit traces — top */}
      <g clipPath="url(#bc-clipTop)">
        <line x1="295" y1="185" x2="435" y2="265" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25" />
        <line x1="330" y1="165" x2="470" y2="245" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25" />
        <line x1="365" y1="145" x2="505" y2="225" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25" />
        <line x1="330" y1="225" x2="470" y2="145" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25" />
        <line x1="365" y1="245" x2="505" y2="165" stroke="#00F2FF" strokeWidth="0.6" strokeOpacity="0.25" />
        <polyline points="310,210 350,190 350,170 400,195" stroke="#00F2FF" strokeWidth="1" strokeOpacity="0.5" fill="none" />
        <polyline points="400,195 450,220 490,200" stroke="#00F2FF" strokeWidth="1" strokeOpacity="0.5" fill="none" />
        <circle cx="350" cy="190" r="2" fill="#00F2FF" opacity="0.6" />
        <circle cx="400" cy="195" r="2" fill="#00F2FF" opacity="0.6" />
        <circle cx="450" cy="220" r="2" fill="#00F2FF" opacity="0.6" />
      </g>
      {/* Circuit traces — left */}
      <g clipPath="url(#bc-clipLeft)">
        <line x1="300" y1="230" x2="300" y2="330" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2" />
        <line x1="330" y1="245" x2="330" y2="355" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2" />
        <line x1="360" y1="260" x2="360" y2="380" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2" />
        <polyline points="285,250 285,280 310,295 310,330 340,345" stroke="#00F2FF" strokeWidth="0.8" strokeOpacity="0.45" fill="none" />
        <circle cx="285" cy="280" r="1.5" fill="#00F2FF" opacity="0.5" />
        <circle cx="310" cy="295" r="1.5" fill="#00F2FF" opacity="0.5" />
      </g>
      {/* Circuit traces — right */}
      <g clipPath="url(#bc-clipRight)">
        <line x1="440" y1="260" x2="440" y2="380" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2" />
        <line x1="470" y1="245" x2="470" y2="355" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2" />
        <line x1="500" y1="230" x2="500" y2="330" stroke="#00F2FF" strokeWidth="0.5" strokeOpacity="0.2" />
        <polyline points="415,350 445,335 445,290 475,275" stroke="#00F2FF" strokeWidth="0.8" strokeOpacity="0.45" fill="none" />
        <circle cx="445" cy="335" r="1.5" fill="#00F2FF" opacity="0.5" />
        <circle cx="445" cy="290" r="1.5" fill="#00F2FF" opacity="0.4" />
      </g>
      {/* Intelligence node */}
      <circle cx="540" cy="205" r="7" fill="#00F2FF" opacity="0.9" />
      <circle cx="540" cy="205" r="4" fill="#FFFFFF" opacity="0.85" />
      <circle cx="540" cy="205" r="12" fill="none" stroke="#00F2FF" strokeWidth="1" opacity="0.35" />
    </svg>
  );
}

const baseNavItems = [
  { to: '/', icon: LayoutDashboard, label: 'Overview' },
  { to: '/buildings', icon: Building2, label: 'Buildings' },
  { to: '/tickets', icon: Ticket, label: 'Tickets' },
  { to: '/liability', icon: Shield, label: 'Liability Shield' },
  { to: '/vendors', icon: Users, label: 'Vendors' },
];

const importNavItem = { to: '/import', icon: Upload, label: 'Import' };

const onboardingNavItem = { to: '/onboarding', icon: Compass, label: 'Onboarding' };

const erpMappingNavItem = { to: '/erp-mapping', icon: GitMerge, label: 'ERP Mapping' };

const settingsNavItem = { to: '/settings', icon: Settings, label: 'Settings' };

const complianceNavItem = { to: '/compliance', icon: ClipboardCheck, label: 'Compliance' };

const platformNavItem = { to: '/organizations', icon: Globe, label: 'Organizations' };

const ROLE_LABELS: Record<string, string> = {
  admin: 'Admin',
  pm: 'Property Manager',
  caretaker: 'Caretaker',
  auditor: 'Auditor',
  viewer: 'Viewer',
  manager: 'Property Manager',
  inspector: 'Caretaker',
};

const ROLE_COLORS: Record<string, string> = {
  admin: '#FF3B30',
  pm: '#00F2FF',
  caretaker: '#00C853',
  auditor: '#8FA3B8',
  viewer: '#5A7A94',
  manager: '#00F2FF',
  inspector: '#00C853',
};

function SuspensionOverlay({ status, onRefresh, onLogout }: {
  status: string;
  onRefresh: () => void;
  onLogout: () => void;
}) {
  const [refreshing, setRefreshing] = useState(false);
  const isSuspended = status === 'suspended';

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[100] flex items-center justify-center"
      style={{ backgroundColor: 'var(--bg-primary)' }}
    >
      <div className="flex flex-col items-center text-center max-w-md px-6">
        <BaukweliCube size={64} />
        <div className="mt-6 mb-2">
          <span className="text-lg font-semibold" style={{ color: 'var(--text-light)' }}>BAU</span>
          <span className="text-lg font-semibold" style={{ color: 'var(--accent)' }}>KWELI</span>
        </div>

        <div
          className="flex items-center gap-2 mt-6 mb-3 px-4 py-2 rounded-lg"
          style={{
            backgroundColor: isSuspended ? 'rgba(255, 59, 48, 0.1)' : 'rgba(245, 166, 35, 0.1)',
            border: `1px solid ${isSuspended ? 'rgba(255, 59, 48, 0.3)' : 'rgba(245, 166, 35, 0.3)'}`,
          }}
        >
          <AlertTriangle size={20} style={{ color: isSuspended ? '#FF3B30' : '#F5A623' }} />
          <span
            className="text-base font-bold"
            style={{ color: isSuspended ? '#FF3B30' : '#F5A623' }}
          >
            {isSuspended ? 'Organization Suspended' : 'Setup in Progress'}
          </span>
        </div>

        <p className="text-sm mt-2" style={{ color: 'var(--text-secondary)' }}>
          {isSuspended
            ? 'Your organization has been suspended. All access to the dashboard is blocked. Please contact your administrator or Baukweli support to resolve this issue.'
            : 'Your organization is still being set up. You will be able to access the dashboard once setup is complete.'}
        </p>

        <div className="flex gap-3 mt-8">
          <button
            onClick={handleRefresh}
            disabled={refreshing}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer transition-opacity"
            style={{
              backgroundColor: 'var(--accent)',
              color: '#fff',
              opacity: refreshing ? 0.7 : 1,
            }}
          >
            <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} />
            {refreshing ? 'Checking...' : 'Refresh Status'}
          </button>
          <button
            onClick={onLogout}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium cursor-pointer"
            style={{
              backgroundColor: 'transparent',
              color: 'var(--text-secondary)',
              border: '1px solid var(--border)',
            }}
          >
            <LogOut size={16} />
            Log Out
          </button>
        </div>
      </div>
    </div>
  );
}

function DashboardLayoutInner() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { profile, setProfile, isPlatformUser, scopeOrgId, scopeOrgName, scopeOrgStatus } = usePlatform();
  const { user, logout, isAuthenticated } = useAuth0();
  const location = useLocation();

  // Re-fetch profile on every route change to pick up role updates
  useEffect(() => {
    if (isAuthenticated) {
      api.getMe().then(setProfile).catch(() => {});
    }
  }, [isAuthenticated, location.pathname, setProfile]);

  // Full-page suspension overlay for non-platform users in non-active orgs
  const tenantStatus = profile?.tenant_status;
  const showSuspensionOverlay = profile && !isPlatformUser && tenantStatus && tenantStatus !== 'active';

  if (showSuspensionOverlay) {
    return (
      <SuspensionOverlay
        status={tenantStatus}
        onRefresh={async () => {
          const updated = await api.getMe();
          setProfile(updated);
        }}
        onLogout={() => logout({ logoutParams: { returnTo: window.location.origin } })}
      />
    );
  }

  const role = profile?.role;
  const showCompliance = role === 'admin' || role === 'pm' || role === 'auditor';
  const showImport = role === 'admin' || role === 'pm';
  const showSettings = role === 'admin' || role === 'pm';

  // Fetch critical gap count for compliance badge
  const { data: complianceOverview } = useQuery({
    queryKey: ['compliance-overview-badge', scopeOrgId],
    queryFn: () => api.getComplianceOverview(scopeOrgId),
    enabled: showCompliance,
    refetchInterval: 5 * 60 * 1000, // every 5 minutes
    staleTime: 2 * 60 * 1000,
  });
  const criticalGapCount = complianceOverview?.critical_gap_count ?? 0;

  const navItems = [
    ...(isPlatformUser ? [platformNavItem] : []),
    ...baseNavItems,
    ...(showCompliance ? [complianceNavItem] : []),
    ...(showImport ? [importNavItem, onboardingNavItem, erpMappingNavItem] : []),
    ...(showSettings ? [settingsNavItem] : []),
  ];

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 md:hidden"
          style={{
            backgroundColor: 'rgba(0, 0, 0, 0.6)',
            animation: 'fadeInBackdrop 0.2s ease-out',
          }}
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`
          fixed inset-y-0 left-0 z-50 w-64 flex-shrink-0 flex flex-col border-r
          transform transition-transform duration-300 ease-out
          md:relative md:translate-x-0
          ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
        `}
        style={{
          backgroundColor: 'var(--bg-card)',
          borderColor: 'var(--border)',
          animation: sidebarOpen ? 'slideIn 0.3s ease-out' : undefined,
        }}
      >
        <div className="flex items-center justify-between px-6 py-5 border-b" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center gap-3">
            <BaukweliCube size={28} />
            <span className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
              <span style={{ color: 'var(--text-light)' }}>BAU</span><span style={{ color: 'var(--accent)' }}>KWELI</span>
            </span>
          </div>
          <button
            className="md:hidden p-1 rounded-lg cursor-pointer"
            style={{ color: 'var(--text-muted)' }}
            onClick={() => setSidebarOpen(false)}
          >
            <X size={20} />
          </button>
        </div>
        <nav className="flex-1 px-3 py-4 space-y-1">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive ? 'bg-[var(--accent)]/15 text-[var(--accent)]' : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-card-hover)]'
                }`
              }
              onClick={() => setSidebarOpen(false)}
            >
              <Icon size={18} />
              <span className="flex-1">{label}</span>
              {label === 'Compliance' && criticalGapCount > 0 && (
                <span
                  className="min-w-[18px] h-[18px] flex items-center justify-center rounded-full text-[10px] font-bold leading-none"
                  style={{ backgroundColor: '#FF3B30', color: '#fff' }}
                >
                  {criticalGapCount > 99 ? '99+' : criticalGapCount}
                </span>
              )}
            </NavLink>
          ))}
        </nav>
        {/* User section */}
        <div className="px-4 py-3 border-t" style={{ borderColor: 'var(--border)' }}>
          <div className="flex items-center gap-3">
            {user?.picture ? (
              <img
                src={user.picture}
                alt=""
                referrerPolicy="no-referrer"
                className="w-9 h-9 rounded-full object-cover flex-shrink-0"
              />
            ) : (
              <div
                className="w-9 h-9 rounded-full flex items-center justify-center text-xs font-medium flex-shrink-0"
                style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
              >
                {user?.name?.charAt(0)?.toUpperCase() || user?.email?.charAt(0)?.toUpperCase() || '?'}
              </div>
            )}
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate" style={{ color: 'var(--text-primary)' }}>
                {user?.name || profile?.name || 'User'}
              </p>
              <p className="text-xs truncate" style={{ color: 'var(--text-muted)' }}>
                {user?.email || profile?.email}
              </p>
              <div className="flex items-center gap-1 mt-0.5 flex-wrap">
                {profile?.role && (
                  <span
                    className="inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase"
                    style={{
                      color: ROLE_COLORS[profile.role] || '#5A7A94',
                      backgroundColor: `${ROLE_COLORS[profile.role] || '#5A7A94'}20`,
                    }}
                  >
                    {ROLE_LABELS[profile.role] || profile.role}
                  </span>
                )}
                {isPlatformUser && (
                  <span
                    className="inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase"
                    style={{
                      color: '#FF9500',
                      backgroundColor: 'rgba(255, 149, 0, 0.15)',
                      border: '1px solid rgba(255, 149, 0, 0.3)',
                    }}
                  >
                    Super Admin
                  </span>
                )}
              </div>
              {profile?.org_name && (
                <p className="text-[10px] mt-0.5 truncate" style={{ color: 'var(--text-muted)' }}>
                  {profile.org_name}
                </p>
              )}
            </div>
            <button
              onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}
              className="p-1.5 rounded-lg cursor-pointer"
              style={{ color: 'var(--text-muted)' }}
              title="Logout"
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
        <div className="px-6 py-4 text-xs border-t" style={{ borderColor: 'var(--border)', color: 'var(--text-muted)' }}>
          Property Maintenance v3.0
        </div>
      </aside>

      {/* Main content area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Mobile header */}
        <header
          className="md:hidden flex items-center gap-3 px-4 py-3 border-b"
          style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
        >
          <button
            className="p-1.5 rounded-lg cursor-pointer"
            style={{ color: 'var(--text-primary)' }}
            onClick={() => setSidebarOpen(true)}
          >
            <Menu size={22} />
          </button>
          <div className="flex items-center gap-2 flex-1">
            <BaukweliCube size={22} />
            <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <span style={{ color: 'var(--text-light)' }}>BAU</span><span style={{ color: 'var(--accent)' }}>KWELI</span>
            </span>
          </div>
          {isPlatformUser && <OrgSelector />}
          <NotificationBell />
          <button
            onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}
            className="p-1.5 rounded-lg cursor-pointer"
            style={{ color: 'var(--text-muted)' }}
            title="Logout"
          >
            <LogOut size={16} />
          </button>
        </header>

        {/* Desktop top bar */}
        <div
          className="hidden md:flex items-center justify-between px-6 py-2 border-b"
          style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
        >
          <div className="flex items-center gap-3">
            {isPlatformUser && <OrgSelector />}
              {scopeOrgId && scopeOrgName && (() => {
                const bannerColor = scopeOrgStatus === 'suspended' ? '#FF3B30'
                  : scopeOrgStatus === 'pending' ? '#F5A623'
                  : 'var(--accent)';
                const bannerBg = scopeOrgStatus === 'suspended' ? 'rgba(255, 59, 48, 0.1)'
                  : scopeOrgStatus === 'pending' ? 'rgba(245, 166, 35, 0.1)'
                  : 'var(--accent-muted)';
                const bannerLabel = scopeOrgStatus === 'suspended'
                  ? `Viewing suspended organization: ${scopeOrgName}`
                  : scopeOrgStatus === 'pending'
                  ? `Viewing pending organization: ${scopeOrgName}`
                  : `Viewing: ${scopeOrgName} (read-only)`;
                return (
                  <span
                    className="text-xs px-2 py-1 rounded flex items-center gap-1.5"
                    style={{ color: bannerColor, backgroundColor: bannerBg }}
                  >
                    {scopeOrgStatus === 'suspended' && <AlertTriangle size={12} />}
                    {bannerLabel}
                  </span>
                );
              })()}
          </div>
          <NotificationBell />
        </div>

        {/* Page content */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6" style={{ backgroundColor: 'var(--bg-primary)' }}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function DashboardLayout() {
  return (
    <PlatformProvider>
      <DashboardLayoutInner />
    </PlatformProvider>
  );
}
