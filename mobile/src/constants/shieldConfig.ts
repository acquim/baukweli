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

export function getShieldConfig(category: string): ShieldCategoryConfig {
  return SHIELD_REQUIREMENTS[category] ?? DEFAULT_CONFIG;
}
