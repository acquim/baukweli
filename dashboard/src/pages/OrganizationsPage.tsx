import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Building2 } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type { OrgListItem } from '@/types/api';

const STATUS_STYLES: Record<string, { color: string; bg: string }> = {
  active: { color: '#00C853', bg: '#00C85315' },
  pending: { color: '#F5A623', bg: '#F5A62315' },
  suspended: { color: '#FF3B30', bg: '#FF3B3015' },
};

export function OrganizationsPage() {
  const { isPlatformUser, setScopeOrgId, setScopeOrgName } = usePlatform();
  const navigate = useNavigate();
  const [orgs, setOrgs] = useState<OrgListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [createForm, setCreateForm] = useState({ name: '', slug: '', domain: '' });
  const [createError, setCreateError] = useState('');

  const fetchOrgs = useCallback(async () => {
    try {
      const res = await api.listOrganizations(search || undefined);
      setOrgs(res.items);
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    fetchOrgs();
  }, [fetchOrgs]);

  if (!isPlatformUser) {
    return (
      <div className="flex items-center justify-center h-64">
        <p style={{ color: 'var(--text-muted)' }}>Platform admin access required.</p>
      </div>
    );
  }

  const handleCreate = async () => {
    setCreateError('');
    try {
      await api.createOrganization({
        name: createForm.name,
        slug: createForm.slug,
        domain: createForm.domain || undefined,
      });
      setShowCreate(false);
      setCreateForm({ name: '', slug: '', domain: '' });
      fetchOrgs();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Failed to create organization');
    }
  };

  const handleToggleStatus = async (org: OrgListItem) => {
    try {
      if (org.tenant_status === 'active') {
        await api.suspendOrganization(org.id);
      } else {
        await api.activateOrganization(org.id);
      }
      fetchOrgs();
    } catch {
      // ignore
    }
  };

  const handleSelectOrg = (org: OrgListItem) => {
    setScopeOrgId(org.id);
    setScopeOrgName(org.name);
    navigate('/');
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
          Organizations
        </h1>
        <button
          onClick={() => setShowCreate(true)}
          className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
        >
          <Plus size={16} />
          Create Organization
        </button>
      </div>

      {/* Search */}
      <input
        type="text"
        placeholder="Search organizations..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        className="w-full max-w-sm px-3 py-2 rounded-lg text-sm"
        style={{
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border)',
          color: 'var(--text-primary)',
        }}
      />

      {/* Table */}
      <div className="rounded-lg overflow-hidden" style={{ border: '1px solid var(--border)' }}>
        <table className="w-full text-sm">
          <thead>
            <tr style={{ backgroundColor: 'var(--bg-card)' }}>
              {['Name', 'Slug', 'Domain', 'Status', 'Users', 'Buildings', 'Actions'].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-medium" style={{ color: 'var(--text-muted)' }}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center" style={{ color: 'var(--text-muted)' }}>
                  Loading...
                </td>
              </tr>
            ) : orgs.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center" style={{ color: 'var(--text-muted)' }}>
                  No organizations found.
                </td>
              </tr>
            ) : (
              orgs.map((org) => {
                const st = STATUS_STYLES[org.tenant_status] || STATUS_STYLES.pending;
                return (
                  <tr
                    key={org.id}
                    className="border-t cursor-pointer"
                    style={{ borderColor: 'var(--border)' }}
                    onClick={() => !org.is_platform && handleSelectOrg(org)}
                  >
                    <td className="px-4 py-3 font-medium" style={{ color: 'var(--text-primary)' }}>
                      <div className="flex items-center gap-2">
                        <Building2 size={14} style={{ color: 'var(--text-muted)' }} />
                        {org.name}
                        {org.is_platform && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded font-semibold" style={{ color: 'var(--accent)', backgroundColor: 'var(--accent-muted)' }}>
                            PLATFORM
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{org.slug}</td>
                    <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{org.domain || '-'}</td>
                    <td className="px-4 py-3">
                      <span
                        className="text-[10px] px-1.5 py-0.5 rounded uppercase font-semibold"
                        style={{ color: st.color, backgroundColor: st.bg }}
                      >
                        {org.tenant_status}
                      </span>
                    </td>
                    <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{org.user_count}</td>
                    <td className="px-4 py-3" style={{ color: 'var(--text-secondary)' }}>{org.building_count}</td>
                    <td className="px-4 py-3">
                      {!org.is_platform && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            handleToggleStatus(org);
                          }}
                          className="text-xs px-2 py-1 rounded cursor-pointer"
                          style={{
                            color: org.tenant_status === 'active' ? '#FF3B30' : '#00C853',
                            border: `1px solid ${org.tenant_status === 'active' ? '#FF3B3040' : '#00C85340'}`,
                          }}
                        >
                          {org.tenant_status === 'active' ? 'Suspend' : 'Activate'}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Create Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center" style={{ backgroundColor: 'rgba(0,0,0,0.6)' }}>
          <div className="rounded-lg p-6 w-full max-w-md space-y-4" style={{ backgroundColor: 'var(--bg-card)' }}>
            <h2 className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>
              Create Organization
            </h2>
            {createError && (
              <p className="text-sm" style={{ color: '#FF3B30' }}>{createError}</p>
            )}
            <div className="space-y-3">
              <input
                placeholder="Organization name"
                value={createForm.name}
                onChange={(e) => setCreateForm((f) => ({ ...f, name: e.target.value }))}
                className="w-full px-3 py-2 rounded text-sm"
                style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
              />
              <input
                placeholder="Slug (lowercase, hyphens)"
                value={createForm.slug}
                onChange={(e) => setCreateForm((f) => ({ ...f, slug: e.target.value.toLowerCase().replace(/[^a-z0-9-]/g, '') }))}
                className="w-full px-3 py-2 rounded text-sm"
                style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
              />
              <input
                placeholder="Domain (optional)"
                value={createForm.domain}
                onChange={(e) => setCreateForm((f) => ({ ...f, domain: e.target.value }))}
                className="w-full px-3 py-2 rounded text-sm"
                style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setShowCreate(false)}
                className="px-4 py-2 rounded text-sm cursor-pointer"
                style={{ color: 'var(--text-secondary)' }}
              >
                Cancel
              </button>
              <button
                onClick={handleCreate}
                disabled={!createForm.name || !createForm.slug}
                className="px-4 py-2 rounded text-sm font-medium cursor-pointer disabled:opacity-50"
                style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
              >
                Create
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
