import { useState, useEffect } from 'react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useAuth0 } from '@auth0/auth0-react';
import { LayoutDashboard, Shield, Users, Building2, Menu, X, LogOut, Settings } from 'lucide-react';
import { api } from '@/lib/api';
import type { MeResponse } from '@/types/api';

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Overview' },
  { to: '/buildings', icon: Building2, label: 'Buildings' },
  { to: '/liability', icon: Shield, label: 'Liability Shield' },
  { to: '/vendors', icon: Users, label: 'Vendors' },
  { to: '/settings', icon: Settings, label: 'Settings' },
];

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
  admin: '#f87171',
  pm: '#4f8cff',
  caretaker: '#34d399',
  auditor: '#a78bfa',
  viewer: '#94a3b8',
  manager: '#4f8cff',
  inspector: '#34d399',
};

export function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [profile, setProfile] = useState<MeResponse | null>(null);
  const { user, logout, isAuthenticated } = useAuth0();
  const location = useLocation();

  // Re-fetch profile on every route change to pick up role updates
  useEffect(() => {
    if (isAuthenticated) {
      api.getMe().then(setProfile).catch(() => {});
    }
  }, [isAuthenticated, location.pathname]);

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
            <Building2 size={24} style={{ color: 'var(--accent)' }} />
            <span className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>Baukweli</span>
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
              {profile?.role && (
                <span
                  className="inline-block mt-0.5 px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase"
                  style={{
                    color: ROLE_COLORS[profile.role] || '#94a3b8',
                    backgroundColor: `${ROLE_COLORS[profile.role] || '#94a3b8'}20`,
                  }}
                >
                  {ROLE_LABELS[profile.role] || profile.role}
                </span>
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
            <Building2 size={18} style={{ color: 'var(--accent)' }} />
            <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Baukweli</span>
          </div>
          <button
            onClick={() => logout({ logoutParams: { returnTo: window.location.origin } })}
            className="p-1.5 rounded-lg cursor-pointer"
            style={{ color: 'var(--text-muted)' }}
            title="Logout"
          >
            <LogOut size={16} />
          </button>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6" style={{ backgroundColor: 'var(--bg-primary)' }}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
