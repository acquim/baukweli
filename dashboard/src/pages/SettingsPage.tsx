import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Settings, Globe, Key, ScrollText, Copy, Check, AlertTriangle, Plus, Pencil, Info, Trash2, Link, RotateCcw, Gauge, Webhook, Eye, EyeOff, Loader2, Clock, Mail, Users, RefreshCw } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import { formatRelativeTime, parseUTC } from '@/lib/utils';
import { SsoWizard } from '@/components/SsoWizard';
import type { OrganizationInfo, ScimTokenInfo, RoleMapping, VendorGovernanceSettings, WebhookSettings, WebhookConfig, SlaSettings, DigestSettings, OrgUserItem, UserSyncResponse } from '@/types/api';

/* ------------------------------------------------------------------ */
/*  Tenant Status Banner                                               */
/* ------------------------------------------------------------------ */

function TenantStatusBanner({ status }: { status: string }) {
  if (status === 'active') return null;

  const config = status === 'pending'
    ? {
        bg: 'rgba(255, 171, 0, 0.1)',
        border: 'rgba(255, 171, 0, 0.3)',
        color: '#FFAB00',
        icon: <Info size={16} style={{ color: '#FFAB00' }} />,
        title: 'Setup in progress',
        message: 'Complete the steps below to activate your organization.',
      }
    : {
        bg: 'rgba(255, 59, 48, 0.1)',
        border: 'rgba(255, 59, 48, 0.3)',
        color: '#FF3B30',
        icon: <AlertTriangle size={16} style={{ color: '#FF3B30' }} />,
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
/*  SSO & Domain Section (shown when SSO IS configured)                */
/* ------------------------------------------------------------------ */

function SsoSection({ org, onReconfigure, readOnly }: { org: OrganizationInfo; onReconfigure?: () => void; readOnly?: boolean }) {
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
        {!readOnly && (
          <div className="flex items-center gap-2">
            {org.sso_enabled && onReconfigure && (
              <button
                onClick={onReconfigure}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
                style={{ color: 'var(--text-muted)', border: '1px solid var(--border)' }}
              >
                <RotateCcw size={12} />
                Reconfigure SSO
              </button>
            )}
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
                  backgroundColor: 'rgba(0, 200, 83, 0.15)',
                  color: '#00C853',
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

const ROLE_OPTIONS = ['admin', 'pm', 'caretaker', 'auditor', 'viewer'];

function RoleMappingsSection({ scopeOrgId, readOnly }: { scopeOrgId?: string | null; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [showAdd, setShowAdd] = useState(false);
  const [newGroup, setNewGroup] = useState('');
  const [newRole, setNewRole] = useState('viewer');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editRole, setEditRole] = useState('');
  const [deleteConfirm, setDeleteConfirm] = useState<string | null>(null);
  const [conflictError, setConflictError] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['role-mappings', scopeOrgId],
    queryFn: () => api.getRoleMappings(scopeOrgId),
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
        {!readOnly && (
          <button
            onClick={() => { setShowAdd(true); setConflictError(null); }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
            style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          >
            <Plus size={12} />
            Add Mapping
          </button>
        )}
      </div>

      <div className="px-6 py-5 space-y-4">
        {/* Conflict error banner */}
        {conflictError && (
          <div
            className="rounded-lg p-3 flex items-center gap-2 text-xs"
            style={{
              backgroundColor: 'rgba(255, 59, 48, 0.1)',
              border: '1px solid rgba(255, 59, 48, 0.3)',
              color: '#FF3B30',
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
                            backgroundColor: 'rgba(0, 242, 255, 0.1)',
                            color: 'var(--accent)',
                          }}
                        >
                          {mapping.role}
                        </span>
                      )}
                    </td>
                    <td className="py-3 text-right">
                      {!readOnly && editingId !== mapping.id && (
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

function ScimTokensSection({ scopeOrgId, readOnly }: { scopeOrgId?: string | null; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [description, setDescription] = useState('');
  const [expiryDays, setExpiryDays] = useState('');
  const [newToken, setNewToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [revokeConfirm, setRevokeConfirm] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['scim-tokens', scopeOrgId],
    queryFn: () => api.getScimTokens(scopeOrgId),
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
        {!readOnly && (
          <button
            onClick={() => { setShowCreate(true); setNewToken(null); }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
            style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          >
            <Plus size={12} />
            Generate Token
          </button>
        )}
      </div>

      <div className="px-6 py-5 space-y-4">
        {/* One-time token display */}
        {newToken && (
          <div
            className="rounded-lg p-4 space-y-2"
            style={{
              backgroundColor: 'rgba(255, 171, 0, 0.1)',
              border: '1px solid rgba(255, 171, 0, 0.3)',
            }}
          >
            <div className="flex items-center gap-2">
              <AlertTriangle size={14} style={{ color: '#FFAB00' }} />
              <span className="text-xs font-medium" style={{ color: '#FFAB00' }}>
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
                style={{ color: copied ? '#00C853' : 'var(--text-secondary)', border: '1px solid var(--border)' }}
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
                          backgroundColor: token.is_active ? 'rgba(0, 200, 83, 0.15)' : 'rgba(90, 122, 148, 0.15)',
                          color: token.is_active ? '#00C853' : 'var(--text-muted)',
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
                      {!readOnly && token.is_active && (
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
/*  Team Members Section                                              */
/* ------------------------------------------------------------------ */

const ROLE_COLORS: Record<string, { bg: string; color: string }> = {
  admin: { bg: 'rgba(255, 59, 48, 0.12)', color: '#FF3B30' },
  pm: { bg: 'rgba(0, 242, 255, 0.12)', color: '#00F2FF' },
  caretaker: { bg: 'rgba(52, 199, 89, 0.12)', color: '#34C759' },
  auditor: { bg: 'rgba(255, 171, 0, 0.12)', color: '#FFAB00' },
  viewer: { bg: 'rgba(142, 142, 147, 0.12)', color: '#8E8E93' },
};

function TeamMembersSection({ readOnly, scopeOrgId }: { readOnly: boolean; scopeOrgId?: string | null }) {
  const queryClient = useQueryClient();
  const [syncResult, setSyncResult] = useState<UserSyncResponse | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['org-users', scopeOrgId],
    queryFn: () => api.getOrgUsers(scopeOrgId),
  });

  const syncMutation = useMutation({
    mutationFn: () => api.syncUsers(scopeOrgId),
    onSuccess: (result) => {
      setSyncResult(result);
      queryClient.invalidateQueries({ queryKey: ['org-users'] });
      setTimeout(() => setSyncResult(null), 8000);
    },
  });

  return (
    <div
      className="rounded-xl p-5"
      style={{ backgroundColor: 'var(--bg-secondary)', border: '1px solid var(--border)' }}
    >
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Users size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Team Members</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Users synced from Auth0 into this organization</p>
          </div>
        </div>
        {!readOnly && (
          <button
            onClick={() => syncMutation.mutate()}
            disabled={syncMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer"
            style={{
              backgroundColor: 'rgba(0, 242, 255, 0.1)',
              color: 'var(--accent)',
              border: '1px solid rgba(0, 242, 255, 0.2)',
            }}
          >
            {syncMutation.isPending ? (
              <Loader2 size={12} className="animate-spin" />
            ) : (
              <RefreshCw size={12} />
            )}
            Sync from Auth0
          </button>
        )}
      </div>

      {/* Sync result banner */}
      {syncResult && (
        <div
          className="rounded-lg p-3 mb-4 text-xs"
          style={{
            backgroundColor: syncResult.errors > 0 ? 'rgba(255, 59, 48, 0.08)' : 'rgba(52, 199, 89, 0.08)',
            border: `1px solid ${syncResult.errors > 0 ? 'rgba(255, 59, 48, 0.2)' : 'rgba(52, 199, 89, 0.2)'}`,
            color: 'var(--text-secondary)',
          }}
        >
          Sync complete: {syncResult.created} created, {syncResult.updated} updated, {syncResult.deactivated} deactivated, {syncResult.reactivated} reactivated
          {syncResult.errors > 0 && <span style={{ color: '#FF3B30' }}> ({syncResult.errors} errors)</span>}
        </div>
      )}

      {syncMutation.isError && (
        <div
          className="rounded-lg p-3 mb-4 text-xs flex items-center gap-2"
          style={{
            backgroundColor: 'rgba(255, 59, 48, 0.08)',
            border: '1px solid rgba(255, 59, 48, 0.2)',
            color: '#FF3B30',
          }}
        >
          <AlertTriangle size={12} />
          {(syncMutation.error as Error).message}
        </div>
      )}

      {/* User table */}
      {isLoading ? (
        <div className="space-y-2">
          {[1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-10 rounded-lg"
              style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }}
            />
          ))}
        </div>
      ) : data && data.users.length > 0 ? (
        <div className="overflow-x-auto">
          <table className="w-full text-sm" style={{ color: 'var(--text-primary)' }}>
            <thead>
              <tr className="border-b" style={{ borderColor: 'var(--border)' }}>
                <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Name</th>
                <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Email</th>
                <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Role</th>
                <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Status</th>
                <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Last Login</th>
              </tr>
            </thead>
            <tbody>
              {data.users.map((user: OrgUserItem) => {
                const rc = ROLE_COLORS[user.role] || ROLE_COLORS.viewer;
                return (
                  <tr key={user.id} className="border-b" style={{ borderColor: 'var(--border)' }}>
                    <td className="py-2.5 text-sm">{user.name || '—'}</td>
                    <td className="py-2.5 text-sm font-mono" style={{ color: 'var(--text-secondary)' }}>{user.email}</td>
                    <td className="py-2.5">
                      <span
                        className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium"
                        style={{ backgroundColor: rc.bg, color: rc.color }}
                      >
                        {user.role}
                      </span>
                    </td>
                    <td className="py-2.5">
                      <span
                        className="inline-flex items-center gap-1 text-xs"
                        style={{ color: user.is_active ? '#34C759' : 'var(--text-muted)' }}
                      >
                        <span
                          className="w-1.5 h-1.5 rounded-full inline-block"
                          style={{ backgroundColor: user.is_active ? '#34C759' : 'var(--text-muted)' }}
                        />
                        {user.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td className="py-2.5 text-xs" style={{ color: 'var(--text-muted)' }}>
                      {formatRelativeTime(user.last_login_at)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm py-4 text-center" style={{ color: 'var(--text-muted)' }}>
          No users found. Use "Sync from Auth0" to pull users.
        </p>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Vendor Governance Section                                         */
/* ------------------------------------------------------------------ */

const GOVERNANCE_DEFAULTS: VendorGovernanceSettings = {
  warning_ghost_rate: 25,
  probation_ghost_rate: 40,
  block_ghost_rate: 60,
  min_tickets_for_action: 10,
  high_liability_multiplier: 1.5,
};

const GOVERNANCE_FIELDS: { key: keyof VendorGovernanceSettings; label: string; tooltip: string; suffix: string; min: number; max: number; step: number }[] = [
  { key: 'warning_ghost_rate', label: 'Warning Ghost Rate', tooltip: 'Show warning badge when vendor ghost rate exceeds this %', suffix: '%', min: 0, max: 100, step: 1 },
  { key: 'probation_ghost_rate', label: 'Probation Ghost Rate', tooltip: 'Recommend probation when vendor ghost rate exceeds this %', suffix: '%', min: 0, max: 100, step: 1 },
  { key: 'block_ghost_rate', label: 'Block Ghost Rate', tooltip: 'Recommend blocking when vendor ghost rate exceeds this %', suffix: '%', min: 0, max: 100, step: 1 },
  { key: 'min_tickets_for_action', label: 'Min Tickets for Action', tooltip: 'Minimum ticket count before governance rules apply', suffix: '', min: 1, max: 100, step: 1 },
  { key: 'high_liability_multiplier', label: 'High-Liability Multiplier', tooltip: 'Thresholds are divided by this for LEGAL_MOLD and SAFETY_FIRE categories', suffix: 'x', min: 1, max: 5, step: 0.1 },
];

function VendorGovernanceSection({ scopeOrgId, readOnly }: { scopeOrgId?: string | null; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [formValues, setFormValues] = useState<VendorGovernanceSettings>(GOVERNANCE_DEFAULTS);

  const { data, isLoading } = useQuery({
    queryKey: ['vendor-governance', scopeOrgId],
    queryFn: () => api.getVendorGovernance(scopeOrgId),
  });

  const mutation = useMutation({
    mutationFn: (values: Partial<VendorGovernanceSettings>) => api.updateVendorGovernance(values, scopeOrgId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['vendor-governance'] });
      setEditing(false);
    },
  });

  const startEdit = () => {
    setFormValues(data ?? GOVERNANCE_DEFAULTS);
    setEditing(true);
  };

  const handleSave = () => {
    mutation.mutate(formValues);
  };

  const handleReset = () => {
    setFormValues(GOVERNANCE_DEFAULTS);
  };

  const handleCancel = () => {
    setEditing(false);
    setFormValues(data ?? GOVERNANCE_DEFAULTS);
  };

  return (
    <div
      className="rounded-xl border"
      style={{
        backgroundColor: 'var(--bg-card)',
        borderColor: 'var(--border)',
        animation: 'fadeIn 0.5s ease-out 0.25s both',
      }}
    >
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-3">
          <Gauge size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Vendor Governance</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Configure thresholds for vendor ghost rate alerts and actions</p>
          </div>
        </div>
        {!readOnly && !editing && (
          <button
            onClick={startEdit}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer transition-colors"
            style={{ color: 'var(--accent)', border: '1px solid var(--border)' }}
          >
            <Pencil size={12} />
            Edit
          </button>
        )}
      </div>

      <div className="px-6 py-5 space-y-4">
        {isLoading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-10 rounded-lg" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
            ))}
          </div>
        ) : (
          <>
            {GOVERNANCE_FIELDS.map((field) => {
              const current = editing ? formValues : (data ?? GOVERNANCE_DEFAULTS);
              const value = current[field.key];
              return (
                <div key={field.key}>
                  <div className="flex items-center gap-1.5 mb-1">
                    <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>{field.label}</label>
                    <span title={field.tooltip}>
                      <Info size={12} style={{ color: 'var(--text-muted)', cursor: 'help' }} />
                    </span>
                  </div>
                  {editing ? (
                    <div className="flex items-center gap-3">
                      <input
                        type="range"
                        min={field.min}
                        max={field.max}
                        step={field.step}
                        value={value}
                        onChange={(e) => setFormValues((prev) => ({ ...prev, [field.key]: Number(e.target.value) }))}
                        className="flex-1"
                        style={{ accentColor: 'var(--accent)' }}
                      />
                      <span className="text-sm font-mono w-14 text-right" style={{ color: 'var(--text-primary)' }}>
                        {value}{field.suffix}
                      </span>
                    </div>
                  ) : (
                    <p className="text-sm font-mono" style={{ color: 'var(--text-primary)' }}>
                      {value}{field.suffix}
                    </p>
                  )}
                </div>
              );
            })}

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
                  onClick={handleReset}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors"
                  style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
                >
                  <RotateCcw size={12} />
                  Reset to Defaults
                </button>
                <button
                  onClick={handleCancel}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors"
                  style={{ color: 'var(--text-secondary)' }}
                >
                  Cancel
                </button>
                {mutation.isError && (
                  <span className="text-xs" style={{ color: 'var(--danger)' }}>Failed to save</span>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Webhook Settings Section                                          */
/* ------------------------------------------------------------------ */

function WebhookSlot({
  label,
  description,
  eventKey,
  config,
  onChange,
  onTest,
  testing,
  readOnly,
}: {
  label: string;
  description: string;
  eventKey: string;
  config: WebhookConfig;
  onChange: (c: WebhookConfig) => void;
  onTest: () => void;
  testing: boolean;
  readOnly?: boolean;
}) {
  const [showSecret, setShowSecret] = useState(false);

  return (
    <div className="space-y-3 pb-4 border-b last:border-b-0" style={{ borderColor: 'var(--border)' }}>
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{label}</p>
          <p className="text-xs" style={{ color: 'var(--text-muted)' }}>{description}</p>
        </div>
        {!readOnly && (
          <label className="flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={config.enabled}
              onChange={(e) => onChange({ ...config, enabled: e.target.checked })}
              className="sr-only peer"
            />
            <div
              className="relative w-9 h-5 rounded-full transition-colors peer-checked:bg-emerald-500"
              style={{ backgroundColor: config.enabled ? '#10b981' : 'var(--border)' }}
            >
              <div
                className="absolute top-0.5 left-0.5 w-4 h-4 bg-white rounded-full transition-transform"
                style={{ transform: config.enabled ? 'translateX(16px)' : 'translateX(0)' }}
              />
            </div>
          </label>
        )}
      </div>

      <div className="space-y-2">
        <input
          type="url"
          placeholder="https://hooks.slack.com/services/..."
          value={config.url}
          onChange={(e) => onChange({ ...config, url: e.target.value })}
          disabled={readOnly}
          className="w-full rounded-lg border px-3 py-2 text-sm disabled:opacity-50"
          style={{ backgroundColor: 'var(--bg-main)', borderColor: 'var(--border)', color: 'var(--text-primary)' }}
        />
        <div className="flex gap-2">
          <div className="relative flex-1">
            <input
              type={showSecret ? 'text' : 'password'}
              placeholder="Signing secret (HMAC-SHA256)"
              value={config.secret}
              onChange={(e) => onChange({ ...config, secret: e.target.value })}
              disabled={readOnly}
              className="w-full rounded-lg border px-3 py-2 pr-9 text-sm disabled:opacity-50"
              style={{ backgroundColor: 'var(--bg-main)', borderColor: 'var(--border)', color: 'var(--text-primary)' }}
            />
            <button
              type="button"
              onClick={() => setShowSecret(!showSecret)}
              className="absolute right-2 top-1/2 -translate-y-1/2 p-1"
              style={{ color: 'var(--text-muted)' }}
            >
              {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          </div>
          {!readOnly && (
            <button
              onClick={onTest}
              disabled={!config.url || testing}
              className="px-3 py-2 rounded-lg text-xs font-medium border transition-colors disabled:opacity-40"
              style={{ borderColor: 'var(--border)', color: 'var(--text-secondary)' }}
            >
              {testing ? <Loader2 size={12} className="animate-spin" /> : 'Test'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function WebhookSection({ scopeOrgId, readOnly }: { scopeOrgId?: string | null; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [localConfig, setLocalConfig] = useState<WebhookSettings | null>(null);
  const [testingEvent, setTestingEvent] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ event: string; success: boolean; message: string } | null>(null);

  const { data: webhooks, isLoading } = useQuery({
    queryKey: ['webhooks', scopeOrgId],
    queryFn: () => api.getWebhooks(scopeOrgId),
  });

  const saveMutation = useMutation({
    mutationFn: (data: Partial<WebhookSettings>) => api.updateWebhooks(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['webhooks'] });
      setLocalConfig(null);
    },
  });

  const current = localConfig ?? webhooks;
  const isDirty = localConfig !== null;

  const updateSlot = (event: keyof WebhookSettings, config: WebhookConfig) => {
    setLocalConfig((prev) => ({
      vendor_status_changed: prev?.vendor_status_changed ?? webhooks?.vendor_status_changed ?? { url: '', secret: '', enabled: false },
      sentinel_alerts: prev?.sentinel_alerts ?? webhooks?.sentinel_alerts ?? { url: '', secret: '', enabled: false },
      [event]: config,
    }));
  };

  const handleTest = async (event: string) => {
    setTestingEvent(event);
    setTestResult(null);
    try {
      const res = await api.testWebhook(event);
      setTestResult({ event, ...res });
    } catch (err) {
      setTestResult({ event, success: false, message: err instanceof Error ? err.message : 'Failed' });
    } finally {
      setTestingEvent(null);
    }
  };

  if (isLoading || !current) return null;

  return (
    <div
      className="rounded-xl border"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)', animation: 'fadeIn 0.5s ease-out 0.25s both' }}
    >
      <div className="flex items-center gap-3 px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <Webhook size={18} style={{ color: 'var(--accent)' }} />
        <div>
          <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Webhooks</h2>
          <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Push vendor events to Slack, Teams, or custom endpoints</p>
        </div>
      </div>

      <div className="px-6 py-5 space-y-5">
        <WebhookSlot
          label="Vendor Status Changed"
          description="Fires when a vendor is put on probation, blocked, or restored"
          eventKey="vendor_status_changed"
          config={current.vendor_status_changed ?? { url: '', secret: '', enabled: false }}
          onChange={(c) => updateSlot('vendor_status_changed', c)}
          onTest={() => handleTest('vendor_status_changed')}
          testing={testingEvent === 'vendor_status_changed'}
          readOnly={readOnly}
        />
        <WebhookSlot
          label="Sentinel Alerts"
          description="Fires when the background sentinel detects vendors breaching thresholds"
          eventKey="sentinel_alerts"
          config={current.sentinel_alerts ?? { url: '', secret: '', enabled: false }}
          onChange={(c) => updateSlot('sentinel_alerts', c)}
          onTest={() => handleTest('sentinel_alerts')}
          testing={testingEvent === 'sentinel_alerts'}
          readOnly={readOnly}
        />

        {testResult && (
          <div
            className="rounded-lg px-3 py-2 text-xs"
            style={{
              backgroundColor: testResult.success ? 'rgba(0, 200, 83, 0.1)' : 'rgba(255, 59, 48, 0.1)',
              color: testResult.success ? 'var(--success)' : 'var(--danger)',
            }}
          >
            {testResult.message}
          </div>
        )}

        {!readOnly && isDirty && (
          <div className="flex gap-2">
            <button
              onClick={() => saveMutation.mutate(localConfig!)}
              disabled={saveMutation.isPending}
              className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
              style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
            >
              {saveMutation.isPending ? 'Saving...' : 'Save'}
            </button>
            <button
              onClick={() => setLocalConfig(null)}
              className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer border"
              style={{ borderColor: 'var(--border)', color: 'var(--text-secondary)' }}
            >
              Reset
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  SLA Settings Section                                              */
/* ------------------------------------------------------------------ */

const DEFAULT_SLA_CATEGORIES = [
  { key: 'LEGAL_MOLD', label: 'Legal / Mold' },
  { key: 'SAFETY_FIRE', label: 'Safety / Fire' },
  { key: 'MEP_ELECTRIC', label: 'Electrical' },
  { key: 'MEP_PLUMBING', label: 'Plumbing' },
  { key: 'MEP_HEATING', label: 'Heating' },
  { key: 'default', label: 'Default' },
];

function SlaSettingsSection({ scopeOrgId, readOnly }: { scopeOrgId?: string | null; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [formValues, setFormValues] = useState<SlaSettings>({});

  const { data, isLoading } = useQuery({
    queryKey: ['sla-settings', scopeOrgId],
    queryFn: () => api.getSlaSettings(scopeOrgId),
  });

  const mutation = useMutation({
    mutationFn: (values: Partial<SlaSettings>) => api.updateSlaSettings(values),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sla-settings'] });
      setEditing(false);
    },
  });

  const startEdit = () => {
    setFormValues(data ?? {});
    setEditing(true);
  };

  return (
    <div
      className="rounded-xl border"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)', animation: 'fadeIn 0.5s ease-out 0.3s both' }}
    >
      <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-3">
          <Clock size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>SLA Settings</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Configure response and resolution deadlines per category</p>
          </div>
        </div>
        {!readOnly && !editing && (
          <button
            onClick={startEdit}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
            style={{ color: 'var(--accent)', border: '1px solid var(--border)' }}
          >
            <Pencil size={12} />
            Edit
          </button>
        )}
      </div>

      <div className="px-6 py-5">
        {isLoading ? (
          <div className="space-y-2">
            {[1, 2, 3].map(i => (
              <div key={i} className="h-10 rounded-lg" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
            ))}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" style={{ color: 'var(--text-primary)' }}>
              <thead>
                <tr className="border-b" style={{ borderColor: 'var(--border)' }}>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Category</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Response (hours)</th>
                  <th className="text-left py-2 text-xs font-medium" style={{ color: 'var(--text-muted)' }}>Resolution (days)</th>
                </tr>
              </thead>
              <tbody>
                {DEFAULT_SLA_CATEGORIES.map(({ key, label }) => {
                  const current = editing ? formValues : (data ?? {});
                  const cat = current[key] ?? { response_hours: 72, resolution_days: 30 };
                  return (
                    <tr key={key} className="border-b" style={{ borderColor: 'var(--border)' }}>
                      <td className="py-3 text-sm font-medium">{label}</td>
                      <td className="py-3">
                        {editing ? (
                          <input
                            type="number"
                            min={1}
                            value={cat.response_hours}
                            onChange={e => setFormValues(prev => ({
                              ...prev,
                              [key]: { ...cat, response_hours: Number(e.target.value) },
                            }))}
                            className="w-20 px-2 py-1 rounded text-sm"
                            style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                          />
                        ) : (
                          <span className="text-sm font-mono">{cat.response_hours}h</span>
                        )}
                      </td>
                      <td className="py-3">
                        {editing ? (
                          <input
                            type="number"
                            min={1}
                            value={cat.resolution_days}
                            onChange={e => setFormValues(prev => ({
                              ...prev,
                              [key]: { ...cat, resolution_days: Number(e.target.value) },
                            }))}
                            className="w-20 px-2 py-1 rounded text-sm"
                            style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                          />
                        ) : (
                          <span className="text-sm font-mono">{cat.resolution_days}d</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>

            {editing && (
              <div className="flex items-center gap-2 pt-4">
                <button
                  onClick={() => mutation.mutate(formValues)}
                  disabled={mutation.isPending}
                  className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                  style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
                >
                  {mutation.isPending ? 'Saving...' : 'Save Changes'}
                </button>
                <button
                  onClick={() => setEditing(false)}
                  className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                  style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Digest Settings Section                                           */
/* ------------------------------------------------------------------ */

const DAY_NAMES = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

function DigestSettingsSection({ scopeOrgId, readOnly }: { scopeOrgId?: string | null; readOnly?: boolean }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<DigestSettings>({ frequency: 'disabled', day_of_week: 1, recipients: [], last_sent_at: null });
  const [previewHtml, setPreviewHtml] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ['digest-settings', scopeOrgId],
    queryFn: () => api.getDigestSettings(scopeOrgId),
  });

  const mutation = useMutation({
    mutationFn: (values: Partial<DigestSettings>) => api.updateDigestSettings(values),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['digest-settings'] });
      setEditing(false);
    },
  });

  const startEdit = () => {
    setForm(data ?? { frequency: 'disabled', day_of_week: 1, recipients: [], last_sent_at: null });
    setEditing(true);
  };

  const handlePreview = async () => {
    try {
      const html = await api.previewDigest();
      setPreviewHtml(html);
    } catch {
      // ignore
    }
  };

  return (
    <div
      className="rounded-xl border"
      style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)', animation: 'fadeIn 0.5s ease-out 0.35s both' }}
    >
      <div className="flex items-center justify-between px-6 py-4 border-b" style={{ borderColor: 'var(--border)' }}>
        <div className="flex items-center gap-3">
          <Mail size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Reports & Digests</h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>Automated weekly/monthly email summaries</p>
          </div>
        </div>
        {!readOnly && !editing && (
          <button
            onClick={startEdit}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
            style={{ color: 'var(--accent)', border: '1px solid var(--border)' }}
          >
            <Pencil size={12} />
            Edit
          </button>
        )}
      </div>

      <div className="px-6 py-5 space-y-4">
        {isLoading ? (
          <div className="h-16 rounded-lg" style={{ backgroundColor: 'var(--border)', animation: 'pulse 1.8s ease-in-out infinite' }} />
        ) : (
          <>
            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Frequency</label>
              {editing ? (
                <select
                  value={form.frequency}
                  onChange={e => setForm(prev => ({ ...prev, frequency: e.target.value as DigestSettings['frequency'] }))}
                  className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
                  style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                >
                  <option value="disabled">Disabled</option>
                  <option value="weekly">Weekly</option>
                  <option value="monthly">Monthly</option>
                </select>
              ) : (
                <p className="mt-1 text-sm capitalize" style={{ color: 'var(--text-primary)' }}>
                  {(data?.frequency ?? 'disabled')}
                </p>
              )}
            </div>

            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Day of Week</label>
              {editing ? (
                <select
                  value={form.day_of_week}
                  onChange={e => setForm(prev => ({ ...prev, day_of_week: Number(e.target.value) }))}
                  className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
                  style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)', color: 'var(--text-primary)' }}
                >
                  {DAY_NAMES.map((name, i) => (
                    <option key={i} value={i}>{name}</option>
                  ))}
                </select>
              ) : (
                <p className="mt-1 text-sm" style={{ color: 'var(--text-primary)' }}>
                  {DAY_NAMES[data?.day_of_week ?? 1]}
                </p>
              )}
            </div>

            {data?.last_sent_at && (
              <div>
                <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Last Sent</label>
                <p className="mt-1 text-sm" style={{ color: 'var(--text-muted)' }}>
                  {new Date(data.last_sent_at).toLocaleString()}
                </p>
              </div>
            )}

            {editing && (
              <div className="flex items-center gap-2 pt-2">
                <button
                  onClick={() => mutation.mutate({ frequency: form.frequency, day_of_week: form.day_of_week, recipients: form.recipients })}
                  disabled={mutation.isPending}
                  className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                  style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
                >
                  {mutation.isPending ? 'Saving...' : 'Save Changes'}
                </button>
                <button
                  onClick={() => setEditing(false)}
                  className="px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
                  style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
                >
                  Cancel
                </button>
              </div>
            )}

            {!readOnly && (
              <button
                onClick={handlePreview}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                style={{ color: 'var(--text-secondary)', border: '1px solid var(--border)' }}
              >
                Preview Digest
              </button>
            )}

            {previewHtml && (
              <div className="mt-4">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Preview</span>
                  <button
                    onClick={() => setPreviewHtml(null)}
                    className="text-xs cursor-pointer"
                    style={{ color: 'var(--text-muted)' }}
                  >
                    Close
                  </button>
                </div>
                <div
                  className="rounded-lg border p-4 overflow-auto max-h-96"
                  style={{ borderColor: 'var(--border)', backgroundColor: '#fff' }}
                  dangerouslySetInnerHTML={{ __html: previewHtml }}
                />
              </div>
            )}
          </>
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
  const [showReconfigure, setShowReconfigure] = useState(false);
  const { isPlatformUser, scopeOrgId, profile } = usePlatform();
  const isViewingOtherOrg = isPlatformUser && !!scopeOrgId;
  const role = profile?.role;
  const isAdmin = role === 'admin';

  // Org query only needed for admin sections (SSO, tenant status, etc.)
  const { data: org, isLoading, isError, refetch } = useQuery({
    queryKey: ['organization', scopeOrgId],
    queryFn: () => api.getOrganization(scopeOrgId),
    enabled: isAdmin,
  });

  // PM users skip the org query — render digest section directly
  if (!isAdmin) {
    return (
      <div className="space-y-6" style={{ animation: 'fadeIn 0.3s ease-out both' }}>
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
            <Settings size={22} className="inline-block mr-2 -mt-1" style={{ color: 'var(--accent)' }} />
            Reports & Digests
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            Configure automated report delivery and digest preferences
          </p>
        </div>
        <DigestSettingsSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      </div>
    );
  }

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

  const showWizard = !org.sso_enabled || showReconfigure;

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

      {showWizard && !isViewingOtherOrg && <SsoWizard org={org} resetMode={showReconfigure} />}
      <SsoSection org={org} onReconfigure={() => setShowReconfigure(true)} readOnly={isViewingOtherOrg} />
      <RoleMappingsSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <ScimTokensSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <TeamMembersSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <VendorGovernanceSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <WebhookSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <SlaSettingsSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <DigestSettingsSection scopeOrgId={scopeOrgId} readOnly={isViewingOtherOrg} />
      <AuditLogsSection />
    </div>
  );
}
