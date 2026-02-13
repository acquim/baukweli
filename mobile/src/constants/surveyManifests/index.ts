/**
 * Survey manifests loader
 */

import type { SurveyManifest } from '@/types';
import { legalMoldManifest } from './legalMold';
import { mepPlumbingManifest } from './mepPlumbing';
import { safetyFireManifest } from './safetyFire';
import { mepHeatingManifest } from './mepHeating';
import { mepElectricManifest } from './mepElectric';
import { generalManifest } from './general';

const manifests: Record<string, SurveyManifest> = {
  LEGAL_MOLD: legalMoldManifest,
  MEP_PLUMBING: mepPlumbingManifest,
  SAFETY_FIRE: safetyFireManifest,
  MEP_HEATING: mepHeatingManifest,
  MEP_ELECTRIC: mepElectricManifest,
};

export function getSurveyManifest(category: string): SurveyManifest | null {
  return manifests[category] || generalManifest;
}

export {
  legalMoldManifest,
  mepPlumbingManifest,
  safetyFireManifest,
  mepHeatingManifest,
  mepElectricManifest,
  generalManifest,
};
