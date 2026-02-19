/**
 * MEP Electric survey manifest
 */

import type { SurveyManifest } from '@/types';

export const mepElectricManifest: SurveyManifest = {
  category: 'MEP_ELECTRIC',
  version: '1.0.0',
  sections: [
    {
      id: 'issue_type',
      title: 'Electrical Issue',
      fields: [
        {
          id: 'electrical_issue_type',
          type: 'select',
          label: 'Type of Electrical Issue',
          required: true,
          options: [
            { value: 'power_outage', label: 'Power outage (partial/full)' },
            { value: 'outlet', label: 'Non-working outlet' },
            { value: 'switch', label: 'Non-working switch' },
            { value: 'lighting', label: 'Lighting issue' },
            { value: 'flickering', label: 'Flickering lights' },
            { value: 'breaker', label: 'Tripped breaker/fuse' },
            { value: 'sparking', label: 'Sparking/burning smell' },
          ],
        },
        {
          id: 'safety_concern',
          type: 'checkbox',
          label: 'Safety concern identified',
          required: true,
        },
      ],
    },
    {
      id: 'breaker_panel',
      title: 'Breaker Panel Check',
      fields: [
        {
          id: 'panel_accessible',
          type: 'checkbox',
          label: 'Breaker panel accessible',
          required: true,
        },
        {
          id: 'tripped_breaker_found',
          type: 'checkbox',
          label: 'Tripped breaker found',
          required: false,
          condition: {
            field: 'panel_accessible',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'breaker_reset',
          type: 'checkbox',
          label: 'Breaker reset successfully',
          required: false,
          condition: {
            field: 'tripped_breaker_found',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'breaker_trips_again',
          type: 'checkbox',
          label: 'Breaker trips again after reset',
          required: false,
          condition: {
            field: 'breaker_reset',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'panel_photos',
          type: 'photo',
          label: 'Breaker Panel Photos',
          required: false,
        },
      ],
    },
    {
      id: 'outlet_switch_check',
      title: 'Outlet/Switch Inspection',
      fields: [
        {
          id: 'outlet_tested',
          type: 'checkbox',
          label: 'Outlet tested with tester',
          required: false,
        },
        {
          id: 'wiring_issue',
          type: 'select',
          label: 'Wiring Issue Detected',
          required: false,
          options: [
            { value: 'none', label: 'No issues detected' },
            { value: 'loose', label: 'Loose connections' },
            { value: 'damaged', label: 'Damaged wiring visible' },
            { value: 'incorrect', label: 'Incorrect wiring' },
            { value: 'unknown', label: 'Unable to determine' },
          ],
        },
        {
          id: 'burn_marks',
          type: 'checkbox',
          label: 'Burn marks or discoloration visible',
          required: false,
        },
        {
          id: 'issue_photos',
          type: 'photo',
          label: 'Issue Photos',
          required: true,
        },
      ],
    },
    {
      id: 'lighting_check',
      title: 'Lighting Check',
      description: 'For lighting-related issues',
      fields: [
        {
          id: 'bulb_checked',
          type: 'checkbox',
          label: 'Light bulb checked/replaced',
          required: false,
        },
        {
          id: 'fixture_issue',
          type: 'checkbox',
          label: 'Fixture issue suspected',
          required: false,
        },
        {
          id: 'dimmer_issue',
          type: 'checkbox',
          label: 'Dimmer switch issue',
          required: false,
        },
      ],
    },
    {
      id: 'safety_actions',
      title: 'Safety Actions',
      fields: [
        {
          id: 'power_isolated',
          type: 'checkbox',
          label: 'Power isolated to affected circuit',
          required: false,
        },
        {
          id: 'tenant_warned',
          type: 'checkbox',
          label: 'Tenant warned not to use affected outlet/switch',
          required: false,
        },
        {
          id: 'electrician_required',
          type: 'checkbox',
          label: 'Licensed electrician required',
          required: true,
        },
      ],
    },
    {
      id: 'notes',
      title: 'Inspector Notes',
      fields: [
        {
          id: 'notes',
          type: 'textarea',
          label: 'Additional Notes',
          required: false,
          placeholder: 'Any other observations or recommendations...',
        },
        {
          id: 'urgent',
          type: 'checkbox',
          label: 'URGENT: Immediate electrician needed',
          required: false,
        },
      ],
    },
  ],
};
