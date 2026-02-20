/**
 * Shield strength computation — pure function validator.
 * No side effects, fully testable.
 */

import { getShieldConfig } from '@/constants/shieldConfig';
import type { GpsStatus, ShieldLevel, ShieldRequirement, ShieldState } from '@/types';

interface GpsInput {
  status: GpsStatus;
  accuracy: number | null;
}

export function computeShieldState(
  category: string,
  surveyData: Record<string, unknown>,
  photoCount: number,
  gps: GpsInput
): ShieldState {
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
