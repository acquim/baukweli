/**
 * Shield strength computation — pure function validator.
 * No side effects, fully testable.
 */

import { getShieldConfig, getVerificationConfig } from '@/constants/shieldConfig';
import type { GpsStatus, InspectionType, ShieldLevel, ShieldRequirement, ShieldState } from '@/types';

interface GpsInput {
  status: GpsStatus;
  accuracy: number | null;
}

export function computeShieldState(
  category: string,
  surveyData: Record<string, unknown>,
  photoCount: number,
  gps: GpsInput,
  inspectionType: InspectionType = 'baseline'
): ShieldState {
  if (inspectionType === 'verification') {
    return computeVerificationShieldState(category, surveyData, photoCount, gps);
  }

  const config = getShieldConfig(category);
  const requirements: ShieldRequirement[] = [];

  // 1. Photo requirement
  const photosMet = photoCount >= config.minPhotos;
  requirements.push({
    id: 'photos',
    label: `${config.minPhotos}+ photos captured`,
    met: photosMet,
  });

  // 2. Moisture requirement (LEGAL_MOLD)
  if (config.requiresMoisture) {
    const readings = surveyData.readings;
    let moistureMet = false;
    if (readings && typeof readings === 'object') {
      // multipoint_scan stores { p1: value, p2: value, ... }
      const values = Object.values(readings as Record<string, unknown>);
      moistureMet = values.filter((v) => v !== null && v !== undefined && v !== '').length >= 2;
    }
    requirements.push({
      id: 'moisture',
      label: 'Moisture readings recorded',
      met: moistureMet,
    });
  }

  // 3. GPS requirement — locked is sufficient; accuracy is best-effort
  if (config.requiresGps) {
    const gpsLocked = gps.status === 'locked';
    requirements.push({
      id: 'gps',
      label: gpsLocked
        ? `GPS locked${gps.accuracy !== null ? ` (${Math.round(gps.accuracy)}m)` : ''}`
        : 'GPS lock required',
      met: gpsLocked,
    });
  }

  // 4. Required survey fields (from surveyData completeness)
  const filledFields = Object.entries(surveyData).filter(
    ([key, val]) => key !== 'notes' && val !== null && val !== undefined && val !== ''
  ).length;
  const hasSurveyData = filledFields >= 2;
  requirements.push({
    id: 'survey',
    label: 'Survey fields completed',
    met: hasSurveyData,
  });

  // Compute percentage
  const metCount = requirements.filter((r) => r.met).length;
  const total = requirements.length;
  const percentage = total > 0 ? Math.round((metCount / total) * 100) : 0;

  // Determine level
  let level: ShieldLevel;
  if (percentage < 25) level = 'none';
  else if (percentage < 50) level = 'partial';
  else if (percentage < 90) level = 'strong';
  else level = 'airtight';

  // Missing items
  const missingItems = requirements.filter((r) => !r.met).map((r) => r.label);

  // Can submit?
  const canSubmit = config.hardGate ? percentage === 100 : true;

  return { percentage, level, requirements, missingItems, canSubmit };
}

/**
 * Shield state for verification mode — checks post-fix evidence quality.
 */
function computeVerificationShieldState(
  category: string,
  surveyData: Record<string, unknown>,
  photoCount: number,
  gps: GpsInput
): ShieldState {
  const vConfig = getVerificationConfig(category);
  const requirements: ShieldRequirement[] = [];

  // 1. Post-fix photos
  const photosMet = photoCount >= vConfig.minPhotos;
  requirements.push({
    id: 'photos',
    label: `${vConfig.minPhotos}+ post-fix photos`,
    met: photosMet,
  });

  // 2. Post-fix moisture readings (if category requires moisture threshold)
  if (vConfig.maxPostFixMoisture !== null) {
    const readings = surveyData.readings;
    let moistureMet = false;
    if (readings && typeof readings === 'object') {
      const values = Object.values(readings as Record<string, unknown>);
      const numericValues = values
        .filter((v) => v !== null && v !== undefined && v !== '')
        .map((v) => Number(v));
      // All readings must be below threshold
      moistureMet =
        numericValues.length >= 2 &&
        numericValues.every((v) => !isNaN(v) && v <= vConfig.maxPostFixMoisture!);
    }
    requirements.push({
      id: 'moisture',
      label: `Post-fix moisture ≤ ${vConfig.maxPostFixMoisture}%`,
      met: moistureMet,
    });
  }

  // 3. Tenant sign-off (if required)
  if (vConfig.requiresTenantSignoff) {
    const tenantPresent = surveyData.tenant_present === true;
    const tenantConfirms = surveyData.tenant_confirms_satisfactory === true;
    // If tenant is present, they must confirm; if absent, sign-off requirement is waived
    const signoffMet = tenantPresent ? tenantConfirms : true;
    requirements.push({
      id: 'tenant_signoff',
      label: tenantPresent
        ? tenantConfirms
          ? 'Tenant confirms repair satisfactory'
          : 'Tenant sign-off required'
        : 'Tenant sign-off (absent - waived)',
      met: signoffMet,
    });
  }

  // 4. Source dry confirmation
  const sourceDry = surveyData.source_fully_dry === true;
  requirements.push({
    id: 'source_dry',
    label: 'Source of moisture confirmed dry',
    met: sourceDry,
  });

  // 5. Root cause addressed
  const rootCause = surveyData.root_cause_addressed;
  const rootCauseMet = rootCause === 'yes' || rootCause === 'partial';
  requirements.push({
    id: 'root_cause',
    label: 'Root cause addressed',
    met: rootCauseMet,
  });

  // Compute percentage
  const metCount = requirements.filter((r) => r.met).length;
  const total = requirements.length;
  const percentage = total > 0 ? Math.round((metCount / total) * 100) : 0;

  // Determine level
  let level: ShieldLevel;
  if (percentage < 25) level = 'none';
  else if (percentage < 50) level = 'partial';
  else if (percentage < 90) level = 'strong';
  else level = 'airtight';

  const missingItems = requirements.filter((r) => !r.met).map((r) => r.label);

  // Verification is always hard-gated for high-liability categories
  const highLiability = ['LEGAL_MOLD', 'SAFETY_FIRE'].includes(category);
  const canSubmit = highLiability ? percentage === 100 : true;

  return { percentage, level, requirements, missingItems, canSubmit };
}
