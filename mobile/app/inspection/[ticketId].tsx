/**
 * Inspection survey screen - logic-gated form based on ticket category
 * Supports both baseline and verification inspection modes.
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
import type { GpsStatus, InspectionType, SurveyManifest } from '@/types';

export default function InspectionScreen() {
  const { ticketId, origin, inspectionType: inspectionTypeParam } = useLocalSearchParams<{
    ticketId: string;
    origin?: string;
    inspectionType?: InspectionType;
  }>();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { inspectorId, isOnline } = useAppStore();

  const inspectionType: InspectionType = inspectionTypeParam === 'verification' ? 'verification' : 'baseline';
  const isVerification = inspectionType === 'verification';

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

  // For verification mode: fetch prior baseline inspections
  const { data: baselineInspections } = useQuery({
    queryKey: ['ticket-inspections', ticketId, 'baseline'],
    queryFn: () => apiClient.getInspectionsByTicket(ticketId!),
    enabled: !!ticketId && isVerification,
  });

  // Extract baseline moisture readings for display in verification mode
  const baselineReadings = useMemo(() => {
    if (!isVerification || !baselineInspections) return null;
    const baselines = baselineInspections.filter(
      (i: { inspection_type?: string }) => (i.inspection_type || 'baseline') === 'baseline'
    );
    if (baselines.length === 0) return null;
    const latest = baselines[baselines.length - 1];
    const meta = latest.metadata as Record<string, unknown> | null;
    if (!meta) return null;
    return {
      moisture: meta.moisture_readings || meta.moisture_scan || meta.moisture || meta.readings || null,
      inspectedAt: latest.created_at,
    };
  }, [isVerification, baselineInspections]);

  // Get survey manifest for this category (passing inspection type)
  const manifest: SurveyManifest | null = ticket
    ? getSurveyManifest(ticket.category, inspectionType)
    : null;

  // Compute shield state reactively
  const shieldState = useMemo(() => {
    if (!ticket) return null;
    return computeShieldState(
      ticket.category,
      surveyData,
      photos.length,
      { status: gpsStatus, accuracy: geoLocation?.accuracy ?? null },
      inspectionType
    );
  }, [ticket, surveyData, photos.length, gpsStatus, geoLocation?.accuracy, inspectionType]);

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
          inspection_type: inspectionType,
          metadata: surveyData,
          notes: (surveyData.notes as string) || undefined,
          latitude: geoLocation?.latitude,
          longitude: geoLocation?.longitude,
          geotag_accuracy: geoLocation?.accuracy ?? undefined,
        });

        // Handle re-repair response from verification inspections
        if (isVerification && result.re_repair_required) {
          Alert.alert(
            'Verification Failed',
            'Moisture readings are still above threshold. A re-repair task has been created. The vendor will be notified.',
            [{ text: 'OK', onPress: () => router.back() }]
          );
          queryClient.invalidateQueries({ queryKey: ['ticket', ticketId] });
          queryClient.invalidateQueries({ queryKey: ['briefing'] });
          return;
        }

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
            inspectionType,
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
          inspection_type: inspectionType,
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
          inspectionType,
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
  }, [ticket, manifest, surveyData, photos, ticketId, inspectorId, isOnline, isFieldVisible, queryClient, router, showError, geoLocation, shieldState, inspectionType, isVerification]);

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
            <View style={[styles.categoryBadge, isVerification && styles.verificationBadge]}>
              <Text style={styles.categoryText}>
                {isVerification ? 'VERIFICATION' : ticket.category}
              </Text>
            </View>
            <GpsIndicator status={gpsStatus} accuracy={geoLocation?.accuracy ?? null} />
          </View>
          {isVerification && (
            <Text style={styles.verificationLabel}>Post-Fix Verification: {ticket.category}</Text>
          )}
          <Text style={styles.ticketDescription} numberOfLines={2}>
            {ticket.description_clean}
          </Text>
          {ticket.unit_id && (
            <Text style={styles.unitInfo}>Unit: {ticket.unit_id}</Text>
          )}
        </View>

        {/* Verification mode: show baseline reference */}
        {isVerification && baselineReadings && (
          <View style={styles.baselineRef}>
            <Text style={styles.baselineRefTitle}>Pre-Fix Baseline Reference</Text>
            {baselineReadings.moisture && (
              <View style={styles.baselineRow}>
                <Text style={styles.baselineLabel}>Moisture readings:</Text>
                <Text style={styles.baselineValue}>
                  {typeof baselineReadings.moisture === 'object'
                    ? Object.entries(baselineReadings.moisture as Record<string, unknown>)
                        .map(([k, v]) => `${k}: ${v}%`)
                        .join(', ')
                    : String(baselineReadings.moisture)}
                </Text>
              </View>
            )}
            <Text style={styles.baselineDate}>
              Captured: {new Date(baselineReadings.inspectedAt).toLocaleDateString()}
            </Text>
          </View>
        )}

        {/* Offline indicator */}
        {!isOnline && (
          <View style={styles.offlineBanner}>
            <Text style={styles.offlineText}>
              Offline - inspection will be saved locally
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
                  <Text style={styles.photoThumbText}>{'📷'}</Text>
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
            isVerification && styles.submitButtonVerification,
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
            <Text style={styles.submitButtonText}>
              {isVerification ? 'Submit Verification' : 'Complete Inspection'}
            </Text>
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
  verificationBadge: {
    backgroundColor: '#FFAB00',
  },
  categoryText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },
  verificationLabel: {
    color: '#FFAB00',
    fontSize: 12,
    fontWeight: '600',
    marginBottom: 8,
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
  baselineRef: {
    margin: 16,
    padding: 14,
    backgroundColor: 'rgba(0, 242, 255, 0.08)',
    borderRadius: 10,
    borderWidth: 1,
    borderColor: 'rgba(0, 242, 255, 0.2)',
  },
  baselineRefTitle: {
    color: '#00F2FF',
    fontSize: 13,
    fontWeight: '700',
    marginBottom: 8,
    textTransform: 'uppercase',
  },
  baselineRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginBottom: 4,
  },
  baselineLabel: {
    color: '#5A7A94',
    fontSize: 13,
    marginRight: 6,
  },
  baselineValue: {
    color: '#E8EDF2',
    fontSize: 13,
    fontWeight: '600',
  },
  baselineDate: {
    color: '#3A5268',
    fontSize: 11,
    marginTop: 6,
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
  submitButtonVerification: {
    backgroundColor: '#00BFA5',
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
