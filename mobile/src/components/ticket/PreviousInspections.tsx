/**
 * Collapsible component showing previous inspections for ghost-related tickets
 */

import { useMemo, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import { useRouter } from 'expo-router';
import { useQueries } from '@tanstack/react-query';
import { apiClient } from '@/services/api/client';
import { useAppStore } from '@/store';
import { parseUTC } from '@/utils/date';
import { analyzeRecurrence, type AlertLevel } from '@/utils/recurrenceAnalysis';

interface PreviousInspectionsProps {
  ghostRelatedIds: string[];
  currentCategory?: string;
}

const ALERT_COLORS: Record<AlertLevel, { bg: string; border: string; text: string }> = {
  none: { bg: 'transparent', border: 'transparent', text: '#5A7A94' },
  info: { bg: 'rgba(0, 242, 255, 0.08)', border: 'rgba(0, 242, 255, 0.25)', text: '#00F2FF' },
  warning: { bg: 'rgba(255, 171, 0, 0.1)', border: 'rgba(255, 171, 0, 0.3)', text: '#FFAB00' },
  critical: { bg: 'rgba(255, 59, 48, 0.1)', border: 'rgba(255, 59, 48, 0.25)', text: '#FF3B30' },
};

export function PreviousInspections({ ghostRelatedIds, currentCategory }: PreviousInspectionsProps) {
  const [expanded, setExpanded] = useState(false);
  const router = useRouter();
  const { isOnline } = useAppStore();

  const ticketQueries = useQueries({
    queries: ghostRelatedIds.map((id) => ({
      queryKey: ['ticket', id],
      queryFn: () => apiClient.getTicket(id),
      enabled: expanded && isOnline,
      staleTime: 5 * 60 * 1000,
    })),
  });

  const inspectionQueries = useQueries({
    queries: ghostRelatedIds.map((id) => ({
      queryKey: ['ticket-inspections', id],
      queryFn: () => apiClient.getTicketInspections(id),
      enabled: expanded && isOnline,
      staleTime: 5 * 60 * 1000,
    })),
  });

  const totalInspections = inspectionQueries.reduce((sum, q) => {
    return sum + (q.data?.items?.length || 0);
  }, 0);

  // Recurrence analysis from loaded ticket dates
  const recurrenceAlert = useMemo(() => {
    if (!expanded || !currentCategory) return null;

    const dates: string[] = [];
    for (const q of ticketQueries) {
      if (q.data?.ticket_created_at) {
        dates.push(q.data.ticket_created_at);
      }
    }
    if (dates.length === 0) return null;

    return analyzeRecurrence(dates, currentCategory);
  }, [expanded, ticketQueries, currentCategory]);

  return (
    <View style={styles.container}>
      <TouchableOpacity
        style={styles.header}
        onPress={() => setExpanded(!expanded)}
        activeOpacity={0.7}
      >
        <Text style={styles.headerText}>
          📋 Previous Inspections ({expanded ? totalInspections : ghostRelatedIds.length} related)
        </Text>
        <Text style={styles.chevron}>{expanded ? '▲' : '▼'}</Text>
      </TouchableOpacity>

      {expanded && (
        <View style={styles.content}>
          {/* Recurrence alert banner */}
          {recurrenceAlert && recurrenceAlert.level !== 'none' && (
            <View
              style={[
                styles.alertBanner,
                {
                  backgroundColor: ALERT_COLORS[recurrenceAlert.level].bg,
                  borderColor: ALERT_COLORS[recurrenceAlert.level].border,
                },
              ]}
            >
              <Text
                style={[
                  styles.alertTitle,
                  { color: ALERT_COLORS[recurrenceAlert.level].text },
                ]}
              >
                {recurrenceAlert.level === 'critical'
                  ? 'Accelerating Recurrence Detected'
                  : recurrenceAlert.level === 'warning'
                  ? 'Frequent Recurrence Pattern'
                  : 'Recurring Issue'}
              </Text>
              <Text style={styles.alertDetail}>
                {recurrenceAlert.count} occurrences
                {recurrenceAlert.avgIntervalDays
                  ? ` · avg ${recurrenceAlert.avgIntervalDays}d apart`
                  : ''}
                {recurrenceAlert.isAccelerating ? ' · intervals shortening' : ''}
              </Text>
              {recurrenceAlert.tip && (
                <Text style={styles.alertTip}>{recurrenceAlert.tip}</Text>
              )}
            </View>
          )}
          {!isOnline && (
            <Text style={styles.offlineNote}>
              📵 Offline — limited data available
            </Text>
          )}

          {ghostRelatedIds.map((ticketId, index) => {
            const ticketQuery = ticketQueries[index];
            const inspQuery = inspectionQueries[index];

            if (ticketQuery?.isLoading) {
              return (
                <View key={ticketId} style={styles.entryCard}>
                  <ActivityIndicator size="small" color="#00F2FF" />
                </View>
              );
            }

            if (ticketQuery?.error || !ticketQuery?.data) {
              return (
                <View key={ticketId} style={styles.entryCard}>
                  <Text style={styles.errorText}>Failed to load ticket data</Text>
                </View>
              );
            }

            const ticket = ticketQuery.data;
            const inspections = inspQuery?.data?.items || [];

            return (
              <View key={ticketId} style={styles.entryCard}>
                <View style={styles.entryHeader}>
                  <Text style={styles.entryDate}>
                    {parseUTC(ticket.ticket_created_at).toLocaleDateString()}
                  </Text>
                  <View style={styles.categoryBadge}>
                    <Text style={styles.categoryText}>{ticket.category}</Text>
                  </View>
                </View>

                {inspections.length > 0 ? (
                  inspections.map((inspection) => (
                    <View key={inspection.id} style={styles.inspectionRow}>
                      <Text style={styles.inspectionDate}>
                        🔍 {parseUTC(inspection.created_at).toLocaleDateString()}
                      </Text>
                      {inspection.notes && (
                        <Text style={styles.inspectionNotes} numberOfLines={2}>
                          {inspection.notes}
                        </Text>
                      )}
                      {inspection.photo_urls && inspection.photo_urls.length > 0 && (
                        <Text style={styles.photoCount}>
                          📷 {inspection.photo_urls.length} photo(s)
                        </Text>
                      )}
                    </View>
                  ))
                ) : (
                  <Text style={styles.noInspections}>No inspections recorded</Text>
                )}

                <TouchableOpacity
                  style={styles.viewLink}
                  onPress={() => router.push(`/ticket/${ticketId}`)}
                >
                  <Text style={styles.viewLinkText}>View Ticket →</Text>
                </TouchableOpacity>
              </View>
            );
          })}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginTop: 8,
    backgroundColor: 'rgba(255, 171, 0, 0.05)',
    borderRadius: 8,
    overflow: 'hidden',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 12,
    minHeight: 48,
  },
  headerText: {
    color: '#FFAB00',
    fontSize: 14,
    fontWeight: '600',
    flex: 1,
  },
  chevron: {
    color: '#FFAB00',
    fontSize: 12,
    marginLeft: 8,
  },
  content: {
    paddingHorizontal: 12,
    paddingBottom: 12,
  },
  offlineNote: {
    color: '#FFAB00',
    fontSize: 12,
    marginBottom: 8,
    fontStyle: 'italic',
  },
  entryCard: {
    backgroundColor: '#111B26',
    borderRadius: 8,
    padding: 12,
    marginBottom: 8,
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  entryHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  entryDate: {
    color: '#5A7A94',
    fontSize: 12,
  },
  categoryBadge: {
    backgroundColor: '#1A2B3C',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  categoryText: {
    color: '#8FA3B8',
    fontSize: 11,
    fontWeight: '600',
  },
  inspectionRow: {
    paddingVertical: 6,
    borderTopWidth: 1,
    borderTopColor: '#1A2B3C',
  },
  inspectionDate: {
    color: '#00F2FF',
    fontSize: 12,
  },
  inspectionNotes: {
    color: '#8FA3B8',
    fontSize: 13,
    marginTop: 4,
  },
  photoCount: {
    color: '#5A7A94',
    fontSize: 11,
    marginTop: 4,
  },
  noInspections: {
    color: '#3A5268',
    fontSize: 12,
    fontStyle: 'italic',
  },
  viewLink: {
    marginTop: 8,
    paddingTop: 8,
    borderTopWidth: 1,
    borderTopColor: '#1A2B3C',
  },
  viewLinkText: {
    color: '#00F2FF',
    fontSize: 13,
    fontWeight: '600',
  },
  errorText: {
    color: '#FF3B30',
    fontSize: 12,
  },
  alertBanner: {
    borderWidth: 1,
    borderRadius: 8,
    padding: 10,
    marginBottom: 10,
  },
  alertTitle: {
    fontSize: 13,
    fontWeight: '700',
    marginBottom: 2,
  },
  alertDetail: {
    color: '#8FA3B8',
    fontSize: 12,
  },
  alertTip: {
    color: '#FFAB00',
    fontSize: 12,
    fontStyle: 'italic',
    marginTop: 4,
  },
});
