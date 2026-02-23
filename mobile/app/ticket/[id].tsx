/**
 * Ticket detail screen
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { PreviousInspections } from '@/components/ticket/PreviousInspections';
import { getShieldConfig } from '@/constants/shieldConfig';
import type { TicketDetail, Inspection } from '@/types';
import { parseUTC } from '@/utils/date';

export default function TicketDetailScreen() {
  const { id, origin } = useLocalSearchParams<{ id: string; origin?: string }>();
  const router = useRouter();
  const queryClient = useQueryClient();

  const initialUpdatedAt = useRef<string | null>(null);
  const [staleBanner, setStaleBanner] = useState<string | null>(null);

  const { data: ticket, isLoading } = useQuery({
    queryKey: ['ticket', id],
    queryFn: () => apiClient.getTicket(id!),
    enabled: !!id,
  });

  // Track stale state — detect when another user updated this ticket
  useEffect(() => {
    if (!ticket) return;

    if (initialUpdatedAt.current === null) {
      // First load — record initial state
      initialUpdatedAt.current = ticket.updated_at;
    } else if (ticket.updated_at !== initialUpdatedAt.current) {
      // Data changed since we first opened this screen
      setStaleBanner(
        `This ticket was recently updated. Status: ${ticket.status.toUpperCase()}`
      );
      initialUpdatedAt.current = ticket.updated_at;
    }
  }, [ticket]);

  const { data: inspectionsData } = useQuery({
    queryKey: ['ticket-inspections', id],
    queryFn: () => apiClient.getTicketInspections(id!),
    enabled: !!id,
  });

  const statusMutation = useMutation({
    mutationFn: (status: string) => apiClient.updateTicketStatus(id!, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ticket', id] });
    },
  });

  const handleStartInspection = useCallback(() => {
    router.push({ pathname: `/inspection/${id}`, params: { origin } });
  }, [router, id, origin]);

  const handleStatusChange = useCallback(
    (status: string) => {
      statusMutation.mutate(status);
    },
    [statusMutation]
  );

  if (isLoading) {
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

  const inspections = inspectionsData?.items || [];

  return (
    <ScrollView style={styles.container}>
      {/* Stale state banner */}
      {staleBanner && (
        <View style={styles.staleBanner}>
          <Text style={styles.staleBannerText}>{staleBanner}</Text>
          <TouchableOpacity onPress={() => setStaleBanner(null)}>
            <Text style={styles.staleDismiss}>Dismiss</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* Header */}
      <View style={styles.header}>
        <View style={styles.headerTop}>
          <View style={styles.categoryBadge}>
            <Text style={styles.categoryText}>{ticket.category}</Text>
          </View>
          <View
            style={[
              styles.statusBadge,
              { backgroundColor: getStatusColor(ticket.status) },
            ]}
          >
            <Text style={styles.statusText}>{ticket.status.toUpperCase()}</Text>
          </View>
        </View>

        {ticket.is_ghost && (
          ticket.category === 'LEGAL_MOLD' || ticket.category === 'SAFETY_FIRE' ? (
            <View style={styles.highLiabilityBanner}>
              <Text style={styles.highLiabilityTitle}>
                {ticket.category === 'LEGAL_MOLD' ? 'Recurring Mold Issue' : 'Recurring Safety Issue'}
              </Text>
              <Text style={styles.highLiabilitySubtext}>
                {ticket.ghost_related_ids?.length ?? 0} previous occurrence(s). Shield requirements elevated.
              </Text>
              <Text style={styles.guidanceText}>
                {ticket.category === 'LEGAL_MOLD'
                  ? 'Check baseboards specifically. Document all moisture sources and ventilation.'
                  : 'Verify safety equipment status. Document all exit routes and hazards.'}
              </Text>
            </View>
          ) : (
            <View style={styles.ghostBanner}>
              <Text style={styles.ghostText}>
                Recurring Issue ({ticket.ghost_related_ids?.length ?? 0} previous)
              </Text>
            </View>
          )
        )}

        {ticket.is_ghost && ticket.ghost_related_ids && ticket.ghost_related_ids.length > 0 && (
          <PreviousInspections
            ghostRelatedIds={ticket.ghost_related_ids}
            currentCategory={ticket.category}
          />
        )}

        {ticket.human_flagged && (
          <View style={styles.flaggedBanner}>
            <Text style={styles.flaggedText}>Flagged for Review</Text>
          </View>
        )}
      </View>

      {/* Description */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Description</Text>
        <Text style={styles.description}>{ticket.description_clean}</Text>
      </View>

      {/* Details */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Details</Text>
        <View style={styles.detailRow}>
          <Text style={styles.detailLabel}>Building</Text>
          <Text style={styles.detailValue}>
            {ticket.building_erp_id || 'Unknown'}
          </Text>
        </View>
        {ticket.building_address && (
          <View style={styles.detailRow}>
            <Text style={styles.detailLabel}>Address</Text>
            <Text style={styles.detailValue}>{ticket.building_address}</Text>
          </View>
        )}
        {ticket.unit_id && (
          <View style={styles.detailRow}>
            <Text style={styles.detailLabel}>Unit</Text>
            <Text style={styles.detailValue}>{ticket.unit_id}</Text>
          </View>
        )}
        <View style={styles.detailRow}>
          <Text style={styles.detailLabel}>Created</Text>
          <Text style={styles.detailValue}>
            {parseUTC(ticket.ticket_created_at).toLocaleDateString()}
          </Text>
        </View>
        {ticket.category_raw && (
          <View style={styles.detailRow}>
            <Text style={styles.detailLabel}>Original Category</Text>
            <Text style={styles.detailValue}>{ticket.category_raw}</Text>
          </View>
        )}
      </View>

      {/* Actions */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>Actions</Text>
        <View style={styles.actionsRow}>
          {ticket.status !== 'inspected' && ticket.status !== 'resolved' && (
            <>
              <TouchableOpacity
                style={[styles.actionButton, styles.primaryAction]}
                onPress={handleStartInspection}
              >
                <Text style={styles.actionButtonText}>Start Inspection</Text>
              </TouchableOpacity>
              {getShieldConfig(ticket.category).hardGate && (
                <View style={styles.shieldHint}>
                  <Text style={styles.shieldHintText}>
                    {getShieldConfig(ticket.category).label}: {getShieldConfig(ticket.category).hint}
                  </Text>
                </View>
              )}
            </>
          )}
        </View>

        {/* Status change buttons */}
        <View style={styles.statusButtons}>
          {ticket.status === 'detected' && (
            <TouchableOpacity
              style={styles.statusButton}
              onPress={() => handleStatusChange('assigned')}
            >
              <Text style={styles.statusButtonText}>Mark as Assigned</Text>
            </TouchableOpacity>
          )}
          {ticket.status === 'inspected' && (
            <TouchableOpacity
              style={[styles.statusButton, styles.resolveButton]}
              onPress={() => handleStatusChange('resolved')}
            >
              <Text style={styles.statusButtonText}>Mark as Resolved</Text>
            </TouchableOpacity>
          )}
        </View>
      </View>

      {/* Inspections */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>
          Inspections ({inspections.length})
        </Text>
        {inspections.length > 0 ? (
          inspections.map((inspection) => (
            <View key={inspection.id} style={styles.inspectionCard}>
              <View style={styles.inspectionHeader}>
                <Text style={styles.inspectionDate}>
                  {parseUTC(inspection.created_at).toLocaleString()}
                </Text>
                {inspection.photo_urls && inspection.photo_urls.length > 0 && (
                  <Text style={styles.photoCount}>
                    📷 {inspection.photo_urls.length}
                  </Text>
                )}
              </View>
              {inspection.notes && (
                <Text style={styles.inspectionNotes}>{inspection.notes}</Text>
              )}
            </View>
          ))
        ) : (
          <Text style={styles.emptyText}>No inspections yet</Text>
        )}
      </View>
    </ScrollView>
  );
}

function getStatusColor(status: string): string {
  switch (status) {
    case 'resolved':
      return '#00C853';
    case 'inspected':
      return '#00F2FF';
    case 'assigned':
      return '#FFAB00';
    default:
      return '#5A7A94';
  }
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0A1018',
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
  headerTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  categoryBadge: {
    backgroundColor: '#1A2B3C',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 6,
  },
  categoryText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },
  statusBadge: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 4,
  },
  statusText: {
    color: '#E8EDF2',
    fontSize: 11,
    fontWeight: 'bold',
  },
  highLiabilityBanner: {
    backgroundColor: 'rgba(255, 59, 48, 0.1)',
    borderWidth: 1,
    borderColor: 'rgba(255, 59, 48, 0.25)',
    padding: 12,
    borderRadius: 8,
    marginTop: 12,
  },
  highLiabilityTitle: {
    color: '#FF3B30',
    fontSize: 15,
    fontWeight: 'bold',
    marginBottom: 4,
  },
  highLiabilitySubtext: {
    color: '#FF3B30',
    fontSize: 13,
    opacity: 0.85,
    marginBottom: 6,
  },
  guidanceText: {
    color: '#FFAB00',
    fontSize: 12,
    fontStyle: 'italic',
  },
  ghostBanner: {
    backgroundColor: 'rgba(255, 171, 0, 0.1)',
    padding: 8,
    borderRadius: 6,
    marginTop: 12,
  },
  ghostText: {
    color: '#FFAB00',
    fontSize: 14,
    fontWeight: '600',
  },
  flaggedBanner: {
    backgroundColor: 'rgba(255, 59, 48, 0.1)',
    padding: 8,
    borderRadius: 6,
    marginTop: 8,
  },
  flaggedText: {
    color: '#FF3B30',
    fontSize: 14,
    fontWeight: '600',
  },
  shieldHint: {
    backgroundColor: 'rgba(255, 59, 48, 0.08)',
    borderRadius: 6,
    paddingHorizontal: 10,
    paddingVertical: 6,
    marginTop: 8,
  },
  shieldHintText: {
    color: '#FF3B30',
    fontSize: 12,
    fontWeight: '500',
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
  description: {
    color: '#E8EDF2',
    fontSize: 16,
    lineHeight: 24,
  },
  detailRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 8,
    borderBottomWidth: 1,
    borderBottomColor: '#111B26',
  },
  detailLabel: {
    color: '#5A7A94',
    fontSize: 14,
  },
  detailValue: {
    color: '#E8EDF2',
    fontSize: 14,
    flex: 1,
    textAlign: 'right',
    marginLeft: 16,
  },
  actionsRow: {
    marginBottom: 12,
  },
  actionButton: {
    padding: 16,
    borderRadius: 10,
    alignItems: 'center',
  },
  primaryAction: {
    backgroundColor: '#00F2FF',
  },
  actionButtonText: {
    color: '#E8EDF2',
    fontSize: 16,
    fontWeight: '600',
  },
  statusButtons: {
    gap: 8,
  },
  statusButton: {
    backgroundColor: '#1A2B3C',
    padding: 12,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
    minHeight: 48,
  },
  resolveButton: {
    backgroundColor: '#00C853',
  },
  statusButtonText: {
    color: '#E8EDF2',
    fontSize: 14,
    fontWeight: '600',
  },
  inspectionCard: {
    backgroundColor: '#111B26',
    borderRadius: 8,
    padding: 12,
    marginBottom: 8,
  },
  inspectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  inspectionDate: {
    color: '#5A7A94',
    fontSize: 12,
  },
  photoCount: {
    color: '#00F2FF',
    fontSize: 12,
  },
  inspectionNotes: {
    color: '#8FA3B8',
    fontSize: 14,
    marginTop: 8,
  },
  emptyText: {
    color: '#3A5268',
    fontSize: 14,
    fontStyle: 'italic',
  },
  staleBanner: {
    backgroundColor: 'rgba(0, 242, 255, 0.15)',
    padding: 12,
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    borderBottomWidth: 1,
    borderBottomColor: 'rgba(0, 242, 255, 0.3)',
  },
  staleBannerText: {
    color: '#00F2FF',
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  staleDismiss: {
    color: '#00F2FF',
    fontSize: 12,
    marginLeft: 12,
    opacity: 0.7,
  },
});
