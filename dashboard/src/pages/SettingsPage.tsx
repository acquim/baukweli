import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Settings, Globe, Key, ScrollText, Copy, Check, AlertTriangle, Plus, Pencil, Shield, Users, Info, Trash2, Link } from 'lucide-react';
import { api } from '@/lib/api';
import { formatRelativeTime, parseUTC } from '@/lib/utils';
import type { OrganizationInfo, ScimTokenInfo, RoleMapping } from '@/types/api';

/* ------------------------------------------------------------------ */
/*  Tenant Status Banner                                               */
/* ------------------------------------------------------------------ */

function TenantStatusBanner({ status }: { status: string }) {
  if (status === 'active') return null;

  const config = status === 'pending'
    ? {
        bg: 'rgba(251, 191, 36, 0.1)',
        border: 'rgba(251, 191, 36, 0.3)',
        color: '#fbbf24',
        icon: <Info size={16} style={{ color: '#fbbf24' }} />,
        title: 'Setup in progress',
        message: 'Complete the steps below to activate your organization.',
      }
    : {
        bg: 'rgba(248, 113, 113, 0.1)',
        border: 'rgba(248, 113, 113, 0.3)',
        color: '#f87171',
        icon: <AlertTriangle size={16} style={{ color: '#f87171' }} />,
        title: 'Organization suspended',
        message: 'Contact support to restore access.',
      };

  return (
    <div
      className="rounded-xl p-4 flex items-start gap-3"
      style={{
        backgroundColor: config.bg,
        border: `1px solid ${config.border}`,
        animation: 'fadeIn 0.3s ease-out both',
      }}
    >
      {config.icon}
      <div>
        <p className="text-sm font-semibold" style={{ color: config.color }}>{config.title}</p>
        <p className="text-xs mt-0.5" style={{ color: config.color, opacity: 0.8 }}>{config.message}</p>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Connection Wizard (shown when SSO is NOT configured)               */
/* ------------------------------------------------------------------ */

function ConnectionWizard({ org }: { org: OrganizationInfo }) {
  const [selected, setSelected] = useState<'sso' | 'manual' | null>(null);

  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.1s both',
      }}
    >
      {/* Header */}
      <div className="flex items-center gap-3 px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <Shield size={18} style={{ color: 'var(--accent)' }} />
        <div>
          <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Connection Setup</h2>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Choose how to connect your identity provider</p>
        </div>
      </div>

      <div className="px-6 py-5 space-y-4">
        {/* Two cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* SSO Card */}
          <button
            onClick={() => setSelected('sso')}
            className="text-left rounded-lg p-4 cursor-pointer transition-all"
            style={{
              backgroundColor: selected === 'sso' ? 'rgba(79, 140, 255, 0.08)' : 'var(--bg-primary)',
              border: `2px solid ${selected === 'sso' ? 'var(--accent)' : 'var(--border)'}`,
            }}
          >
            <div className="flex items-center gap-2 mb-2">
              <Globe size={16} style={{ color: 'var(--accent)' }} />
              <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>SSO (Enterprise)</span>
            </div>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              Single sign-on with your corporate identity provider via Auth0.
            </p>
          </button>

          {/* Manual SCIM Card */}
          <button
            onClick={() => setSelected('manual')}
            className="text-left rounded-lg p-4 cursor-pointer transition-all"
            style={{
              backgroundColor: selected === 'manual' ? 'rgba(79, 140, 255, 0.08)' : 'var(--bg-primary)',
              border: `2px solid ${selected === 'manual' ? 'var(--accent)' : 'var(--border)'}`,
            }}
          >
            <div className="flex items-center gap-2 mb-2">
              <Users size={16} style={{ color: 'var(--accent)' }} />
              <span className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Manual SCIM</span>
            </div>
            <p className="text-xs" style={{ color: 'var(--text-muted)' }}>
              Push users from your IdP via SCIM provisioning without full SSO.
            </p>
          </button>
        </div>

        {/* Steps for selected option */}
        {selected === 'sso' && (
          <div
            className="rounded-lg p-4 space-y-3"
            style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)' }}
          >
            <p className="text-xs font-semibold" style={{ color: 'var(--text-secondary)' }}>Setup Steps</p>
            <ol className="space-y-2 text-xs" style={{ color: 'var(--text-muted)' }}>
              <li className="flex gap-2">
                <span className="font-mono font-bold" style={{ color: 'var(--accent)' }}>1.</span>
                Configure your IdP connection in the Auth0 Dashboard
              </li>
              <li className="flex gap-2">
                <span className="font-mono font-bold" style={{ color: 'var(--accent)' }}>2.</span>
                Set your organization domain below (Organization Identity section)
              </li>
              <li className="flex gap-2">
                <span className="font-mono font-bold" style={{ color: 'var(--accent)' }}>3.</span>
                Create a SCIM token for user provisioning sync
              </li>
            </ol>
          </div>
        )}

        {selected === 'manual' && (
          <div
            className="rounded-lg p-4 space-y-3"
            style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)' }}
          >
            <p className="text-xs font-semibold" style={{ color: 'var(--text-secondary)' }}>Setup Steps</p>
            <ol className="space-y-2 text-xs" style={{ color: 'var(--text-muted)' }}>
              <li className="flex gap-2">
                <span className="font-mono font-bold" style={{ color: 'var(--accent)' }}>1.</span>
                Create a SCIM token below
              </li>
              <li className="flex gap-2">
                <span className="font-mono font-bold" style={{ color: 'var(--accent)' }}>2.</span>
                Configure your IdP to push users via SCIM to Baukweli
              </li>
            </ol>
          </div>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  SSO & Domain Section (shown when SSO IS configured)                */
/* ------------------------------------------------------------------ */

function SsoSection({ org }: { org: OrganizationInfo }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(org.name);
  const [domain, setDomain] = useState(org.domain ?? '');

  const mutation = useMutation({
    mutationFn: api.updateOrganization,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['organization'] });
      setEditing(false);
    },
  });

  const handleSave = () => {
    mutation.mutate({
      ...(name !== org.name ? { name } : {}),
      ...(domain !== (org.domain ?? '') ? { domain: domain || undefined } : {}),
    });
  };

  const handleCancel = () => {
    setName(org.name);
    setDomain(org.domain ?? '');
    setEditing(false);
  };

  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.1s both',
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-3">
          <Globe size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              {org.sso_enabled ? 'SSO & Domain' : 'Organization Identity'}
            </h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
              {org.sso_enabled ? 'Organization identity and single sign-on' : 'Organization name and domain'}
            </p>
          </div>
        </div>
        {!editing && (
          <button
            onClick={() => setEditing(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
            style={{ color: 'var(--accent)', border: '1px solid var(--border)' }}
          >
            <Pencil size={12} />
            Edit
          </button>
        )}
      </div>

      {/* Body */}
      <div className="px-6 py-5 space-y-4">
        {/* Name */}
        <div>
          <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Organization Name</label>
          {editing ? (
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
              style={{
                backgroundColor: 'var(--bg-primary)',
                border: '1px solid var(--border)',
                color: 'var(--text-primary)',
              }}
            />
          ) : (
            <p className="mt-1 text-sm" style={{ color: 'var(--text-primary)' }}>{org.name}</p>
          )}
        </div>

        {/* Slug (read-only) */}
        <div>
          <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Slug</label>
          <p className="mt-1 text-sm font-mono" style={{ color: 'var(--text-muted)' }}>{org.slug}</p>
        </div>

        {/* Domain */}
        <div>
          <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Domain</label>
          {editing ? (
            <input
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="example.com"
              className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
              style={{
                backgroundColor: 'var(--bg-primary)',
                border: '1px solid var(--border)',
                color: 'var(--text-primary)',
              }}
            />
          ) : (
            <p className="mt-1 text-sm" style={{ color: 'var(--text-primary)' }}>{org.domain || '\u2014'}</p>
          )}
        </div>

        {/* SSO Status — only if SSO is configured */}
        {org.sso_enabled && (
          <div>
            <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>SSO Status</label>
            <div className="mt-1 flex items-center gap-2">
              <span
                className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium"
                style={{
                  backgroundColor: 'rgba(52, 211, 153, 0.15)',
                  color: '#34d399',
                }}
              >
                Enabled
              </span>
            </div>
            <p className="mt-1 text-xs" style={{ color: 'var(--text-muted)' }}>
              SSO is configured in your Auth0 dashboard
            </p>
          </div>
        )}

        {/* Edit actions */}
        {editing && (
          <div className="flex items-center gap-2 pt-2">
            <button
              onClick={handleSave}
              disabled={mutation.isPending}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors"
              style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
            >
              {mutation.isPending ? 'Saving...' : 'Save Changes'}
            </button>
            <button
              onClick={handleCancel}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors"
              style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
            >
              Cancel
            </button>
            {mutation.isError && (
              <span className="text-xs" style={{ color: 'var(--danger)' }}>Failed to save</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Role Mappings Section                                             */
/* ------------------------------------------------------------------ */

const ROLE_OPTIONS = ['pm', 'caretaker', 'auditor', 'viewer'];

function RoleMappingsSection() {
  const queryClient = useQueryClient();
  const [showAdd, setShowAdd] = useState(false);
  const [newGroup, setNewGroup] = useState('');
  const [newRole, setNewRole] = useState('viewer');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRole, setEditRole] = useState('');
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);
  const [conflictError, setConflictError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['role-mappings'],
    queryFn: api.getRoleMappings,
  });

  const createMutation = useMutation({
    mutationFn: (params: { external_group: string; role: string }) =>
      api.createRoleMapping(params),
    onSuccess: () => {
      setShowAdd(false);
      setNewGroup('');
      setNewRole('viewer');
      setConflictError(null);
      queryClient.invalidateQueries({ queryKey: ['role-mappings'] });
    },
    onError: (err: Error) => {
      setConflictError(err.message);
    },
  });

  const updateMutation = useMutation({
    mutationFn: (params: { id: string; role: string; version: number }) =>
      api.updateRoleMapping(params.id, { role: params.role, version: params.version }),
    onSuccess: () => {
      setEditingId(null);
      setConflictError(null);
      queryClient.invalidateQueries({ queryKey: ['role-mappings'] });
    },
    onError: (err: Error) => {
      setConflictError(err.message);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteRoleMapping,
    onSuccess: () => {
      setDeleteConfirm(null);
      queryClient.invalidateQueries({ queryKey: ['role-mappings'] });
    },
  });

  const handleCreate = () => {
    if (!newGroup.trim()) return;
    setConflictError(null);
    createMutation.mutate({ external_group: newGroup.trim(), role: newRole });
  };

  const startEdit = (mapping: RoleMapping) => {
    setEditingId(mapping.id);
    setEditRole(mapping.role);
    setConflictError(null);
  };

  const handleUpdate = (mapping: RoleMapping) => {
    setConflictError(null);
    updateMutation.mutate({ id: mapping.id, role: editRole, version: mapping.version });
  };

  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.15s both',
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-3">
          <Link size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Group Mappings</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Map IdP groups to Baukweli roles</p>
          </div>
        </div>
        <button
          onClick={() => { setShowAdd(true); setConflictError(null); }}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
        >
          <Plus size={12} />
          Add Mapping
        </button>
      </div>

      <div className="px-6 py-5 space-y-4">
        {/* Conflict error banner */}
        {conflictError && (
          <div
            className="rounded-lg p-3 flex items-center gap-2 text-xs"
            style={{
              backgroundColor: 'rgba(248, 113, 113, 0.1)',
              border: '1px solid rgba(248, 113, 113, 0.3)',
              color: '#f87171',
            }}
          >
            <AlertTriangle size={14} />
            {conflictError}
          </div>
        )}

        {/* Add form */}
        {showAdd && (
          <div
            className="rounded-lg p-4 space-y-3"
            style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)' }}
          >
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>External Group</label>
                <input
                  value={newGroup}
                  onChange={(e) => setNewGroup(e.target.value)}
                  placeholder="e.g. AD_PropertyManagers"
                  className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
                  style={{
                    backgroundColor: 'var(--bg-card)',
                    border: '1px solid var(--border)',
                    color: 'var(--text-primary)',
                  }}
                />
              </div>
              <div>
                <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Baukweli Role</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value)}
                  className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
                  style={{
                    backgroundColor: 'var(--bg-card)',
                    border: '1px solid var(--border)',
                    color: 'var(--text-primary)',
                  }}
                >
                  {ROLE_OPTIONS.map((r) => (
                    <option key={r} value={r}>{r.charAt(0).toUpperCase() + r.slice(1)}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleCreate}
                disabled={createMutation.isPending || !newGroup.trim()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                style={{ backgroundColor: 'var(--accent)', color: '#fff', opacity: !newGroup.trim() ? 0.5 : 1 }}
              >
                {createMutation.isPending ? 'Creating...' : 'Create'}
              </button>
              <button
                onClick={() => { setShowAdd(false); setNewGroup(''); setNewRole('viewer'); setConflictError(null); }}
                className="inline-flex items-center px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* Mappings table */}
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="h-12 rounded-lg"
                style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }}
              />
            ))}
          </div>
        ) : data && data.mappings.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" style={{ color: 'var(--text-primary)' }}>
              <thead>
                <tr className="border-b" style={{ borderColor: 'var(--border)' }}>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>External Group</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Baukweli Role</th>
                  <th className="text-right py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.mappings.map((mapping: RoleMapping) => (
                  <tr key={mapping.id} className="border-b" style={{ borderColor: 'var(--border)' }}>
                    <td className="py-3 text-sm font-mono">{mapping.external_group}</td>
                    <td className="py-3">
                      {editingId === mapping.id ? (
                        <div className="flex items-center gap-2">
                          <select
                            value={editRole}
                            onChange={(e) => setEditRole(e.target.value)}
                            className="px-2 py-1 rounded-lg text-sm"
                            style={{
                              backgroundColor: 'var(--bg-primary)',
                              border: '1px solid var(--border)',
                              color: 'var(--text-primary)',
                            }}
                          >
                            {ROLE_OPTIONS.map((r) => (
                              <option key={r} value={r}>{r.charAt(0).toUpperCase() + r.slice(1)}</option>
                            ))}
                          </select>
                          <button
                            onClick={() => handleUpdate(mapping)}
                            disabled={updateMutation.isPending}
                            className="text-xs font-medium cursor-pointer px-2 py-1 rounded"
                            style={{ color: 'var(--accent)' }}
                          >
                            Save
                          </button>
                          <button
                            onClick={() => { setEditingId(null); setConflictError(null); }}
                            className="text-xs cursor-pointer px-2 py-1 rounded"
                            style={{ color: 'var(--text-muted)' }}
                          >
                            Cancel
                          </button>
                        </div>
                      ) : (
                        <span
                          className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium"
                          style={{
                            backgroundColor: 'rgba(79, 140, 255, 0.1)',
                            color: 'var(--accent)',
                          }}
                        >
                          {mapping.role}
                        </span>
                      )}
                    </td>
                    <td className="py-3 text-right">
                      {editingId !== mapping.id && (
                        <span className="inline-flex items-center gap-2">
                          <button
                            onClick={() => startEdit(mapping)}
                            className="text-xs font-medium cursor-pointer px-2 py-1 rounded transition-colors"
                            style={{ color: 'var(--text-secondary)' }}
                          >
                            <Pencil size={12} className="inline -mt-0.5 mr-1" />
                            Edit
                          </button>
                          {deleteConfirm === mapping.id ? (
                            <>
                              <span className="text-xs" style={{ color: 'var(--text-muted)' }}>Delete?</span>
                              <button
                                onClick={() => deleteMutation.mutate(mapping.id)}
                                disabled={deleteMutation.isPending}
                                className="text-xs font-medium cursor-pointer px-2 py-1 rounded"
                                style={{ color: 'var(--danger)', border: '1px solid var(--danger)' }}
                              >
                                Confirm
                              </button>
                              <button
                                onClick={() => setDeleteConfirm(null)}
                                className="text-xs cursor-pointer px-2 py-1 rounded"
                                style={{ color: 'var(--text-muted)', border: '1px solid var(--border)' }}
                              >
                                Cancel
                              </button>
                            </>
                          ) : (
                            <button
                              onClick={() => setDeleteConfirm(mapping.id)}
                              className="text-xs font-medium cursor-pointer px-2 py-1 rounded transition-colors"
                              style={{ color: 'var(--danger)' }}
                            >
                              <Trash2 size={12} className="inline -mt-0.5 mr-1" />
                              Delete
                            </button>
                          )}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm py-4 text-center" style={{ color: 'var(--text-muted)' }}>
            No group mappings configured. Users will be assigned the Viewer role by default.
          </p>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  SCIM Tokens Section                                               */
/* ------------------------------------------------------------------ */

function ScimTokensSection() {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [description, setDescription] = useState('');
  const [expiryDays, setExpiryDays] = useState('');
  const [newToken, setNewToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [revokeConfirm, setRevokeConfirm] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['scim-tokens'],
    queryFn: api.getScimTokens,
  });

  const createMutation = useMutation({
    mutationFn: api.createScimToken,
    onSuccess: (resp) => {
      setNewToken(resp.token);
      setShowCreate(false);
      setDescription('');
      setExpiryDays('');
      queryClient.invalidateQueries({ queryKey: ['scim-tokens'] });
    },
  });

  const revokeMutation = useMutation({
    mutationFn: api.revokeScimToken,
    onSuccess: () => {
      setRevokeConfirm(null);
      queryClient.invalidateQueries({ queryKey: ['scim-tokens'] });
    },
  });

  const handleCopy = () => {
    if (newToken) {
      navigator.clipboard.writeText(newToken);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleCreate = () => {
    createMutation.mutate({
      description: description || undefined,
      expires_in_days: expiryDays ? Number(expiryDays) : undefined,
    });
  };

  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.2s both',
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-3">
          <Key size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>SCIM Tokens</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Manage provisioning tokens for identity provider sync</p>
          </div>
        </div>
        <button
          onClick={() => { setShowCreate(true); setNewToken(null); }}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
        >
          <Plus size={12} />
          Generate Token
        </button>
      </div>

      <div className="px-6 py-5 space-y-4">
        {/* One-time token display */}
        {newToken && (
          <div
            className="rounded-lg p-4 space-y-2"
            style={{
              backgroundColor: 'rgba(251, 191, 36, 0.1)',
              border: '1px solid rgba(251, 191, 36, 0.3)',
            }}
          >
            <div className="flex items-center gap-2">
              <AlertTriangle size={14} style={{ color: '#fbbf24' }} />
              <span className="text-xs font-medium" style={{ color: '#fbbf24' }}>
                Copy this token now — it won't be shown again
              </span>
            </div>
            <div className="flex items-center gap-2">
              <code
                className="flex-1 text-xs p-2 rounded overflow-x-auto"
                style={{
                  backgroundColor: 'var(--bg-primary)',
                  color: 'var(--text-primary)',
                  fontFamily: 'monospace',
                }}
              >
                {newToken}
              </code>
              <button
                onClick={handleCopy}
                className="p-2 rounded-lg cursor-pointer shrink-0"
                style={{ color: copied ? '#34d399' : 'var(--text-secondary)', border: '1px solid var(--border)' }}
              >
                {copied ? <Check size={14} /> : <Copy size={14} />}
              </button>
            </div>
          </div>
        )}

        {/* Create form */}
        {showCreate && (
          <div
            className="rounded-lg p-4 space-y-3"
            style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)' }}
          >
            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Description</label>
              <input
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g. Okta SCIM integration"
                className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
                style={{
                  backgroundColor: 'var(--bg-card)',
                  border: '1px solid var(--border)',
                  color: 'var(--text-primary)',
                }}
              />
            </div>
            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Expires in (days)</label>
              <input
                value={expiryDays}
                onChange={(e) => setExpiryDays(e.target.value)}
                placeholder="Leave empty for no expiry"
                type="number"
                min={1}
                className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
                style={{
                  backgroundColor: 'var(--bg-card)',
                  border: '1px solid var(--border)',
                  color: 'var(--text-primary)',
                }}
              />
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={handleCreate}
                disabled={createMutation.isPending}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
              >
                {createMutation.isPending ? 'Generating...' : 'Generate'}
              </button>
              <button
                onClick={() => { setShowCreate(false); setDescription(''); setExpiryDays(''); }}
                className="inline-flex items-center px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
              >
                Cancel
              </button>
              {createMutation.isError && (
                <span className="text-xs" style={{ color: 'var(--danger)' }}>Failed to generate token</span>
              )}
            </div>
          </div>
        )}

        {/* Token table */}
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="h-12 rounded-lg"
                style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }}
              />
            ))}
          </div>
        ) : data && data.tokens.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" style={{ color: 'var(--text-primary)' }}>
              <thead>
                <tr className="border-b" style={{ borderColor: 'var(--border)' }}>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Description</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Status</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Last Used</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Created</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Expires</th>
                  <th className="text-right py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {data.tokens.map((token: ScimTokenInfo) => (
                  <tr key={token.id} className="border-b" style={{ borderColor: 'var(--border)' }}>
                    <td className="py-3 text-sm">{token.description || '\u2014'}</td>
                    <td className="py-3">
                      <span
                        className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium"
                        style={{
                          backgroundColor: token.is_active ? 'rgba(52, 211, 153, 0.15)' : 'rgba(156, 163, 175, 0.15)',
                          color: token.is_active ? '#34d399' : 'var(--text-muted)',
                        }}
                      >
                        {token.is_active ? 'Active' : 'Revoked'}
                      </span>
                    </td>
                    <td className="py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {formatRelativeTime(token.last_used_at)}
                    </td>
                    <td className="py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {parseUTC(token.created_at).toLocaleDateString()}
                    </td>
                    <td className="py-3 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {token.expires_at ? parseUTC(token.expires_at).toLocaleDateString() : 'Never'}
                    </td>
                    <td className="py-3 text-right">
                      {token.is_active && (
                        revokeConfirm === token.id ? (
                          <span className="inline-flex items-center gap-2">
                            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>Are you sure?</span>
                            <button
                              onClick={() => revokeMutation.mutate(token.id)}
                              disabled={revokeMutation.isPending}
                              className="text-xs font-medium cursor-pointer px-2 py-1 rounded"
                              style={{ color: 'var(--danger)', border: '1px solid var(--danger)' }}
                            >
                              Confirm
                            </button>
                            <button
                              onClick={() => setRevokeConfirm(null)}
                              className="text-xs cursor-pointer px-2 py-1 rounded"
                              style={{ color: 'var(--text-muted)', border: '1px solid var(--border)' }}
                            >
                              Cancel
                            </button>
                          </span>
                        ) : (
                          <button
                            onClick={() => setRevokeConfirm(token.id)}
                            className="text-xs font-medium cursor-pointer px-2 py-1 rounded transition-colors"
                            style={{ color: 'var(--danger)' }}
                          >
                            Revoke
                          </button>
                        )
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm py-4 text-center" style={{ color: 'var(--text-muted)' }}>
            No SCIM tokens created yet
          </p>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Audit Logs Placeholder                                            */
/* ------------------------------------------------------------------ */

function AuditLogsSection() {
  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.3s both',
      }}
    >
      <div className="flex items-center gap-3 px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <ScrollText size={18} style={{ color: 'var(--accent)' }} />
        <div>
          <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Audit Logs</h2>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Track admin actions and configuration changes</p>
        </div>
      </div>
      <div className="px-6 py-8 text-center">
        <ScrollText size={32} style={{ color: 'var(--text-muted)', margin: '0 auto' }} />
        <p className="text-sm font-medium mt-3" style={{ color: 'var(--text-secondary)' }}>Coming soon</p>
        <p className="text-xs mt-1" style={{ color: 'var(--text-muted)' }}>
          Audit logging for organization changes will be available in a future update.
        </p>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Settings Page                                                     */
/* ------------------------------------------------------------------ */

function SettingsSkeleton() {
  return (
    <div className="space-y-6">
      <div>
        <div className="h-7 w-40 rounded" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        <div className="h-4 w-64 rounded mt-2" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
      </div>
      {[1, 2, 3].map((i) => (
        <div
          key={i}
          className="h-48 rounded-xl"
          style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }}
        />
      ))}
    </div>
  );
}

export function SettingsPage() {
  const { data: org, isLoading, isError, refetch } = useQuery({
    queryKey: ['organization'],
    queryFn: api.getOrganization,
  });

  if (isLoading) {
    return <SettingsSkeleton />;
  }

  if (isError || !org) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>Settings</h1>
        </div>
        <div
          className="rounded-xl border p-8 flex flex-col items-center gap-4 text-center"
          style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
        >
          <AlertTriangle size={24} style={{ color: 'var(--danger)' }} />
          <p className="text-sm" style={{ color: 'var(--text-muted)' }}>
            Could not load organization settings.
          </p>
          <button
            onClick={() => refetch()}
            className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
            style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
          <Settings size={22} className="inline-block mr-2 -mt-1" style={{ color: 'var(--accent)' }} />
          Settings
        </h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          Manage your organization, SSO, and provisioning settings
        </p>
      </div>

      <TenantStatusBanner status={org.tenant_status} />

      {/* Show connection wizard when SSO is not configured, otherwise show SSO section */}
      {!org.sso_enabled && <ConnectionWizard org={org} />}
      <SsoSection org={org} />
      <RoleMappingsSection />
      <ScimTokensSection />
      <AuditLogsSection />
    </div>
  );
}
