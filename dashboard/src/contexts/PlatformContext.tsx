import { createContext, useContext, useState, useCallback, type ReactNode } from 'react';
import type { MeResponse } from '@/types/api';

interface PlatformContextType {
  isPlatformUser: boolean;
  scopeOrgId: string | null;
  setScopeOrgId: (id: string | null) => void;
  scopeOrgName: string | null;
  setScopeOrgName: (name: string | null) => void;
  scopeOrgStatus: string | null;
  setScopeOrgStatus: (status: string | null) => void;
  profile: MeResponse | null;
  setProfile: (profile: MeResponse | null) => void;
}

const PlatformContext = createContext<PlatformContextType>({
  isPlatformUser: false,
  scopeOrgId: null,
  setScopeOrgId: () => {},
  scopeOrgName: null,
  setScopeOrgName: () => {},
  scopeOrgStatus: null,
  setScopeOrgStatus: () => {},
  profile: null,
  setProfile: () => {},
});

export function PlatformProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<MeResponse | null>(null);
  const [scopeOrgId, setScopeOrgId] = useState<string | null>(null);
  const [scopeOrgName, setScopeOrgName] = useState<string | null>(null);
  const [scopeOrgStatus, setScopeOrgStatus] = useState<string | null>(null);

  const isPlatformUser = profile?.is_platform_user ?? false;

  const handleSetScopeOrgId = useCallback((id: string | null) => {
    setScopeOrgId(id);
    if (!id) {
      setScopeOrgName(null);
      setScopeOrgStatus(null);
    }
  }, []);

  return (
    <PlatformContext.Provider
      value={{
        isPlatformUser,
        scopeOrgId,
        setScopeOrgId: handleSetScopeOrgId,
        scopeOrgName,
        setScopeOrgName,
        scopeOrgStatus,
        setScopeOrgStatus,
        profile,
        setProfile,
      }}
    >
      {children}
    </PlatformContext.Provider>
  );
}

export function usePlatform() {
  return useContext(PlatformContext);
}
