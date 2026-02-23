/**
 * Survey manifests loader
 */

import type { InspectionType, SurveyManifest } from '@/types';
import { legalMoldManifest } from './legalMold';
import { legalMoldVerificationManifest } from './legalMoldVerification';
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

const verificationManifests: Record<string, SurveyManifest> = {
  LEGAL_MOLD: legalMoldVerificationManifest,
};

export function getSurveyManifest(
  category: string,
  inspectionType: InspectionType = 'baseline'
): SurveyManifest | null {
  if (inspectionType === 'verification') {
    return verificationManifests[category] || manifests[category] || generalManifest;
  }
  return manifests[category] || generalManifest;
}

export {
  legalMoldManifest,
  legalMoldVerificationManifest,
  mepPlumbingManifest,
  safetyFireManifest,
  mepHeatingManifest,
  mepElectricManifest,
  generalManifest,
};
