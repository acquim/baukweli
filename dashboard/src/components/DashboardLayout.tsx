import { useState, useEffect } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth0 } from '@auth0/auth0-react';
import { LayoutDashboard, Shield, Users, Building2, Menu, X, LogOut, Settings, Globe, AlertTriangle, RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import { PlatformProvider, usePlatform } from '@/contexts/PlatformContext';
import { OrgSelector } from '@/components/OrgSelector';

function BaukweliCube({ size = 24 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 120 120" fill="none" xmlns="http://www.w3.org/2000/svg">
      <polygon points="60,15 100,38 60,61 20,38" fill="#2A3F52" opacity="0.95"/>
      <polygon points="20,38 60,61 60,107 20,84" fill="#142230" opacity="0.95"/>
      <polygon points="60,61 100,38 100,84 60,107" fill="#1E3344" opacity="0.95"/>
      <g stroke="#00F2FF" strokeOpacity="0.35" strokeWidth="1" fill="none">
        <line x1="60" y1="15" x2="100" y2="38"/>
        <line x1="100" y1="38" x2="60" y2="61"/>
        <line x1="60" y1="61" x2="20" y2="38"/>
        <line x1="20" y1="38" x2="60" y2="15"/>
        <line x1="20" y1="38" x2="20" y2="84"/>
        <line x1="20" y1="84" x2="60" y2="107"/>
        <line x1="60" y1="61" x2="60" y2="107"/>
        <line x1="100" y1="38" x2="100" y2="84"/>
        <line x1="100" y1="84" x2="60" y2="107"/>
      </g>
      <circle cx="100" cy="38" r="4" fill="#00F2FF" opacity="0.9"/>
      <circle cx="100" cy="38" r="2.5" fill="#FFFFFF" opacity="0.85"/>
    </svg>
  );
}

const baseNavItems = [
  { to: '/', icon: LayoutDashboard, label: 'Overview' },
  { to: '/buildings', icon: Building2, label: 'Buildings' },
  { to: '/liability', icon: Shield, label: 'Liability Shield' },
  { to: '/vendors', icon: Users, label: 'Vendors' },
  { to: '/settings', icon: Settings, label: 'Settings' },
];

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

  const navItems = isPlatformUser
    ? [platformNavItem, ...baseNavItems]
    : baseNavItems;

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
              {label}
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
          <button
            onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}
            className="p-1.5 rounded-lg cursor-pointer"
            style={{ color: 'var(--text-muted)' }}
            title="Logout"
          >
            <LogOut size={16} />
          </button>
        </header>

        {/* Desktop org selector bar */}
        {isPlatformUser && (
          <div
            className="hidden md:flex items-center justify-between px-6 py-2 border-b"
            style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
          >
            <div className="flex items-center gap-3">
              <OrgSelector />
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
          </div>
        )}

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
