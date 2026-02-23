/**
 * LEGAL_MOLD verification survey manifest — post-fix inspection form.
 * Used when inspection_type === 'verification' for LEGAL_MOLD tickets.
 */

import type { SurveyManifest } from '@/types';

export const legalMoldVerificationManifest: SurveyManifest = {
  id: 'legal_mold_verification',
  version: '1.0.0',
  category: 'LEGAL_MOLD',
  title: 'Post-Fix Verification: Mold Remediation',
  sections: [
    {
      id: 'pre_fix_reference',
      title: 'Pre-Fix Baseline (Reference)',
      fields: [
        {
          id: 'baseline_info',
          type: 'instruction',
          label: 'Baseline Reference',
          description:
            'Review the pre-fix moisture readings and photos captured during the initial inspection. Compare these with your current findings below.',
          required: false,
        },
      ],
    },
    {
      id: 'post_fix_moisture',
      title: 'Post-Fix Moisture Scan',
      fields: [
        {
          id: 'post_fix_instruction',
          type: 'instruction',
          label: 'Post-Fix Moisture Check',
          description:
            'Scan the same zones as the baseline inspection. All readings must be below 15% for verification to pass.',
          required: false,
        },
        {
          id: 'readings',
          type: 'multipoint_scan',
          label: 'Post-Fix Moisture Readings',
          required: true,
          interactive: true,
          points: [
            { id: 'window_area', label: 'Window area', zone: 'wall' },
            { id: 'ceiling_corner', label: 'Ceiling corner junction', zone: 'ceiling' },
            { id: 'floor_baseboard', label: 'Floor / baseboard junction', zone: 'floor' },
          ],
        },
      ],
    },
    {
      id: 'post_fix_photos',
      title: 'Post-Fix Visual Evidence',
      fields: [
        {
          id: 'treated_area_photos',
          type: 'photo',
          label: 'Treated Area Photos',
          description: 'Capture at least 2 photos of the remediated area. Include close-ups of previously affected zones.',
          required: true,
          minCount: 2,
          photoGuide: {
            type: 'wall_surface',
            instructions: [
              'Photograph from 30-50cm distance',
              'Include the full remediated area',
              'Capture any remaining discoloration',
              'Use flash if needed',
            ],
          },
        },
      ],
    },
    {
      id: 'tenant_signoff',
      title: 'Tenant Sign-Off',
      fields: [
        {
          id: 'tenant_present',
          type: 'checkbox',
          label: 'Tenant present during verification',
          required: false,
        },
        {
          id: 'tenant_statement',
          type: 'textarea',
          label: 'Tenant Statement',
          description: 'Record the tenant\'s assessment of the repair quality.',
          required: true,
          condition: { field: 'tenant_present', operator: 'eq', value: true },
        },
        {
          id: 'tenant_confirms_satisfactory',
          type: 'checkbox',
          label: 'Tenant confirms repair is satisfactory',
          required: true,
          condition: { field: 'tenant_present', operator: 'eq', value: true },
        },
      ],
    },
    {
      id: 'ghost_awareness',
      title: 'Recurrence Check',
      fields: [
        {
          id: 'ghost_note',
          type: 'instruction',
          label: 'Recurrence Warning',
          description:
            'This unit has a history of recurring mold issues. Please verify that the root cause (e.g., ventilation, insulation, plumbing) has been addressed.',
          required: false,
        },
        {
          id: 'source_fully_dry',
          type: 'checkbox',
          label: 'Confirm: source of previous moisture is fully dry',
          required: true,
        },
        {
          id: 'root_cause_addressed',
          type: 'select',
          label: 'Root cause addressed?',
          required: true,
          options: [
            { value: 'yes', label: 'Yes - root cause identified and fixed' },
            { value: 'partial', label: 'Partially - treatment applied but root cause unclear' },
            { value: 'no', label: 'No - surface treatment only' },
          ],
        },
      ],
    },
    {
      id: 'inspector_notes',
      title: 'Inspector Notes',
      fields: [
        {
          id: 'notes',
          type: 'textarea',
          label: 'Additional Observations',
          description: 'Note any concerns about repair quality or potential for recurrence.',
          required: false,
        },
      ],
    },
  ],
};
