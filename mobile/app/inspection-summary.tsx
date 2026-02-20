/**
 * Post-inspection receipt screen — "Truth Secured" experience with shield status.
 */

import { useCallback } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
  Linking,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { useAppStore } from '@/store';

function getShieldColor(pct: number): string {
  if (pct >= 100) return '#00F2FF';
  if (pct >= 75) return '#00C853';
  if (pct >= 50) return '#FFAB00';
  return '#FF3B30';
}

function getShieldLabel(pct: number): string {
  if (pct >= 90) return 'Airtight';
  if (pct >= 50) return 'Strong';
  if (pct >= 25) return 'Partial';
  return 'Incomplete';
}

export default function InspectionSummaryScreen() {
  const { inspectionId, ticketId, buildingId, origin, shieldPercentage, gpsLat, gpsLng, gpsAccuracy } =
    useLocalSearchParams<{
      inspectionId: string;
      ticketId: string;
      buildingId: string;
      origin?: string;
      shieldPercentage?: string;
      gpsLat?: string;
      gpsLng?: string;
      gpsAccuracy?: string;
    }>();
  const router = useRouter();
  const { isSyncing, pendingSyncCount, isOnline } = useAppStore();

  const shieldPct = shieldPercentage ? parseInt(shieldPercentage, 10) : 0;
  const isAirtight = shieldPct >= 90;
  const shieldColor = getShieldColor(shieldPct);

  // Fetch inspection details
  const { data: inspection, isLoading } = useQuery({
    queryKey: ['inspection', inspectionId],
    queryFn: () => apiClient.getInspection(inspectionId!),
    enabled: !!inspectionId,
  });

  // Fetch next priority for this building
  const { data: nextPriority, isLoading: loadingNext } = useQuery({
    queryKey: ['next-priority', buildingId, ticketId],
    queryFn: () => apiClient.getNextPriority(buildingId!, ticketId),
    enabled: !!buildingId,
  });

  const backLabel = origin ? `Back to ${origin}` : 'Done';

  const handleBack = useCallback(() => {
    if (origin === 'Buildings') {
      router.dismiss(2);
    } else {
      router.dismissAll();
    }
  }, [router, origin]);

  const handleNextPriority = useCallback(() => {
    if (nextPriority?.ticket) {
      router.replace(`/ticket/${nextPriority.ticket.id}`);
    }
  }, [router, nextPriority]);

  const handleViewPdf = useCallback(() => {
    // Derive dashboard URL from the API base URL (same host, port 5173)
    const apiBase = apiClient.getBaseURL();
    try {
      const url = new URL(apiBase);
      url.port = '5173';
      url.pathname = `/ticket/${ticketId}`;
      Linking.openURL(url.toString());
    } catch {
      // Fallback if URL parsing fails
      Linking.openURL(`http://localhost:5173/ticket/${ticketId}`);
    }
  }, [ticketId]);

  if (isLoading) {
    return (
      <View style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#00C853" />
      </View>
    );
  }

  const photoCount = inspection?.photo_urls?.length ?? 0;
  const timestamp = inspection?.created_at
    ? new Date(inspection.created_at).toLocaleString()
    : new Date().toLocaleString();

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.scrollContent}>
      {/* Success Header */}
      <View style={styles.successHeader}>
        <View
          style={[
            styles.checkCircle,
            isAirtight && styles.checkCircleAirtight,
          ]}
        >
          <Text style={styles.checkMark}>{isAirtight ? '\u2713' : '\u2713'}</Text>
        </View>
        <Text style={styles.successTitle}>
          {isAirtight ? 'Truth Secured' : 'Evidence Recorded'}
        </Text>
        <Text style={[styles.shieldSubtitle, { color: shieldColor }]}>
          Shield Strength: {shieldPct}% — {getShieldLabel(shieldPct)}
        </Text>
      </View>

      {/* Sync Status */}
      <View style={styles.syncRow}>
        {!isOnline ? (
          <>
            <View style={[styles.statusDot, styles.offlineDot]} />
            <Text style={styles.syncText}>
              Offline — saved locally, will sync when connected
            </Text>
          </>
        ) : isSyncing ? (
          <>
            <ActivityIndicator size="small" color="#00F2FF" />
            <Text style={styles.syncText}>Syncing...</Text>
          </>
        ) : pendingSyncCount > 0 ? (
          <>
            <View style={[styles.statusDot, styles.pendingDot]} />
            <Text style={styles.syncText}>
              {pendingSyncCount} item(s) pending sync
            </Text>
          </>
        ) : (
          <>
            <View style={[styles.statusDot, styles.syncedDot]} />
            <Text style={styles.syncText}>Synced to server</Text>
          </>
        )}
      </View>

      {/* Evidence Summary Card */}
      <View style={styles.evidenceCard}>
        <Text style={styles.cardTitle}>Evidence Summary</Text>

        <View style={styles.evidenceRow}>
          <Text style={styles.evidenceLabel}>Category</Text>
          <Text style={styles.evidenceValue}>
            {inspection?.ticket_category ?? 'N/A'}
          </Text>
        </View>

        {inspection?.ticket_unit_id && (
          <View style={styles.evidenceRow}>
            <Text style={styles.evidenceLabel}>Unit</Text>
            <Text style={styles.evidenceValue}>{inspection.ticket_unit_id}</Text>
          </View>
        )}

        {inspection?.building_address && (
          <View style={styles.evidenceRow}>
            <Text style={styles.evidenceLabel}>Building</Text>
            <Text style={styles.evidenceValue}>{inspection.building_address}</Text>
          </View>
        )}

        <View style={styles.evidenceRow}>
          <Text style={styles.evidenceLabel}>Photos</Text>
          <Text style={styles.evidenceValue}>{photoCount} attached</Text>
        </View>

        <View style={styles.evidenceRow}>
          <Text style={styles.evidenceLabel}>Timestamp</Text>
          <Text style={styles.evidenceValue}>{timestamp}</Text>
        </View>

        {gpsLat && gpsLng && (
          <View style={styles.evidenceRow}>
            <Text style={styles.evidenceLabel}>GPS</Text>
            <Text style={styles.evidenceValueMono}>
              {parseFloat(gpsLat).toFixed(4)}, {parseFloat(gpsLng).toFixed(4)}
              {gpsAccuracy ? ` (${Math.round(parseFloat(gpsAccuracy))}m)` : ''}
            </Text>
          </View>
        )}

        <View style={styles.evidenceRow}>
          <Text style={styles.evidenceLabel}>Shield</Text>
          <Text style={[styles.evidenceValue, { color: shieldColor }]}>
            {shieldPct}% — {getShieldLabel(shieldPct)}
          </Text>
        </View>

        {inspection?.notes && (
          <View style={styles.notesSection}>
            <Text style={styles.evidenceLabel}>Notes</Text>
            <Text style={styles.notesText}>{inspection.notes}</Text>
          </View>
        )}
      </View>

      {/* CTAs */}
      <View style={styles.ctaContainer}>
        <TouchableOpacity style={styles.primaryButton} onPress={handleBack}>
          <Text style={styles.primaryButtonText}>{backLabel}</Text>
        </TouchableOpacity>

        {isOnline && (
          <TouchableOpacity style={styles.pdfButton} onPress={handleViewPdf}>
            <Text style={styles.pdfButtonText}>View Evidence PDF</Text>
          </TouchableOpacity>
        )}

        {nextPriority?.ticket ? (
          <TouchableOpacity
            style={styles.secondaryButton}
            onPress={handleNextPriority}
          >
            <Text style={styles.secondaryButtonText}>
              Next Priority: {nextPriority.ticket.category}
            </Text>
          </TouchableOpacity>
        ) : loadingNext ? (
          <View style={styles.secondaryButton}>
            <ActivityIndicator size="small" color="#00F2FF" />
          </View>
        ) : (
          <View style={styles.allDoneCard}>
            <Text style={styles.allDoneText}>
              No more open priorities for this building
            </Text>
          </View>
        )}
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0A1018',
  },
  scrollContent: {
    paddingBottom: 40,
  },
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0A1018',
  },

  // Success header
  successHeader: {
    alignItems: 'center',
    paddingVertical: 40,
    paddingHorizontal: 16,
  },
  checkCircle: {
    width: 80,
    height: 80,
    borderRadius: 40,
    backgroundColor: '#00C853',
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 20,
  },
  checkCircleAirtight: {
    borderWidth: 3,
    borderColor: '#00F2FF',
    shadowColor: '#00F2FF',
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.6,
    shadowRadius: 12,
    elevation: 8,
  },
  checkMark: {
    fontSize: 40,
    color: '#0A1018',
    fontWeight: 'bold',
  },
  successTitle: {
    color: '#E8EDF2',
    fontSize: 24,
    fontWeight: 'bold',
    marginBottom: 8,
  },
  shieldSubtitle: {
    fontSize: 15,
    fontWeight: '600',
  },

  // Sync status row
  syncRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 12,
    marginHorizontal: 16,
    backgroundColor: '#111B26',
    borderRadius: 10,
    gap: 10,
  },
  statusDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
  },
  syncedDot: {
    backgroundColor: '#00C853',
  },
  offlineDot: {
    backgroundColor: '#FFAB00',
  },
  pendingDot: {
    backgroundColor: '#FFD600',
  },
  syncText: {
    color: '#8FA3B8',
    fontSize: 13,
    flex: 1,
  },

  // Evidence card
  evidenceCard: {
    margin: 16,
    backgroundColor: '#111B26',
    borderRadius: 12,
    padding: 16,
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  cardTitle: {
    color: '#5A7A94',
    fontSize: 12,
    fontWeight: '600',
    textTransform: 'uppercase',
    marginBottom: 16,
  },
  evidenceRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 8,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B3C',
  },
  evidenceLabel: {
    color: '#5A7A94',
    fontSize: 14,
  },
  evidenceValue: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '500',
  },
  evidenceValueMono: {
    color: '#E8EDF2',
    fontSize: 13,
    fontWeight: '500',
    fontFamily: 'monospace',
  },
  notesSection: {
    paddingTop: 12,
  },
  notesText: {
    color: '#B8C8D8',
    fontSize: 13,
    marginTop: 4,
    lineHeight: 20,
  },

  // CTAs
  ctaContainer: {
    paddingHorizontal: 16,
    gap: 12,
  },
  primaryButton: {
    backgroundColor: '#00F2FF',
    padding: 18,
    borderRadius: 12,
    alignItems: 'center',
    minHeight: 56,
    justifyContent: 'center',
  },
  primaryButtonText: {
    color: '#111B26',
    fontSize: 17,
    fontWeight: 'bold',
  },
  pdfButton: {
    backgroundColor: '#111B26',
    padding: 18,
    borderRadius: 12,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#00C853',
    minHeight: 56,
    justifyContent: 'center',
  },
  pdfButtonText: {
    color: '#00C853',
    fontSize: 16,
    fontWeight: '600',
  },
  secondaryButton: {
    backgroundColor: '#111B26',
    padding: 18,
    borderRadius: 12,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#00F2FF',
    minHeight: 56,
    justifyContent: 'center',
  },
  secondaryButtonText: {
    color: '#00F2FF',
    fontSize: 16,
    fontWeight: '600',
  },
  allDoneCard: {
    backgroundColor: '#111B26',
    padding: 18,
    borderRadius: 12,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  allDoneText: {
    color: '#5A7A94',
    fontSize: 14,
  },
});
