/**
 * Legal Mold survey manifest
 */

import type { SurveyManifest } from '@/types';

export const legalMoldManifest: SurveyManifest = {
  category: 'LEGAL_MOLD',
  version: '1.0.0',
  sections: [
    {
      id: 'moisture_scan',
      title: 'Moisture Scan',
      description: 'Take 3-point moisture readings around the affected area',
      fields: [
        {
          id: 'readings',
          type: 'multipoint_scan',
          label: 'Moisture Readings',
          required: true,
          mandatory: true,
          interactive: true,
          scanPoints: [
            { id: 'p1', label: 'Window area', unit: '%' },
            { id: 'p2', label: 'Ceiling corner', unit: '%' },
            { id: 'p3', label: 'Floor/baseboard', unit: '%' },
          ],
        },
      ],
    },
    {
      id: 'visual_inspection',
      title: 'Visual Inspection',
      description: 'Document the visible mold growth',
      fields: [
        {
          id: 'mold_extent',
          type: 'select',
          label: 'Extent of Visible Mold',
          required: true,
          options: [
            { value: 'spot', label: 'Small spot (<10cm²)' },
            { value: 'patch', label: 'Patch (10-50cm²)' },
            { value: 'area', label: 'Large area (50-100cm²)' },
            { value: 'extensive', label: 'Extensive (>100cm²)' },
          ],
        },
        {
          id: 'mold_color',
          type: 'select',
          label: 'Mold Color',
          required: true,
          options: [
            { value: 'black', label: 'Black' },
            { value: 'green', label: 'Green' },
            { value: 'white', label: 'White/Gray' },
            { value: 'brown', label: 'Brown' },
            { value: 'mixed', label: 'Mixed colors' },
          ],
        },
        {
          id: 'mold_photos',
          type: 'photo',
          label: 'Photos of Mold Growth',
          required: true,
          photoGuide: {
            title: 'Mold Photo Guide',
            instructions: [
              'Position camera 30-50cm from the affected wall surface',
              'Include the corner junction where two walls meet if visible',
              'Ensure the entire mold patch is in frame with some surrounding context',
              'Use flash if lighting is poor — avoid shadows on the mold area',
            ],
            overlayType: 'wall_surface',
          },
        },
      ],
    },
    {
      id: 'window_check',
      title: 'Window Seal Check',
      description: 'Inspect window seals and ventilation',
      fields: [
        {
          id: 'window_seal_condition',
          type: 'select',
          label: 'Window Seal Condition',
          required: true,
          options: [
            { value: 'good', label: 'Good condition' },
            { value: 'worn', label: 'Worn but functional' },
            { value: 'damaged', label: 'Damaged/gaps present' },
            { value: 'missing', label: 'Missing seals' },
          ],
        },
        {
          id: 'window_seal_photos',
          type: 'photo',
          label: 'Window Seal Photos',
          required: true,
          photoGuide: {
            title: 'Window Seal Photo Guide',
            instructions: [
              'Focus on the seal between window frame and wall',
              'Capture any gaps, cracks, or discoloration at the thermal bridge point',
              'Include a close-up of the worst section of seal damage',
              'Photograph from the interior side of the window',
            ],
            overlayType: 'thermal_bridge',
          },
        },
        {
          id: 'ventilation_present',
          type: 'checkbox',
          label: 'Ventilation openings present',
          required: false,
        },
      ],
    },
    {
      id: 'tenant_interview',
      title: 'Tenant Interview',
      description: 'Record tenant statements',
      fields: [
        {
          id: 'tenant_present',
          type: 'checkbox',
          label: 'Tenant was present during inspection',
          required: true,
        },
        {
          id: 'ventilation_habits',
          type: 'select',
          label: 'Reported Ventilation Habits',
          required: false,
          condition: {
            field: 'tenant_present',
            operator: 'eq',
            value: true,
          },
          options: [
            { value: 'regular', label: 'Regular ventilation (3+ times/day)' },
            { value: 'occasional', label: 'Occasional (1-2 times/day)' },
            { value: 'rare', label: 'Rarely' },
            { value: 'never', label: 'Never/windows always closed' },
          ],
        },
        {
          id: 'health_complaints',
          type: 'checkbox',
          label: 'Tenant reports health issues',
          required: false,
          condition: {
            field: 'tenant_present',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'tenant_statement',
          type: 'textarea',
          label: 'Tenant Statement',
          required: false,
          placeholder: 'Record any relevant statements from the tenant...',
          condition: {
            field: 'tenant_present',
            operator: 'eq',
            value: true,
          },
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
          label: 'Additional Observations',
          required: false,
          placeholder: 'Any other relevant observations...',
        },
      ],
    },
  ],
};
