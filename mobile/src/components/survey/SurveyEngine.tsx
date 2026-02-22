/**
 * Logic-gated survey engine that renders forms based on manifests
 */

import { View, Text, StyleSheet, TextInput, TouchableOpacity, Switch } from 'react-native';
import type { SurveyManifest, SurveySection, SurveyField } from '@/types';
import { PhotoField } from './fields/PhotoField';
import { MultiPointScan } from './fields/MultiPointScan';
import { InteractiveMoistureScan } from './fields/InteractiveMoistureScan';
import { MeterReading } from './fields/MeterReading';

interface SurveyEngineProps {
  manifest: SurveyManifest;
  data: Record<string, unknown>;
  onDataChange: (fieldId: string, value: unknown) => void;
  onPhotoAdded: (photo: { uri: string; filename: string; type: string }) => void;
}

export function SurveyEngine({
  manifest,
  data,
  onDataChange,
  onPhotoAdded,
}: SurveyEngineProps) {
  // Check if field condition is met
  const isFieldVisible = (field: SurveyField): boolean => {
    if (!field.condition) return true;

    const { field: condField, operator, value } = field.condition;
    const actualValue = data[condField];

    switch (operator) {
      case 'eq':
        return actualValue === value;
      case 'ne':
        return actualValue !== value;
      case 'gt':
        return typeof actualValue === 'number' && actualValue > (value as number);
      case 'lt':
        return typeof actualValue === 'number' && actualValue < (value as number);
      case 'in':
        return Array.isArray(value) && value.includes(actualValue);
      default:
        return true;
    }
  };

  const renderField = (field: SurveyField) => {
    if (!isFieldVisible(field)) return null;

    const value = data[field.id];

    switch (field.type) {
      case 'instruction':
        return (
          <View key={field.id} style={styles.instructionContainer}>
            <View style={styles.instructionIconRow}>
              <Text style={styles.instructionIcon}>ℹ️</Text>
              <Text style={styles.instructionLabel}>Instructions</Text>
            </View>
            <Text style={styles.instructionText}>{field.label}</Text>
          </View>
        );

      case 'text':
        return (
          <View key={field.id} style={styles.fieldContainer}>
            <Text style={styles.fieldLabel}>
              {field.label}
              {field.required && <Text style={styles.required}> *</Text>}
            </Text>
            <TextInput
              style={styles.textInput}
              value={(value as string) || ''}
              onChangeText={(text) => onDataChange(field.id, text)}
              placeholder={field.placeholder}
              placeholderTextColor="#3A5268"
            />
          </View>
        );

      case 'textarea':
        return (
          <View key={field.id} style={styles.fieldContainer}>
            <Text style={styles.fieldLabel}>
              {field.label}
              {field.required && <Text style={styles.required}> *</Text>}
            </Text>
            <TextInput
              style={[styles.textInput, styles.textArea]}
              value={(value as string) || ''}
              onChangeText={(text) => onDataChange(field.id, text)}
              placeholder={field.placeholder}
              placeholderTextColor="#3A5268"
              multiline
              numberOfLines={4}
            />
          </View>
        );

      case 'number':
        return (
          <View key={field.id} style={styles.fieldContainer}>
            <Text style={styles.fieldLabel}>
              {field.label}
              {field.required && <Text style={styles.required}> *</Text>}
              {field.unit && <Text style={styles.unit}> ({field.unit})</Text>}
            </Text>
            <TextInput
              style={styles.textInput}
              value={value !== undefined ? String(value) : ''}
              onChangeText={(text) => {
                const num = parseFloat(text);
                onDataChange(field.id, isNaN(num) ? undefined : num);
              }}
              keyboardType="numeric"
              placeholder={field.placeholder}
              placeholderTextColor="#3A5268"
            />
          </View>
        );

      case 'select':
        return (
          <View key={field.id} style={styles.fieldContainer}>
            <Text style={styles.fieldLabel}>
              {field.label}
              {field.required && <Text style={styles.required}> *</Text>}
            </Text>
            <View style={styles.selectContainer}>
              {field.options?.map((option) => (
                <TouchableOpacity
                  key={option.value}
                  style={[
                    styles.selectOption,
                    value === option.value && styles.selectOptionSelected,
                  ]}
                  onPress={() => onDataChange(field.id, option.value)}
                >
                  <Text
                    style={[
                      styles.selectOptionText,
                      value === option.value && styles.selectOptionTextSelected,
                    ]}
                  >
                    {option.label}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </View>
        );

      case 'checkbox':
        return (
          <View key={field.id} style={styles.fieldContainer}>
            <TouchableOpacity
              style={styles.checkboxContainer}
              onPress={() => onDataChange(field.id, !value)}
              activeOpacity={0.7}
            >
              <Switch
                value={!!value}
                onValueChange={(checked) => onDataChange(field.id, checked)}
                trackColor={{ false: '#1A2B3C', true: '#00F2FF' }}
                thumbColor={value ? '#E8EDF2' : '#5A7A94'}
              />
              <Text style={styles.checkboxLabel}>{field.label}</Text>
            </TouchableOpacity>
          </View>
        );

      case 'photo':
        return (
          <PhotoField
            key={field.id}
            field={field}
            onPhotoAdded={onPhotoAdded}
            onDataChange={onDataChange}
          />
        );

      case 'multipoint_scan':
        if (field.interactive) {
          return (
            <InteractiveMoistureScan
              key={field.id}
              field={field}
              value={(value as Record<string, number>) || {}}
              onChange={(scanData) => onDataChange(field.id, scanData)}
            />
          );
        }
        return (
          <MultiPointScan
            key={field.id}
            field={field}
            value={(value as Record<string, number>) || {}}
            onChange={(scanData) => onDataChange(field.id, scanData)}
          />
        );

      case 'meter_reading':
        return (
          <MeterReading
            key={field.id}
            field={field}
            value={(value as { reading: number; photo?: string }) || {}}
            onChange={(meterData) => onDataChange(field.id, meterData)}
            onPhotoAdded={onPhotoAdded}
          />
        );

      default:
        return null;
    }
  };

  const renderSection = (section: SurveySection) => {
    const visibleFields = section.fields.filter(isFieldVisible);
    if (visibleFields.length === 0) return null;

    return (
      <View key={section.id} style={styles.section}>
        <Text style={styles.sectionTitle}>{section.title}</Text>
        {section.description && (
          <Text style={styles.sectionDescription}>{section.description}</Text>
        )}
        {section.fields.map(renderField)}
      </View>
    );
  };

  return (
    <View style={styles.container}>
      {manifest.sections.map(renderSection)}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  section: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  sectionTitle: {
    color: '#E8EDF2',
    fontSize: 18,
    fontWeight: 'bold',
    marginBottom: 4,
  },
  sectionDescription: {
    color: '#5A7A94',
    fontSize: 13,
    marginBottom: 16,
  },
  fieldContainer: {
    marginBottom: 16,
  },
  fieldLabel: {
    color: '#8FA3B8',
    fontSize: 14,
    marginBottom: 8,
  },
  required: {
    color: '#FF3B30',
  },
  unit: {
    color: '#3A5268',
    fontSize: 12,
  },
  textInput: {
    backgroundColor: '#111B26',
    borderRadius: 8,
    padding: 12,
    color: '#E8EDF2',
    fontSize: 16,
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  textArea: {
    minHeight: 100,
    textAlignVertical: 'top',
  },
  selectContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  selectOption: {
    backgroundColor: '#111B26',
    paddingHorizontal: 16,
    paddingVertical: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#1A2B3C',
    minHeight: 48,
    justifyContent: 'center',
  },
  selectOptionSelected: {
    backgroundColor: '#00F2FF',
    borderColor: '#00F2FF',
  },
  selectOptionText: {
    color: '#8FA3B8',
    fontSize: 14,
  },
  selectOptionTextSelected: {
    color: '#E8EDF2',
    fontWeight: '600',
  },
  checkboxContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 48,
  },
  checkboxLabel: {
    color: '#E8EDF2',
    fontSize: 16,
    marginLeft: 12,
    flex: 1,
  },
  instructionContainer: {
    backgroundColor: 'rgba(0, 242, 255, 0.1)',
    borderRadius: 10,
    padding: 14,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: 'rgba(0, 242, 255, 0.3)',
  },
  instructionIconRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
  },
  instructionIcon: {
    fontSize: 18,
    marginRight: 8,
  },
  instructionLabel: {
    color: '#00F2FF',
    fontSize: 14,
    fontWeight: '600',
  },
  instructionText: {
    color: '#B8C8D8',
    fontSize: 14,
    lineHeight: 20,
  },
});
