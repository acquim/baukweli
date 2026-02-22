/**
 * Inspection survey screen - logic-gated form based on ticket category
 */

import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  Alert,
  Platform,
  ActivityIndicator,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import * as Location from 'expo-location';
import { apiClient } from '@/services/api/client';
import { database } from '@/services/database/schema';
import { useAppStore } from '@/store';
import { SurveyEngine } from '@/components/survey/SurveyEngine';
import { getSurveyManifest } from '@/constants/surveyManifests';
import { GpsIndicator } from '@/components/inspection/GpsIndicator';
import { ShieldStrengthMeter } from '@/components/inspection/ShieldStrengthMeter';
import { computeShieldState } from '@/utils/inspection';
import type { GpsStatus, SurveyManifest } from '@/types';

export default function InspectionScreen() {
  const { ticketId, origin } = useLocalSearchParams<{ ticketId: string; origin?: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { inspectorId, isOnline } = useAppStore();

  const [surveyData, setSurveyData] = useState<Record<string, unknown>>({});
  const [photos, setPhotos] = useState<{ uri: string; filename: string; type: string }[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [gpsStatus, setGpsStatus] = useState<GpsStatus>('acquiring');
  const [geoLocation, setGeoLocation] = useState<{
    latitude: number;
    longitude: number;
    accuracy: number | null;
  } | null>(null);

  // Request location permission and capture GPS on mount
  useEffect(() => {
    (async () => {
      try {
        const { status } = await Location.requestForegroundPermissionsAsync();
        if (status !== 'granted') {
          setGpsStatus('unavailable');
          return;
        }
        const loc = await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.High,
        });
        setGeoLocation({
          latitude: loc.coords.latitude,
          longitude: loc.coords.longitude,
          accuracy: loc.coords.accuracy,
        });
        setGpsStatus('locked');
      } catch {
        setGpsStatus('unavailable');
      }
    })();
  }, []);

  // Fetch ticket to get category
  const { data: ticket, isLoading: loadingTicket } = useQuery({
    queryKey: ['ticket', ticketId],
    queryFn: () => apiClient.getTicket(ticketId!),
    enabled: !!ticketId,
  });

  // Get survey manifest for this category
  const manifest: SurveyManifest | null = ticket
    ? getSurveyManifest(ticket.category)
    : null;

  // Compute shield state reactively
  const shieldState = useMemo(() => {
    if (!ticket) return null;
    return computeShieldState(
      ticket.category,
      surveyData,
      photos.length,
      { status: gpsStatus, accuracy: geoLocation?.accuracy ?? null }
    );
  }, [ticket, surveyData, photos.length, gpsStatus, geoLocation?.accuracy]);

  const handleDataChange = useCallback((fieldId: string, value: unknown) => {
    setSurveyData((prev) => ({ ...prev, [fieldId]: value }));
  }, []);

  const handlePhotoAdded = useCallback(
    (photo: { uri: string; filename: string; type: string }) => {
      setPhotos((prev) => [...prev, photo]);
    },
    []
  );

  // Check if a survey field's condition is met (mirrors SurveyEngine logic)
  const isFieldVisible = useCallback((field: { condition?: { field: string; operator: string; value: unknown } }) => {
    if (!field.condition) return true;
    const { field: condField, operator, value } = field.condition;
    const actual = surveyData[condField];
    switch (operator) {
      case 'eq': return actual === value;
      case 'ne': return actual !== value;
      case 'gt': return typeof actual === 'number' && actual > (value as number);
      case 'lt': return typeof actual === 'number' && actual < (value as number);
      case 'in': return Array.isArray(value) && value.includes(actual);
      default: return true;
    }
  }, [surveyData]);

  const showError = useCallback((title: string, msg: string) => {
    setValidationError(msg);
    if (Platform.OS !== 'web') {
      Alert.alert(title, msg);
    }
  }, []);

  const handleSubmit = useCallback(async () => {
    if (!ticket) return;
    setValidationError(null);

    // Shield-based validation for hard-gated categories
    if (shieldState && !shieldState.canSubmit) {
      showError(
        'Shield Incomplete',
        `Complete all shield requirements: ${shieldState.missingItems.join(', ')}`
      );
      return;
    }

    // Validate required fields — only visible ones, and check photos state for photo fields
    if (manifest) {
      const missingRequired = manifest.sections
        .flatMap((s) => s.fields)
        .filter((f) => {
          if (!f.required) return false;
          if (!isFieldVisible(f)) return false;
          if (f.type === 'photo') return photos.length === 0;
          return !surveyData[f.id];
        });

      if (missingRequired.length > 0) {
        showError(
          'Missing Required Fields',
          `Please fill in: ${missingRequired.map((f) => f.label).join(', ')}`
        );
        return;
      }
    }

    setIsSubmitting(true);

    try {
      // If online, submit directly via API
      if (isOnline) {
        const result = await apiClient.createInspectionJson({
          ticket_id: ticketId!,
          inspector_id: inspectorId || undefined,
          metadata: surveyData,
          notes: (surveyData.notes as string) || undefined,
          latitude: geoLocation?.latitude,
          longitude: geoLocation?.longitude,
          geotag_accuracy: geoLocation?.accuracy ?? undefined,
        });

        // Upload photos if any were captured
        if (photos.length > 0) {
          const formData = new FormData();
          for (const photo of photos) {
            if (Platform.OS === 'web') {
              // Web: fetch blob from URI and wrap as File
              const resp = await fetch(photo.uri);
              const blob = await resp.blob();
              formData.append('photos', new File([blob], photo.filename, { type: photo.type }));
            } else {
              // Native: RN networking handles {uri, name, type}
              formData.append('photos', {
                uri: photo.uri,
                name: photo.filename,
                type: photo.type,
              } as unknown as Blob);
            }
          }
          await apiClient.addPhotosToInspection(result.id, formData);
        }

        // Invalidate queries so related screens refresh
        queryClient.invalidateQueries({ queryKey: ['ticket', ticketId] });
        queryClient.invalidateQueries({ queryKey: ['ticket-inspections', ticketId] });
        queryClient.invalidateQueries({ queryKey: ['briefing'] });
        queryClient.invalidateQueries({ queryKey: ['heatmap'] });

        // Navigate to summary screen
        router.replace({
          pathname: '/inspection-summary',
          params: {
            inspectionId: result.id,
            ticketId: ticketId!,
            buildingId: ticket.building_id,
            origin,
            shieldPercentage: String(shieldState?.percentage ?? 0),
            gpsLat: geoLocation?.latitude != null ? String(geoLocation.latitude) : undefined,
            gpsLng: geoLocation?.longitude != null ? String(geoLocation.longitude) : undefined,
            gpsAccuracy: geoLocation?.accuracy != null ? String(geoLocation.accuracy) : undefined,
          },
        });
        return;
      }

      // Offline: save locally and queue for sync
      const inspectionId = `local-${Date.now()}`;
      const now = new Date().toISOString();

      await database.saveInspection(
        {
          id: inspectionId,
          ticket_id: ticketId!,
          inspector_id: inspectorId,
          metadata: surveyData,
          photo_urls: [],
          notes: (surveyData.notes as string) || null,
          created_at: now,
          updated_at: now,
        },
        true
      );

      for (const photo of photos) {
        await database.saveLocalPhoto({
          id: `photo-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
          inspection_id: inspectionId,
          local_uri: photo.uri,
          filename: photo.filename,
          mime_type: photo.type,
          size_bytes: 0,
        });
      }

      await database.addToSyncQueue({
        id: inspectionId,
        type: 'inspection',
        data: {
          ticket_id: ticketId,
          inspector_id: inspectorId,
          metadata: surveyData,
          notes: (surveyData.notes as string) || null,
          photos: photos.map((p) => p.uri),
          latitude: geoLocation?.latitude,
          longitude: geoLocation?.longitude,
          geotag_accuracy: geoLocation?.accuracy ?? undefined,
        },
      });

      const pending = await database.getPendingSyncItems();
      useAppStore.getState().setPendingSyncCount(pending.length);

      queryClient.invalidateQueries({ queryKey: ['ticket', ticketId] });
      queryClient.invalidateQueries({ queryKey: ['ticket-inspections', ticketId] });
      queryClient.invalidateQueries({ queryKey: ['briefing'] });
      queryClient.invalidateQueries({ queryKey: ['heatmap'] });

      // Navigate to summary screen (offline inspection uses local ID)
      router.replace({
        pathname: '/inspection-summary',
        params: {
          inspectionId,
          ticketId: ticketId!,
          buildingId: ticket.building_id,
          origin,
          shieldPercentage: String(shieldState?.percentage ?? 0),
          gpsLat: geoLocation?.latitude != null ? String(geoLocation.latitude) : undefined,
          gpsLng: geoLocation?.longitude != null ? String(geoLocation.longitude) : undefined,
          gpsAccuracy: geoLocation?.accuracy != null ? String(geoLocation.accuracy) : undefined,
        },
      });
    } catch (error) {
      const msg = error instanceof Error ? error.message : 'Failed to save inspection. Please try again.';
      showError('Error', msg);
      console.error('Inspection save error:', error);
    } finally {
      setIsSubmitting(false);
    }
  }, [ticket, manifest, surveyData, photos, ticketId, inspectorId, isOnline, isFieldVisible, queryClient, router, showError, geoLocation, shieldState]);

  if (loadingTicket) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#00F2FF" />
      </View>
    );
  }

  if (!ticket) {
    return (
      <View style={styles.centerContainer}>
        <Text style={styles.errorText}>Ticket not found</Text>
      </View>
    );
  }

  return (
    <View style={styles.outerContainer}>
      <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
        {/* Header */}
        <View style={styles.header}>
          <View style={styles.headerBadges}>
            <View style={styles.categoryBadge}>
              <Text style={styles.categoryText}>{ticket.category}</Text>
            </View>
            <GpsIndicator status={gpsStatus} accuracy={geoLocation?.accuracy ?? null} />
          </View>
          <Text style={styles.ticketDescription} numberOfLines={2}>
            {ticket.description_clean}
          </Text>
          {ticket.unit_id && (
            <Text style={styles.unitInfo}>Unit: {ticket.unit_id}</Text>
          )}
        </View>

        {/* Offline indicator */}
        {!isOnline && (
          <View style={styles.offlineBanner}>
            <Text style={styles.offlineText}>
              📵 Offline - inspection will be saved locally
            </Text>
          </View>
        )}

        {/* Survey Form */}
        {manifest ? (
          <SurveyEngine
            manifest={manifest}
            data={surveyData}
            onDataChange={handleDataChange}
            onPhotoAdded={handlePhotoAdded}
          />
        ) : (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>General Inspection</Text>
            <Text style={styles.noManifestText}>
              No specific survey for this category. Please take photos and add notes.
            </Text>
          </View>
        )}

        {/* Photos Summary */}
        {photos.length > 0 && (
          <View style={styles.section}>
            <Text style={styles.sectionTitle}>Photos ({photos.length})</Text>
            <View style={styles.photosGrid}>
              {photos.map((photo, index) => (
                <View key={index} style={styles.photoThumb}>
                  <Text style={styles.photoThumbText}>📷</Text>
                </View>
              ))}
            </View>
          </View>
        )}
      </ScrollView>

      {/* Pinned Bottom Bar: Shield Meter + Submit */}
      <View style={styles.bottomBar}>
        {shieldState && <ShieldStrengthMeter shieldState={shieldState} />}
        {validationError && (
          <TouchableOpacity
            style={styles.errorBanner}
            onPress={() => setValidationError(null)}
          >
            <Text style={styles.errorBannerText}>{validationError}</Text>
            <Text style={styles.errorDismiss}>Dismiss</Text>
          </TouchableOpacity>
        )}
        <TouchableOpacity
          style={[
            styles.submitButton,
            isSubmitting && styles.submitButtonDisabled,
            (shieldState && !shieldState.canSubmit) && styles.submitButtonIncomplete,
          ]}
          onPress={handleSubmit}
          disabled={isSubmitting}
        >
          {isSubmitting ? (
            <ActivityIndicator color="#E8EDF2" />
          ) : shieldState && !shieldState.canSubmit ? (
            <Text style={styles.submitButtonText}>Complete Shield Requirements</Text>
          ) : (
            <Text style={styles.submitButtonText}>Complete Inspection</Text>
          )}
        </TouchableOpacity>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  outerContainer: {
    flex: 1,
    backgroundColor: '#0A1018',
  },
  container: {
    flex: 1,
  },
  scrollContent: {
    paddingBottom: 100,
  },
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0A1018',
  },
  errorText: {
    color: '#FF3B30',
    fontSize: 16,
  },
  header: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  headerBadges: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    marginBottom: 12,
  },
  categoryBadge: {
    backgroundColor: '#00F2FF',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 6,
  },
  categoryText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },
  ticketDescription: {
    color: '#E8EDF2',
    fontSize: 16,
    lineHeight: 22,
  },
  unitInfo: {
    color: '#5A7A94',
    fontSize: 14,
    marginTop: 8,
  },
  offlineBanner: {
    backgroundColor: '#FFAB00',
    padding: 10,
    alignItems: 'center',
  },
  offlineText: {
    color: '#111B26',
    fontWeight: '600',
    fontSize: 13,
  },
  section: {
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  sectionTitle: {
    color: '#5A7A94',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 12,
  },
  noManifestText: {
    color: '#8FA3B8',
    fontSize: 14,
  },
  photosGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  photoThumb: {
    width: 60,
    height: 60,
    backgroundColor: '#1A2B3C',
    borderRadius: 8,
    justifyContent: 'center',
    alignItems: 'center',
  },
  photoThumbText: {
    fontSize: 24,
  },
  bottomBar: {
    padding: 16,
    paddingBottom: 32,
    borderTopWidth: 1,
    borderTopColor: '#1A2B3C',
    backgroundColor: '#0A1018',
    elevation: 8,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: -4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
  },
  submitButton: {
    backgroundColor: '#00C853',
    padding: 18,
    borderRadius: 12,
    alignItems: 'center',
    minHeight: 56,
    justifyContent: 'center',
  },
  submitButtonDisabled: {
    opacity: 0.6,
  },
  submitButtonIncomplete: {
    backgroundColor: '#FFAB00',
  },
  submitButtonText: {
    color: '#111B26',
    fontSize: 18,
    fontWeight: 'bold',
  },
  errorBanner: {
    backgroundColor: 'rgba(255, 59, 48, 0.15)',
    borderWidth: 1,
    borderColor: 'rgba(255, 59, 48, 0.3)',
    borderRadius: 8,
    padding: 12,
    marginBottom: 12,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  errorBannerText: {
    color: '#FF3B30',
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  errorDismiss: {
    color: '#FF3B30',
    fontSize: 12,
    marginLeft: 12,
    opacity: 0.7,
  },
});
