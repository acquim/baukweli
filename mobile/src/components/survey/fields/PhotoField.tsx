/**
 * Photo capture field component with optional pre-capture guide
 */

import { useState } from 'react';
import { View, Text, StyleSheet, TouchableOpacity, Image, Alert } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import type { SurveyField } from '@/types';
import { PhotoGuideModal } from './PhotoGuideModal';

interface PhotoFieldProps {
  field: SurveyField;
  onPhotoAdded: (photo: { uri: string; filename: string; type: string }) => void;
  onDataChange?: (fieldId: string, value: unknown) => void;
}

export function PhotoField({ field, onPhotoAdded, onDataChange }: PhotoFieldProps) {
  const [photos, setPhotos] = useState<string[]>([]);
  const [showGuide, setShowGuide] = useState(false);

  const requestPermissions = async () => {
    const { status: cameraStatus } = await ImagePicker.requestCameraPermissionsAsync();
    const { status: libraryStatus } = await ImagePicker.requestMediaLibraryPermissionsAsync();

    if (cameraStatus !== 'granted' || libraryStatus !== 'granted') {
      Alert.alert(
        'Permissions Required',
        'Camera and photo library access are needed to capture inspection photos.'
      );
      return false;
    }
    return true;
  };

  const launchCamera = async () => {
    const hasPermission = await requestPermissions();
    if (!hasPermission) return;

    const result = await ImagePicker.launchCameraAsync({
      mediaTypes: ImagePicker.MediaTypeOptions.Images,
      allowsEditing: false,
      quality: 0.8,
    });

    if (!result.canceled && result.assets[0]) {
      const asset = result.assets[0];
      const uri = asset.uri;
      const filename = `photo_${Date.now()}.jpg`;

      setPhotos((prev) => {
        const next = [...prev, uri];
        // Store count (not blob URIs) so backend metadata check sees photos were taken
        onDataChange?.(field.id, `${next.length} photo(s)`);
        return next;
      });
      onPhotoAdded({ uri, filename, type: asset.mimeType || 'image/jpeg' });
    }
  };

  const handleTakePhoto = async () => {
    if (field.photoGuide) {
      setShowGuide(true);
    } else {
      await launchCamera();
    }
  };

  const handleGuideConfirm = async () => {
    setShowGuide(false);
    await launchCamera();
  };

  const handlePickPhoto = async () => {
    const hasPermission = await requestPermissions();
    if (!hasPermission) return;

    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ImagePicker.MediaTypeOptions.Images,
      allowsEditing: false,
      quality: 0.8,
    });

    if (!result.canceled && result.assets[0]) {
      const asset = result.assets[0];
      const uri = asset.uri;
      const filename = uri.split('/').pop() || `photo_${Date.now()}.jpg`;

      setPhotos((prev) => {
        const next = [...prev, uri];
        onDataChange?.(field.id, `${next.length} photo(s)`);
        return next;
      });
      onPhotoAdded({ uri, filename, type: asset.mimeType || 'image/jpeg' });
    }
  };

  return (
    <View style={styles.container}>
      <Text style={styles.label}>
        {field.label}
        {field.required && <Text style={styles.required}> *</Text>}
      </Text>

      {/* Photo buttons */}
      <View style={styles.buttonsRow}>
        <TouchableOpacity style={styles.photoButton} onPress={handleTakePhoto}>
          <Text style={styles.photoButtonIcon}>📷</Text>
          <Text style={styles.photoButtonText}>Take Photo</Text>
        </TouchableOpacity>

        <TouchableOpacity style={styles.photoButton} onPress={handlePickPhoto}>
          <Text style={styles.photoButtonIcon}>🖼️</Text>
          <Text style={styles.photoButtonText}>Choose</Text>
        </TouchableOpacity>
      </View>

      {/* Photo preview grid */}
      {photos.length > 0 && (
        <View style={styles.photosGrid}>
          {photos.map((uri, index) => (
            <View key={index} style={styles.photoWrapper}>
              <Image source={{ uri }} style={styles.photoPreview} />
              <TouchableOpacity
                style={styles.removeButton}
                onPress={() => {
                  setPhotos((prev) => {
                    const next = prev.filter((_, i) => i !== index);
                    onDataChange?.(field.id, next.length > 0 ? `${next.length} photo(s)` : undefined);
                    return next;
                  });
                }}
              >
                <Text style={styles.removeButtonText}>×</Text>
              </TouchableOpacity>
            </View>
          ))}
        </View>
      )}

      {/* Photo Guide Modal */}
      {field.photoGuide && (
        <PhotoGuideModal
          visible={showGuide}
          photoGuide={field.photoGuide}
          onConfirm={handleGuideConfirm}
          onSkip={handleGuideConfirm}
        />
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginBottom: 16,
  },
  label: {
    color: '#8FA3B8',
    fontSize: 14,
    marginBottom: 12,
  },
  required: {
    color: '#FF3B30',
  },
  buttonsRow: {
    flexDirection: 'row',
    gap: 12,
  },
  photoButton: {
    flex: 1,
    backgroundColor: '#111B26',
    borderRadius: 10,
    padding: 16,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1A2B3C',
    borderStyle: 'dashed',
    minHeight: 64,
    justifyContent: 'center',
  },
  photoButtonIcon: {
    fontSize: 28,
    marginBottom: 4,
  },
  photoButtonText: {
    color: '#5A7A94',
    fontSize: 13,
  },
  photosGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginTop: 12,
  },
  photoWrapper: {
    position: 'relative',
  },
  photoPreview: {
    width: 80,
    height: 80,
    borderRadius: 8,
    backgroundColor: '#1A2B3C',
  },
  removeButton: {
    position: 'absolute',
    top: -8,
    right: -8,
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: '#FF3B30',
    justifyContent: 'center',
    alignItems: 'center',
  },
  removeButtonText: {
    color: '#E8EDF2',
    fontSize: 20,
    fontWeight: 'bold',
    lineHeight: 22,
  },
});
