import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  Shield,
  Globe,
  Check,
  X,
  ChevronRight,
  Loader2,
  Eye,
  EyeOff,
  RotateCcw,
  AlertTriangle,
  Zap,
} from 'lucide-react';
import { api } from '@/lib/api';
import type { OrganizationInfo, IdpType, SsoWizardStatus } from '@/types/api';

/* ------------------------------------------------------------------ */
/*  Step indicator                                                     */
/* ------------------------------------------------------------------ */

const STEPS = [
  { key: 'domain', label: 'Domain' },
  { key: 'federation', label: 'Federation' },
  { key: 'mappings', label: 'Mappings' },
  { key: 'activate', label: 'Activate' },
] as const;

function wizardStepToIndex(step: string | null): number {
  if (!step) return 0;
  switch (step) {
    case 'domain_claimed':
      return 1;
    case 'connection_configured':
    case 'mappings_done':
      return 2;
    case 'tested':
      return 3;
    case 'active':
      return 4;
    default:
      return 0;
  }
}

function StepIndicator({ currentStep }: { currentStep: number }) {
  return (
    <div className="flex items-center gap-2">
      {STEPS.map((step, i) => {
        const done = i < currentStep;
        const active = i === currentStep;
        return (
          <div key={step.key} className="flex items-center gap-2">
            <div className="flex items-center gap-1.5">
              <div
                className="w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold transition-all"
                style={{
                  backgroundColor: done
                    ? 'var(--accent)'
                    : active
                      ? 'rgba(0, 242, 255, 0.15)'
                      : 'var(--bg-primary)',
                  color: done ? '#fff' : active ? 'var(--accent)' : 'var(--text-muted)',
                  border: active ? '2px solid var(--accent)' : '1px solid var(--border)',
                }}
              >
                {done ? <Check size={12} /> : i + 1}
              </div>
              <span
                className="text-xs font-medium hidden sm:inline"
                style={{ color: done || active ? 'var(--text-primary)' : 'var(--text-muted)' }}
              >
                {step.label}
              </span>
            </div>
            {i < STEPS.length - 1 && (
              <div
                className="w-8 h-px"
                style={{ backgroundColor: done ? 'var(--accent)' : 'var(--border)' }}
              />
            )}
          </div>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 1: Domain Claim                                               */
/* ------------------------------------------------------------------ */

function DomainStep({
  org,
  onComplete,
}: {
  org: OrganizationInfo;
  onComplete: () => void;
}) {
  const [domain, setDomain] = useState(org.domain ?? '');
  const [availability, setAvailability] = useState<{ available: boolean; message: string } | null>(null);
  const queryClient = useQueryClient();

  const checkMutation = useMutation({
    mutationFn: () => api.checkDomain({ domain }),
    onSuccess: (data) => setAvailability(data),
  });

  const claimMutation = useMutation({
    mutationFn: () => api.claimDomain({ domain }),
    onSuccess: async () => {
      // Wait for cache to update before advancing so subsequent steps see fresh data
      await queryClient.invalidateQueries({ queryKey: ['organization'] });
      await queryClient.invalidateQueries({ queryKey: ['sso-status'] });
      onComplete();
    },
  });

  return (
    <div className="space-y-4">
      <div>
        <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
          Enter your company's email domain to claim it for SSO.
        </p>
      </div>

      <div>
        <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
          Domain
        </label>
        <div className="mt-1 flex gap-2">
          <input
            value={domain}
            onChange={(e) => {
              setDomain(e.target.value);
              setAvailability(null);
            }}
            placeholder="example.com"
            className="flex-1 px-3 py-2 rounded-lg text-sm"
            style={{
              backgroundColor: 'var(--bg-primary)',
              border: '1px solid var(--border)',
              color: 'var(--text-primary)',
            }}
          />
          <button
            onClick={() => checkMutation.mutate()}
            disabled={!domain.trim() || checkMutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors shrink-0"
            style={{
              color: 'var(--accent)',
              border: '1px solid var(--border)',
              opacity: !domain.trim() ? 0.5 : 1,
            }}
          >
            {checkMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Globe size={14} />
            )}
            Check
          </button>
        </div>
      </div>

      {/* Availability result */}
      {availability && (
        <div
          className="rounded-lg p-3 flex items-center gap-2 text-xs"
          style={{
            backgroundColor: availability.available
              ? 'rgba(0, 200, 83, 0.1)'
              : 'rgba(255, 59, 48, 0.1)',
            border: `1px solid ${availability.available ? 'rgba(0, 200, 83, 0.3)' : 'rgba(255, 59, 48, 0.3)'}`,
            color: availability.available ? '#00C853' : '#FF3B30',
          }}
        >
          {availability.available ? <Check size={14} /> : <X size={14} />}
          {availability.message}
        </div>
      )}

      {checkMutation.isError && (
        <div
          className="rounded-lg p-3 flex items-center gap-2 text-xs"
          style={{
            backgroundColor: 'rgba(255, 59, 48, 0.1)',
            border: '1px solid rgba(255, 59, 48, 0.3)',
            color: '#FF3B30',
          }}
        >
          <AlertTriangle size={14} />
          {checkMutation.error.message}
        </div>
      )}

      {availability?.available && (
        <button
          onClick={() => claimMutation.mutate()}
          disabled={claimMutation.isPending}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-colors"
          style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
        >
          {claimMutation.isPending ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            <Check size={14} />
          )}
          Claim Domain
        </button>
      )}

      {claimMutation.isError && (
        <div
          className="rounded-lg p-3 flex items-center gap-2 text-xs"
          style={{
            backgroundColor: 'rgba(255, 59, 48, 0.1)',
            border: '1px solid rgba(255, 59, 48, 0.3)',
            color: '#FF3B30',
          }}
        >
          <AlertTriangle size={14} />
          {claimMutation.error.message}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 2: Federation Setup                                           */
/* ------------------------------------------------------------------ */

const IDP_OPTIONS: { type: IdpType; label: string; description: string }[] = [
  { type: 'okta', label: 'Okta', description: 'OIDC federation via Okta' },
  { type: 'google_workspace', label: 'Google Workspace', description: 'Login with Google organization' },
  { type: 'azure_ad', label: 'Azure AD', description: 'Microsoft Entra ID (Azure AD)' },
  { type: 'saml_generic', label: 'SAML 2.0', description: 'Generic SAML identity provider' },
];

function FederationStep({
  org,
  initialIdpType,
  onComplete,
}: {
  org: OrganizationInfo;
  initialIdpType: string | null;
  onComplete: () => void;
}) {
  const [selected, setSelected] = useState<IdpType | null>(
    (initialIdpType as IdpType) ?? null,
  );
  const [showSecret, setShowSecret] = useState(false);
  const [formData, setFormData] = useState<Record<string, string>>({});
  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: async () => {
      // Verify domain is still claimed before submitting (guards against stale wizard state)
      const currentStatus = await api.getSsoStatus();
      if (!currentStatus.auth0_org_id) {
        throw new Error('Domain must be claimed first. Please go back to Step 1.');
      }
      return api.configureConnection({
        idp_type: selected!,
        ...formData,
      } as Parameters<typeof api.configureConnection>[0]);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sso-status'] });
      onComplete();
    },
  });

  const updateField = (key: string, value: string) => {
    setFormData((prev) => ({ ...prev, [key]: value }));
  };

  const renderFields = () => {
    if (!selected) return null;

    const inputStyle = {
      backgroundColor: 'var(--bg-card)' as const,
      border: '1px solid var(--border)' as const,
      color: 'var(--text-primary)' as const,
    };

    switch (selected) {
      case 'okta':
        return (
          <>
            <Field label="Okta Domain" placeholder="mycompany.okta.com" fieldKey="okta_domain" value={formData.okta_domain ?? ''} onChange={updateField} style={inputStyle} />
            <Field label="Client ID" placeholder="0oaxxxx" fieldKey="client_id" value={formData.client_id ?? ''} onChange={updateField} style={inputStyle} />
            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Client Secret</label>
              <div className="mt-1 relative">
                <input
                  type={showSecret ? 'text' : 'password'}
                  value={formData.client_secret ?? ''}
                  onChange={(e) => updateField('client_secret', e.target.value)}
                  placeholder="Client secret"
                  className="block w-full px-3 py-2 pr-10 rounded-lg text-sm"
                  style={inputStyle}
                />
                <button
                  type="button"
                  onClick={() => setShowSecret(!showSecret)}
                  className="absolute right-2 top-1/2 -translate-y-1/2 cursor-pointer"
                  style={{ color: 'var(--text-muted)' }}
                >
                  {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>
          </>
        );
      case 'google_workspace':
        return (
          <Field
            label="Hosted Domain (hd)"
            placeholder={org.domain ?? 'example.com'}
            fieldKey="google_hd"
            value={formData.google_hd ?? org.domain ?? ''}
            onChange={updateField}
            style={inputStyle}
          />
        );
      case 'azure_ad':
        return (
          <>
            <Field label="Client ID" placeholder="Application (client) ID" fieldKey="client_id" value={formData.client_id ?? ''} onChange={updateField} style={inputStyle} />
            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>Client Secret</label>
              <div className="mt-1 relative">
                <input
                  type={showSecret ? 'text' : 'password'}
                  value={formData.client_secret ?? ''}
                  onChange={(e) => updateField('client_secret', e.target.value)}
                  placeholder="Client secret"
                  className="block w-full px-3 py-2 pr-10 rounded-lg text-sm"
                  style={inputStyle}
                />
                <button
                  type="button"
                  onClick={() => setShowSecret(!showSecret)}
                  className="absolute right-2 top-1/2 -translate-y-1/2 cursor-pointer"
                  style={{ color: 'var(--text-muted)' }}
                >
                  {showSecret ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>
            <Field label="Metadata URL" placeholder="https://login.microsoftonline.com/..." fieldKey="metadata_url" value={formData.metadata_url ?? ''} onChange={updateField} style={inputStyle} />
          </>
        );
      case 'saml_generic':
        return (
          <>
            <Field label="Sign-in URL" placeholder="https://idp.example.com/sso/saml" fieldKey="sign_in_url" value={formData.sign_in_url ?? ''} onChange={updateField} style={inputStyle} />
            <Field label="Metadata URL" placeholder="https://idp.example.com/metadata" fieldKey="metadata_url" value={formData.metadata_url ?? ''} onChange={updateField} style={inputStyle} />
            <div>
              <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                Signing Certificate
              </label>
              <textarea
                value={formData.signing_cert ?? ''}
                onChange={(e) => updateField('signing_cert', e.target.value)}
                placeholder="-----BEGIN CERTIFICATE-----"
                rows={4}
                className="mt-1 block w-full px-3 py-2 rounded-lg text-sm font-mono"
                style={inputStyle}
              />
            </div>
          </>
        );
    }
  };

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
        Choose your identity provider and enter connection details.
      </p>

      {/* IdP cards */}
      <div className="grid grid-cols-2 gap-3">
        {IDP_OPTIONS.map((idp) => (
          <button
            key={idp.type}
            onClick={() => {
              setSelected(idp.type);
              setFormData({});
            }}
            className="text-left rounded-lg p-3 cursor-pointer transition-all"
            style={{
              backgroundColor:
                selected === idp.type ? 'rgba(0, 242, 255, 0.08)' : 'var(--bg-primary)',
              border: `2px solid ${selected === idp.type ? 'var(--accent)' : 'var(--border)'}`,
            }}
          >
            <span
              className="text-sm font-semibold block"
              style={{ color: 'var(--text-primary)' }}
            >
              {idp.label}
            </span>
            <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
              {idp.description}
            </span>
          </button>
        ))}
      </div>

      {/* Dynamic form */}
      {selected && (
        <div
          className="rounded-lg p-4 space-y-3"
          style={{ backgroundColor: 'var(--bg-primary)', border: '1px solid var(--border)' }}
        >
          {renderFields()}

          <button
            onClick={() => mutation.mutate()}
            disabled={mutation.isPending}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer mt-2"
            style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
          >
            {mutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <ChevronRight size={14} />
            )}
            Configure Connection
          </button>

          {mutation.isError && (
            <div
              className="rounded-lg p-3 flex items-center gap-2 text-xs mt-2"
              style={{
                backgroundColor: 'rgba(255, 59, 48, 0.1)',
                border: '1px solid rgba(255, 59, 48, 0.3)',
                color: '#FF3B30',
              }}
            >
              <AlertTriangle size={14} />
              {mutation.error.message}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Field({
  label,
  placeholder,
  fieldKey,
  value,
  onChange,
  style,
}: {
  label: string;
  placeholder: string;
  fieldKey: string;
  value: string;
  onChange: (key: string, value: string) => void;
  style: React.CSSProperties;
}) {
  return (
    <div>
      <label className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
        {label}
      </label>
      <input
        value={value}
        onChange={(e) => onChange(fieldKey, e.target.value)}
        placeholder={placeholder}
        className="mt-1 block w-full px-3 py-2 rounded-lg text-sm"
        style={style}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 3: Role Mappings (thin wrapper)                               */
/* ------------------------------------------------------------------ */

function MappingsStep({ onComplete }: { onComplete: () => void }) {
  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
        Map your IdP groups to Baukweli roles. You can configure this later from the Group Mappings section below.
      </p>

      <div
        className="rounded-lg p-4 text-sm"
        style={{
          backgroundColor: 'var(--bg-primary)',
          border: '1px solid var(--border)',
          color: 'var(--text-muted)',
        }}
      >
        Group mappings are managed in the dedicated section below this wizard.
        Click "Continue" to proceed to testing.
      </div>

      <button
        onClick={onComplete}
        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
        style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
      >
        <ChevronRight size={14} />
        Continue
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Step 4: Test & Activate                                            */
/* ------------------------------------------------------------------ */

function ActivateStep({ onComplete }: { onComplete: () => void }) {
  const queryClient = useQueryClient();
  const [confirmActivate, setConfirmActivate] = useState(false);

  const testMutation = useMutation({
    mutationFn: api.testSsoConnection,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sso-status'] });
    },
  });

  const activateMutation = useMutation({
    mutationFn: api.activateSso,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['organization'] });
      queryClient.invalidateQueries({ queryKey: ['sso-status'] });
      onComplete();
    },
  });

  const testResult = testMutation.data;

  return (
    <div className="space-y-4">
      <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
        Test your SSO connection and activate when ready.
      </p>

      {/* Test button */}
      <div className="space-y-3">
        <button
          onClick={() => testMutation.mutate()}
          disabled={testMutation.isPending}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
          style={{ color: 'var(--accent)', border: '1px solid var(--border)' }}
        >
          {testMutation.isPending ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            <Zap size={14} />
          )}
          Test Connection
        </button>

        {/* Test result */}
        {testResult && (
          <div
            className="rounded-lg p-3 flex items-center gap-2 text-xs"
            style={{
              backgroundColor:
                testResult.status === 'success'
                  ? 'rgba(0, 200, 83, 0.1)'
                  : 'rgba(255, 59, 48, 0.1)',
              border: `1px solid ${testResult.status === 'success' ? 'rgba(0, 200, 83, 0.3)' : 'rgba(255, 59, 48, 0.3)'}`,
              color: testResult.status === 'success' ? '#00C853' : '#FF3B30',
            }}
          >
            {testResult.status === 'success' ? <Check size={14} /> : <X size={14} />}
            {testResult.message}
          </div>
        )}

        {testMutation.isError && (
          <div
            className="rounded-lg p-3 flex items-center gap-2 text-xs"
            style={{
              backgroundColor: 'rgba(255, 59, 48, 0.1)',
              border: '1px solid rgba(255, 59, 48, 0.3)',
              color: '#FF3B30',
            }}
          >
            <AlertTriangle size={14} />
            {testMutation.error.message}
          </div>
        )}
      </div>

      {/* Activate */}
      {testResult?.status === 'success' && (
        <div className="pt-2 space-y-2">
          {!confirmActivate ? (
            <button
              onClick={() => setConfirmActivate(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer"
              style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
            >
              <Shield size={14} />
              Activate SSO
            </button>
          ) : (
            <div className="flex items-center gap-2">
              <span className="text-xs" style={{ color: 'var(--text-muted)' }}>
                Activate SSO for your organization?
              </span>
              <button
                onClick={() => activateMutation.mutate()}
                disabled={activateMutation.isPending}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                style={{ backgroundColor: 'var(--accent)', color: '#fff' }}
              >
                {activateMutation.isPending ? (
                  <Loader2 size={12} className="animate-spin" />
                ) : (
                  <Check size={12} />
                )}
                Confirm
              </button>
              <button
                onClick={() => setConfirmActivate(false)}
                className="inline-flex items-center px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
                style={{ color: 'var(--text-muted)', border: '1px solid var(--border)' }}
              >
                Cancel
              </button>
            </div>
          )}

          {activateMutation.isError && (
            <div
              className="rounded-lg p-3 flex items-center gap-2 text-xs"
              style={{
                backgroundColor: 'rgba(255, 59, 48, 0.1)',
                border: '1px solid rgba(255, 59, 48, 0.3)',
                color: '#FF3B30',
              }}
            >
              <AlertTriangle size={14} />
              {activateMutation.error.message}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main Wizard                                                        */
/* ------------------------------------------------------------------ */

export function SsoWizard({
  org,
  resetMode = false,
}: {
  org: OrganizationInfo;
  resetMode?: boolean;
}) {
  const queryClient = useQueryClient();

  const { data: status, isLoading } = useQuery<SsoWizardStatus>({
    queryKey: ['sso-status'],
    queryFn: api.getSsoStatus,
  });

  const resetMutation = useMutation({
    mutationFn: api.resetSso,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['organization'] });
      queryClient.invalidateQueries({ queryKey: ['sso-status'] });
    },
  });

  // Derive current step from server state
  const serverStep = wizardStepToIndex(status?.wizard_step ?? null);
  const [step, setStep] = useState(0);

  // Sync step from server on load
  useEffect(() => {
    if (status) {
      setStep(wizardStepToIndex(status.wizard_step));
    }
  }, [status]);

  // Handle reset mode
  useEffect(() => {
    if (resetMode && status && !resetMutation.isPending) {
      resetMutation.mutate();
    }
    // Only run once on mount when resetMode is true
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resetMode]);

  if (isLoading) {
    return (
      <div
        className="rounded-xl border"
        style={{ backgroundColor: 'var(--bg-card)', borderColor: 'var(--border)' }}
      >
        <div className="px-6 py-8 flex items-center justify-center">
          <Loader2 size={24} className="animate-spin" style={{ color: 'var(--text-muted)' }} />
        </div>
      </div>
    );
  }

  // If wizard is complete (active), don't show
  if (status?.wizard_step === 'active' && !resetMode) {
    return null;
  }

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
      <div
        className="flex items-center justify-between px-6 py-4 border-b"
        style={{ borderColor: 'var(--border)' }}
      >
        <div className="flex items-center gap-3">
          <Shield size={18} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              SSO Configuration
            </h2>
            <p className="text-xs mt-0.5" style={{ color: 'var(--text-muted)' }}>
              Set up single sign-on for your organization
            </p>
          </div>
        </div>
        {serverStep > 0 && (
          <button
            onClick={() => resetMutation.mutate()}
            disabled={resetMutation.isPending}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer"
            style={{ color: 'var(--text-muted)', border: '1px solid var(--border)' }}
          >
            <RotateCcw size={12} />
            Reset
          </button>
        )}
      </div>

      {/* Step indicator */}
      <div className="px-6 pt-4">
        <StepIndicator currentStep={step} />
      </div>

      {/* Step content */}
      <div className="px-6 py-5">
        {step === 0 && (
          <DomainStep org={org} onComplete={() => setStep(1)} />
        )}
        {step === 1 && (
          <FederationStep
            org={org}
            initialIdpType={status?.idp_type ?? null}
            onComplete={() => setStep(2)}
          />
        )}
        {step === 2 && <MappingsStep onComplete={() => setStep(3)} />}
        {step === 3 && <ActivateStep onComplete={() => setStep(4)} />}
        {step === 4 && (
          <div
            className="rounded-lg p-4 flex items-center gap-3"
            style={{
              backgroundColor: 'rgba(0, 200, 83, 0.1)',
              border: '1px solid rgba(0, 200, 83, 0.3)',
            }}
          >
            <Check size={18} style={{ color: '#00C853' }} />
            <div>
              <p className="text-sm font-semibold" style={{ color: '#00C853' }}>
                SSO is active
              </p>
              <p className="text-xs mt-0.5" style={{ color: '#00C853', opacity: 0.8 }}>
                Your organization's identity provider is connected.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
