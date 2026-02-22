import { useState, useEffect, useRef } from 'react';
import { Globe, ChevronDown } from 'lucide-react';
import { api } from '@/lib/api';
import { usePlatform } from '@/contexts/PlatformContext';
import type { OrgListItem } from '@/types/api';

export function OrgSelector() {
  const { scopeOrgId, setScopeOrgId, setScopeOrgName, setScopeOrgStatus } = usePlatform();
  const [orgs, setOrgs] = useState<OrgListItem[]>([]);
  const [open, setOpen] = useState(false);
  const btnRef = useRef<HTMLButtonElement>(null);
  const [menuPos, setMenuPos] = useState({ top: 0, left: 0 });

  useEffect(() => {
    api.listOrganizations().then((res) => setOrgs(res.items.filter((o) => !o.is_platform))).catch(() => {});
  }, []);

  const selected = orgs.find((o) => o.id === scopeOrgId);
  const label = selected ? selected.name : 'All Organizations';

  const handleOpen = () => {
    if (!open && btnRef.current) {
      const rect = btnRef.current.getBoundingClientRect();
      setMenuPos({ top: rect.bottom + 4, left: rect.left });
    }
    setOpen(!open);
  };

  return (
    <div>
      <button
        ref={btnRef}
        onClick={handleOpen}
        className="flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm cursor-pointer"
        style={{
          backgroundColor: 'var(--bg-card)',
          border: '1px solid var(--border)',
          color: 'var(--text-primary)',
        }}
      >
        <Globe size={14} style={{ color: 'var(--accent)' }} />
        <span className="max-w-[180px] truncate">{label}</span>
        <ChevronDown size={14} style={{ color: 'var(--text-muted)' }} />
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-[55]" onClick={() => setOpen(false)} />
          <div
            className="fixed z-[60] w-64 rounded-lg shadow-lg overflow-hidden"
            style={{
              top: menuPos.top,
              left: menuPos.left,
              backgroundColor: 'var(--bg-card)',
              border: '1px solid var(--border)',
            }}
          >
            <button
              onClick={() => {
                setScopeOrgId(null);
                setScopeOrgName(null);
                setScopeOrgStatus(null);
                setOpen(false);
              }}
              className="w-full px-3 py-2 text-left text-sm flex items-center gap-2 cursor-pointer"
              style={{
                color: !scopeOrgId ? 'var(--accent)' : 'var(--text-primary)',
                backgroundColor: !scopeOrgId ? 'var(--accent-muted)' : 'transparent',
              }}
            >
              <Globe size={14} />
              All Organizations
            </button>
            {orgs.map((org) => (
              <button
                key={org.id}
                onClick={() => {
                  setScopeOrgId(org.id);
                  setScopeOrgName(org.name);
                  setScopeOrgStatus(org.tenant_status);
                  setOpen(false);
                }}
                className="w-full px-3 py-2 text-left text-sm flex items-center justify-between cursor-pointer"
                style={{
                  color: scopeOrgId === org.id ? 'var(--accent)' : 'var(--text-primary)',
                  backgroundColor: scopeOrgId === org.id ? 'var(--accent-muted)' : 'transparent',
                }}
              >
                <span className="truncate">{org.name}</span>
                <span
                  className="text-[10px] px-1.5 py-0.5 rounded uppercase font-semibold flex-shrink-0"
                  style={{
                    color: org.tenant_status === 'active' ? '#00C853' : org.tenant_status === 'suspended' ? '#FF3B30' : '#F5A623',
                    backgroundColor: org.tenant_status === 'active' ? '#00C85315' : org.tenant_status === 'suspended' ? '#FF3B3015' : '#F5A62315',
                  }}
                >
                  {org.tenant_status}
                </span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
