/**
 * Safety Fire survey manifest
 */

import type { SurveyManifest } from '@/types';

export const safetyFireManifest: SurveyManifest = {
  category: 'SAFETY_FIRE',
  version: '1.0.0',
  sections: [
    {
      id: 'smoke_detectors',
      title: 'Smoke Detector Check',
      description: 'Verify all smoke detectors are functional',
      fields: [
        {
          id: 'detector_count',
          type: 'number',
          label: 'Number of Smoke Detectors',
          required: true,
        },
        {
          id: 'all_functional',
          type: 'checkbox',
          label: 'All detectors tested and functional',
          required: true,
        },
        {
          id: 'non_functional_count',
          type: 'number',
          label: 'Number of Non-Functional Detectors',
          required: false,
          condition: {
            field: 'all_functional',
            operator: 'eq',
            value: false,
          },
        },
        {
          id: 'batteries_checked',
          type: 'checkbox',
          label: 'Batteries checked/replaced',
          required: false,
        },
        {
          id: 'detector_photos',
          type: 'photo',
          label: 'Detector Photos',
          required: true,
        },
      ],
    },
    {
      id: 'exit_paths',
      title: 'Exit Path Inspection',
      description: 'Verify emergency exit paths are clear',
      fields: [
        {
          id: 'exit_paths_clear',
          type: 'checkbox',
          label: 'All exit paths are clear and unobstructed',
          required: true,
        },
        {
          id: 'obstruction_description',
          type: 'textarea',
          label: 'Obstruction Details',
          required: true,
          placeholder: 'Describe any obstructions found...',
          condition: {
            field: 'exit_paths_clear',
            operator: 'eq',
            value: false,
          },
        },
        {
          id: 'exit_signs_visible',
          type: 'checkbox',
          label: 'Exit signs visible and illuminated',
          required: true,
        },
        {
          id: 'exit_photos',
          type: 'photo',
          label: 'Exit Path Photos',
          required: true,
        },
      ],
    },
    {
      id: 'fire_doors',
      title: 'Fire Door Inspection',
      description: 'Check fire doors and emergency equipment',
      fields: [
        {
          id: 'fire_doors_functional',
          type: 'checkbox',
          label: 'Fire doors close properly',
          required: true,
        },
        {
          id: 'fire_door_issues',
          type: 'textarea',
          label: 'Fire Door Issues',
          required: false,
          placeholder: 'Describe any issues with fire doors...',
          condition: {
            field: 'fire_doors_functional',
            operator: 'eq',
            value: false,
          },
        },
        {
          id: 'fire_extinguisher_present',
          type: 'checkbox',
          label: 'Fire extinguisher present',
          required: true,
        },
        {
          id: 'extinguisher_in_date',
          type: 'checkbox',
          label: 'Fire extinguisher within service date',
          required: false,
          condition: {
            field: 'fire_extinguisher_present',
            operator: 'eq',
            value: true,
          },
        },
      ],
    },
    {
      id: 'emergency_lighting',
      title: 'Emergency Lighting',
      fields: [
        {
          id: 'emergency_lights_functional',
          type: 'checkbox',
          label: 'Emergency lighting functional',
          required: true,
        },
        {
          id: 'emergency_light_photos',
          type: 'photo',
          label: 'Emergency Lighting Photos',
          required: false,
        },
      ],
    },
    {
      id: 'hazards',
      title: 'Fire Hazards Identified',
      fields: [
        {
          id: 'electrical_hazards',
          type: 'checkbox',
          label: 'Electrical hazards present',
          required: false,
        },
        {
          id: 'flammable_materials',
          type: 'checkbox',
          label: 'Improper storage of flammable materials',
          required: false,
        },
        {
          id: 'hazard_details',
          type: 'textarea',
          label: 'Hazard Details',
          required: false,
          placeholder: 'Describe any fire hazards identified...',
        },
        {
          id: 'hazard_photos',
          type: 'photo',
          label: 'Hazard Photos',
          required: false,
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
          id: 'immediate_action_required',
          type: 'checkbox',
          label: 'IMMEDIATE ACTION REQUIRED',
          required: false,
        },
      ],
    },
  ],
};
