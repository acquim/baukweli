/**
 * Shield requirements per ticket category.
 * Hard-gated categories cannot be submitted below 100% shield strength.
 */

import type { ShieldCategoryConfig } from '@/types';

const DEFAULT_CONFIG: ShieldCategoryConfig = {
  minPhotos: 1,
  requiresMoisture: false,
  requiresGps: false,
  gpsMaxAccuracy: 50,
  hardGate: false,
  label: 'Standard',
  hint: 'Requires 1 Photo',
};

export const SHIELD_REQUIREMENTS: Record<string, ShieldCategoryConfig> = {
  LEGAL_MOLD: {
    minPhotos: 4,
    requiresMoisture: true,
    requiresGps: true,
    gpsMaxAccuracy: 10,
    hardGate: true,
    label: 'High Liability Risk',
    hint: 'Requires 4 Photos + Sensor',
  },
  SAFETY_FIRE: {
    minPhotos: 3,
    requiresMoisture: false,
    requiresGps: true,
    gpsMaxAccuracy: 15,
    hardGate: true,
    label: 'Safety Code Violation',
    hint: 'Requires 3 Photos + GPS',
  },
  MEP_ELECTRIC: {
    minPhotos: 2,
    requiresMoisture: false,
    requiresGps: true,
    gpsMaxAccuracy: 20,
    hardGate: false,
    label: 'Electrical Safety',
    hint: 'Requires 2 Photos + GPS',
  },
  MEP_PLUMBING: {
    minPhotos: 2,
    requiresMoisture: false,
    requiresGps: false,
    gpsMaxAccuracy: 50,
    hardGate: false,
    label: 'Plumbing Issue',
    hint: 'Requires 2 Photos',
  },
  MEP_HEATING: {
    minPhotos: 1,
    requiresMoisture: false,
    requiresGps: false,
    gpsMaxAccuracy: 50,
    hardGate: false,
    label: 'Heating Issue',
    hint: 'Requires 1 Photo',
  },
};

/**
 * Post-fix verification thresholds per category.
 * Mirrors backend VERIFICATION_THRESHOLDS in src/services/verification.py
 */
export interface VerificationConfig {
  maxPostFixMoisture: number | null;
  minPhotos: number;
  requiresTenantSignoff: boolean;
  minEvidenceReadiness: number;
}

const DEFAULT_VERIFICATION: VerificationConfig = {
  maxPostFixMoisture: null,
  minPhotos: 1,
  requiresTenantSignoff: false,
  minEvidenceReadiness: 70,
};

export const VERIFICATION_REQUIREMENTS: Record<string, VerificationConfig> = {
  LEGAL_MOLD: {
    maxPostFixMoisture: 15,
    minPhotos: 2,
    requiresTenantSignoff: true,
    minEvidenceReadiness: 90,
  },
  STRUCTURAL_ROOF: {
    maxPostFixMoisture: null,
    minPhotos: 1,
    requiresTenantSignoff: false,
    minEvidenceReadiness: 80,
  },
  MEP_PLUMBING: {
    maxPostFixMoisture: null,
    minPhotos: 1,
    requiresTenantSignoff: false,
    minEvidenceReadiness: 85,
  },
};

export function getShieldConfig(category: string): ShieldCategoryConfig {
  return SHIELD_REQUIREMENTS[category] ?? DEFAULT_CONFIG;
}

export function getVerificationConfig(category: string): VerificationConfig {
  return VERIFICATION_REQUIREMENTS[category] ?? DEFAULT_VERIFICATION;
}
