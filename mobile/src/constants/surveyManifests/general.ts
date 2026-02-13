/**
 * General survey manifest for unknown categories
 */

import type { SurveyManifest } from '@/types';

export const generalManifest: SurveyManifest = {
  category: 'GENERAL',
  version: '1.0.0',
  sections: [
    {
      id: 'issue_description',
      title: 'Issue Description',
      fields: [
        {
          id: 'issue_summary',
          type: 'textarea',
          label: 'Describe the Issue',
          required: true,
          placeholder: 'Provide a detailed description of what you observed...',
        },
        {
          id: 'location',
          type: 'text',
          label: 'Exact Location',
          required: true,
          placeholder: 'Room, floor, area...',
        },
      ],
    },
    {
      id: 'severity',
      title: 'Issue Severity',
      fields: [
        {
          id: 'severity_level',
          type: 'select',
          label: 'Severity Level',
          required: true,
          options: [
            { value: 'low', label: 'Low - cosmetic/minor' },
            { value: 'medium', label: 'Medium - functional issue' },
            { value: 'high', label: 'High - urgent repair needed' },
            { value: 'critical', label: 'Critical - safety concern' },
          ],
        },
        {
          id: 'tenant_affected',
          type: 'checkbox',
          label: 'Affects tenant daily use',
          required: false,
        },
      ],
    },
    {
      id: 'documentation',
      title: 'Documentation',
      fields: [
        {
          id: 'photos',
          type: 'photo',
          label: 'Photos of Issue',
          required: true,
        },
        {
          id: 'measurements',
          type: 'text',
          label: 'Measurements (if applicable)',
          required: false,
          placeholder: 'Width x Height, etc.',
        },
      ],
    },
    {
      id: 'immediate_actions',
      title: 'Actions Taken',
      fields: [
        {
          id: 'temporary_fix',
          type: 'checkbox',
          label: 'Temporary fix applied',
          required: false,
        },
        {
          id: 'fix_description',
          type: 'textarea',
          label: 'Describe Actions Taken',
          required: false,
          placeholder: 'What was done during this inspection...',
          condition: {
            field: 'temporary_fix',
            operator: 'eq',
            value: true,
          },
        },
      ],
    },
    {
      id: 'follow_up',
      title: 'Follow-up Required',
      fields: [
        {
          id: 'specialist_required',
          type: 'checkbox',
          label: 'Specialist/contractor required',
          required: false,
        },
        {
          id: 'specialist_type',
          type: 'text',
          label: 'Type of Specialist Needed',
          required: false,
          placeholder: 'Plumber, electrician, etc.',
          condition: {
            field: 'specialist_required',
            operator: 'eq',
            value: true,
          },
        },
        {
          id: 'follow_up_urgency',
          type: 'select',
          label: 'Follow-up Urgency',
          required: false,
          options: [
            { value: 'routine', label: 'Routine - within 2 weeks' },
            { value: 'soon', label: 'Soon - within 1 week' },
            { value: 'urgent', label: 'Urgent - within 48 hours' },
            { value: 'emergency', label: 'Emergency - same day' },
          ],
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
