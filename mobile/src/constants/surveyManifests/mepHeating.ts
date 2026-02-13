/**
 * MEP Heating survey manifest
 */

import type { SurveyManifest } from '@/types';

export const mepHeatingManifest: SurveyManifest = {
  category: 'MEP_HEATING',
  version: '1.0.0',
  sections: [
    {
      id: 'issue_type',
      title: 'Heating Issue',
      fields: [
        {
          id: 'heating_issue_type',
          type: 'select',
          label: 'Type of Heating Issue',
          required: true,
          options: [
            { value: 'no_heat', label: 'No heat / cold radiators' },
            { value: 'insufficient', label: 'Insufficient heating' },
            { value: 'noise', label: 'Unusual noise (gurgling, banging)' },
            { value: 'leak', label: 'Radiator/pipe leak' },
            { value: 'thermostat', label: 'Thermostat malfunction' },
            { value: 'hot_water', label: 'No hot water' },
          ],
        },
        {
          id: 'affected_rooms',
          type: 'textarea',
          label: 'Affected Rooms/Areas',
          required: true,
          placeholder: 'List the affected rooms...',
        },
      ],
    },
    {
      id: 'radiator_check',
      title: 'Radiator Inspection',
      fields: [
        {
          id: 'radiator_cold_spots',
          type: 'checkbox',
          label: 'Cold spots on radiator (needs bleeding)',
          required: false,
        },
        {
          id: 'radiator_top_cold',
          type: 'checkbox',
          label: 'Top of radiator cold (air trapped)',
          required: false,
        },
        {
          id: 'radiator_bottom_cold',
          type: 'checkbox',
          label: 'Bottom of radiator cold (sludge buildup)',
          required: false,
        },
        {
          id: 'bled_radiator',
          type: 'checkbox',
          label: 'Radiator bled during inspection',
          required: false,
        },
        {
          id: 'radiator_photos',
          type: 'photo',
          label: 'Radiator Photos',
          required: true,
        },
      ],
    },
    {
      id: 'thermostat_check',
      title: 'Thermostat Check',
      fields: [
        {
          id: 'thermostat_setting',
          type: 'number',
          label: 'Current Thermostat Setting',
          required: true,
          unit: '°C',
        },
        {
          id: 'actual_room_temp',
          type: 'number',
          label: 'Actual Room Temperature',
          required: true,
          unit: '°C',
        },
        {
          id: 'thermostat_responsive',
          type: 'checkbox',
          label: 'Thermostat responds to adjustment',
          required: true,
        },
        {
          id: 'thermostat_battery',
          type: 'checkbox',
          label: 'Thermostat battery replaced (if applicable)',
          required: false,
        },
      ],
    },
    {
      id: 'boiler_check',
      title: 'Boiler/Heating System',
      fields: [
        {
          id: 'boiler_accessible',
          type: 'checkbox',
          label: 'Boiler/heating unit accessible',
          required: true,
        },
        {
          id: 'boiler_running',
          type: 'checkbox',
          label: 'Boiler is running',
          required: false,
          condition: {
            field: 'boiler_accessible',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'boiler_pressure',
          type: 'number',
          label: 'Boiler Pressure Reading',
          required: false,
          unit: 'bar',
          condition: {
            field: 'boiler_accessible',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'boiler_error_code',
          type: 'text',
          label: 'Error Code Displayed',
          required: false,
          placeholder: 'Enter error code if shown...',
          condition: {
            field: 'boiler_accessible',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'boiler_photos',
          type: 'photo',
          label: 'Boiler/Display Photos',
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
      ],
    },
  ],
};
