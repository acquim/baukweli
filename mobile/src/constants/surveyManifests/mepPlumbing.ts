/**
 * MEP Plumbing survey manifest
 */

import type { SurveyManifest } from '@/types';

export const mepPlumbingManifest: SurveyManifest = {
  category: 'MEP_PLUMBING',
  version: '1.1.0',
  sections: [
    {
      id: 'issue_type',
      title: 'Issue Classification',
      fields: [
        {
          id: 'plumbing_issue_type',
          type: 'select',
          label: 'Type of Plumbing Issue',
          required: true,
          options: [
            { value: 'leak', label: 'Water leak' },
            { value: 'blockage', label: 'Drain blockage' },
            { value: 'backflow', label: 'Backflow/sewage' },
            { value: 'pressure', label: 'Water pressure issue' },
            { value: 'fixture', label: 'Fixture malfunction' },
            { value: 'pipe_damage', label: 'Pipe damage' },
          ],
        },
        {
          id: 'severity',
          type: 'select',
          label: 'Severity',
          required: true,
          options: [
            { value: 'minor', label: 'Minor - dripping' },
            { value: 'moderate', label: 'Moderate - steady flow' },
            { value: 'major', label: 'Major - significant water' },
            { value: 'emergency', label: 'Emergency - flooding' },
          ],
        },
      ],
    },
    {
      id: 'water_meter_check',
      title: 'Water Meter Static Test',
      description: 'Check meter when all fixtures are off to detect hidden leaks',
      fields: [
        {
          id: 'meter_prep_instruction',
          type: 'instruction',
          label: 'Ensure ALL taps, fixtures, and appliances are closed before starting the meter test. This includes kitchen, bathroom, washing machine, and dishwasher connections.',
          required: false,
        },
        {
          id: 'taps_confirmed_closed',
          type: 'checkbox',
          label: 'All taps, fixtures, and appliances confirmed closed',
          required: true,
        },
        {
          id: 'meter_reading_before',
          type: 'meter_reading',
          label: 'Initial Meter Reading',
          required: true,
          unit: 'm³',
          condition: {
            field: 'taps_confirmed_closed',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'meter_photo_before',
          type: 'photo',
          label: 'Photo of Meter (Before Wait)',
          required: true,
          condition: {
            field: 'taps_confirmed_closed',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'wait_confirmed',
          type: 'checkbox',
          label: 'Waited 60 seconds with all water off',
          required: true,
          condition: {
            field: 'taps_confirmed_closed',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'meter_reading_after',
          type: 'number',
          label: 'Meter Reading After Wait',
          required: true,
          unit: 'm³',
          condition: {
            field: 'wait_confirmed',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'meter_photo_after',
          type: 'photo',
          label: 'Photo of Meter (After Wait)',
          required: true,
          condition: {
            field: 'wait_confirmed',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'dial_moved',
          type: 'select',
          label: 'Did the meter dial move?',
          required: true,
          options: [
            { value: 'no', label: 'No' },
            { value: 'yes', label: 'Yes (hidden leak suspected)' },
            { value: 'uncertain', label: 'Uncertain' },
          ],
          condition: {
            field: 'wait_confirmed',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'escalation_requested',
          type: 'checkbox',
          label: 'Request escalation to plumbing specialist',
          required: false,
          condition: {
            field: 'dial_moved',
            operator: 'eq',
            value: 'yes',
          },
        },
      ],
    },
    {
      id: 'visual_inspection',
      title: 'Visual Inspection',
      fields: [
        {
          id: 'leak_location',
          type: 'textarea',
          label: 'Leak Location Description',
          required: true,
          placeholder: 'Describe the exact location of the issue...',
        },
        {
          id: 'visible_water_damage',
          type: 'checkbox',
          label: 'Visible water damage present',
          required: false,
        },
        {
          id: 'damage_photos',
          type: 'photo',
          label: 'Photos of Issue',
          required: true,
        },
      ],
    },
    {
      id: 'affected_fixtures',
      title: 'Affected Fixtures',
      fields: [
        {
          id: 'toilet',
          type: 'checkbox',
          label: 'Toilet',
          required: false,
        },
        {
          id: 'sink',
          type: 'checkbox',
          label: 'Sink/Basin',
          required: false,
        },
        {
          id: 'bathtub_shower',
          type: 'checkbox',
          label: 'Bathtub/Shower',
          required: false,
        },
        {
          id: 'kitchen',
          type: 'checkbox',
          label: 'Kitchen fixtures',
          required: false,
        },
        {
          id: 'washing_machine',
          type: 'checkbox',
          label: 'Washing machine connection',
          required: false,
        },
      ],
    },
    {
      id: 'immediate_actions',
      title: 'Immediate Actions Taken',
      fields: [
        {
          id: 'water_shutoff',
          type: 'checkbox',
          label: 'Water supply shut off',
          required: false,
        },
        {
          id: 'area_contained',
          type: 'checkbox',
          label: 'Water damage area contained',
          required: false,
        },
        {
          id: 'actions_notes',
          type: 'textarea',
          label: 'Actions Taken',
          required: false,
          placeholder: 'Describe any immediate actions taken...',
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
      ],
    },
  ],
};
