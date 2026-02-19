/**
 * Meter reading field with photo capture
 */

import { useState } from 'react';
import { View, Text, StyleSheet, TextInput, TouchableOpacity, Image } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import type { SurveyField } from '@/types';

interface MeterReadingProps {
  field: SurveyField;
  value: { reading?: number; photo?: string };
  onChange: (data: { reading?: number; photo?: string }) => void;
  onPhotoAdded: (photo: { uri: string; filename: string; type: string }) => void;
}

export function MeterReading({ field, value, onChange, onPhotoAdded }: MeterReadingProps) {
  const [photoUri, setPhotoUri] = useState<string | null>(value.photo || null);

  const handleReadingChange = (text: string) => {
    const num = parseFloat(text);
    onChange({
      ...value,
      reading: isNaN(num) ? undefined : num,
    });
  };

  const handleTakePhoto = async () => {
    const { status } = await ImagePicker.requestCameraPermissionsAsync();
    if (status !== 'granted') return;

    const result = await ImagePicker.launchCameraAsync({
      mediaTypes: ImagePicker.MediaTypeOptions.Images,
      quality: 0.8,
    });

    if (!result.canceled && result.assets[0]) {
      const uri = result.assets[0].uri;
      const filename = `meter_${Date.now()}.jpg`;

      setPhotoUri(uri);
      onChange({ ...value, photo: uri });
      onPhotoAdded({ uri, filename, type: result.assets[0].mimeType || 'image/jpeg' });
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>
        {field.label}
        {field.required && <Text style={styles.required}> *</Text>}
      </Text>

      <View style={styles.content}>
        {/* Reading input */}
        <View style={styles.readingSection}>
          <Text style={styles.sectionLabel}>Current Reading</Text>
          <View style={styles.readingRow}>
            <TextInput
              style={styles.readingInput}
              value={value.reading !== undefined ? String(value.reading) : ''}
              onChangeText={handleReadingChange}
              keyboardType="numeric"
              placeholder="0.000"
              placeholderTextColor="#666"
            />
            <Text style={styles.unit}>{field.unit || 'm³'}</Text>
          </View>
        </View>

        {/* Photo section */}
        <View style={styles.photoSection}>
          <Text style={styles.sectionLabel}>Meter Photo</Text>
          {photoUri ? (
            <View style={styles.photoPreviewContainer}>
              <Image source={{ uri: photoUri }} style={styles.photoPreview} />
              <TouchableOpacity
                style={styles.retakeButton}
                onPress={handleTakePhoto}
              >
                <Text style={styles.retakeButtonText}>📷 Retake</Text>
              </TouchableOpacity>
            </View>
          ) : (
            <TouchableOpacity style={styles.photoButton} onPress={handleTakePhoto}>
              <Text style={styles.photoButtonIcon}>📷</Text>
              <Text style={styles.photoButtonText}>Capture Meter Display</Text>
            </TouchableOpacity>
          )}
        </View>
      </View>

      {/* Instructions */}
      <View style={styles.instructions}>
        <Text style={styles.instructionsTitle}>📋 Instructions:</Text>
        <Text style={styles.instructionsText}>
          1. Locate the water meter{'\n'}
          2. Record the current reading{'\n'}
          3. Take a clear photo of the display
        </Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginBottom: 16,
  },
  label: {
    color: '#aaa',
    fontSize: 14,
    marginBottom: 12,
  },
  required: {
    color: '#ff4444',
  },
  content: {
    backgroundColor: '#1a1a2e',
    borderRadius: 10,
    padding: 16,
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  readingSection: {
    marginBottom: 16,
  },
  sectionLabel: {
    color: '#888',
    fontSize: 12,
    marginBottom: 8,
  },
  readingRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  readingInput: {
    flex: 1,
    backgroundColor: '#0f0f1e',
    borderRadius: 8,
    padding: 14,
    color: '#fff',
    fontSize: 24,
    fontWeight: 'bold',
    textAlign: 'center',
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  unit: {
    color: '#888',
    fontSize: 16,
    marginLeft: 12,
  },
  photoSection: {},
  photoButton: {
    backgroundColor: '#0f0f1e',
    borderRadius: 10,
    padding: 24,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#2a2a4e',
    borderStyle: 'dashed',
  },
  photoButtonIcon: {
    fontSize: 36,
    marginBottom: 8,
  },
  photoButtonText: {
    color: '#888',
    fontSize: 14,
  },
  photoPreviewContainer: {
    alignItems: 'center',
  },
  photoPreview: {
    width: '100%',
    height: 150,
    borderRadius: 8,
    backgroundColor: '#2a2a4e',
    marginBottom: 8,
  },
  retakeButton: {
    backgroundColor: '#2a2a4e',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 6,
  },
  retakeButtonText: {
    color: '#fff',
    fontSize: 13,
  },
  instructions: {
    marginTop: 12,
    backgroundColor: 'rgba(79, 140, 255, 0.1)',
    borderRadius: 8,
    padding: 12,
  },
  instructionsTitle: {
    color: '#4f8cff',
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 4,
  },
  instructionsText: {
    color: '#888',
    fontSize: 12,
    lineHeight: 18,
  },
});
