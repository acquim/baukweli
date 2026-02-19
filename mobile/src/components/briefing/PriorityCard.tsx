/**
 * Priority ticket card for morning briefing
 */

import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import type { PriorityTicket } from '@/types';

interface PriorityCardProps {
  ticket: PriorityTicket;
  rank: number;
  onPress: () => void;
  isCompleted?: boolean;
}

export function PriorityCard({ ticket, rank, onPress, isCompleted }: PriorityCardProps) {
  const getCategoryColor = (category: string): string => {
    switch (category) {
      case 'LEGAL_MOLD':
        return '#ff4444';
      case 'SAFETY_FIRE':
        return '#ff6b35';
      case 'MEP_PLUMBING':
        return '#4f8cff';
      case 'MEP_HEATING':
        return '#ff9f43';
      case 'MEP_ELECTRIC':
        return '#ffd93d';
      default:
        return '#888';
    }
  };

  const getRankBadgeStyle = (rank: number) => {
    switch (rank) {
      case 1:
        return { backgroundColor: '#ff4444', borderColor: '#ff4444' };
      case 2:
        return { backgroundColor: '#ff9f43', borderColor: '#ff9f43' };
      case 3:
        return { backgroundColor: '#ffd93d', borderColor: '#ffd93d' };
      default:
        return { backgroundColor: '#888', borderColor: '#888' };
    }
  };

  return (
    <TouchableOpacity
      style={[styles.card, isCompleted && styles.completedCard]}
      onPress={onPress}
      activeOpacity={0.7}
    >
      <View style={[styles.rankContainer, isCompleted && styles.completedRankContainer]}>
        {isCompleted ? (
          <View style={styles.completedBadge}>
            <Text style={styles.completedCheckmark}>{'✓'}</Text>
          </View>
        ) : (
          <View style={[styles.rankBadge, getRankBadgeStyle(rank)]}>
            <Text style={styles.rankText}>#{rank}</Text>
          </View>
        )}
      </View>

      <View style={styles.content}>
        <View style={styles.header}>
          <View
            style={[
              styles.categoryBadge,
              { backgroundColor: getCategoryColor(ticket.category) },
              isCompleted && { opacity: 0.7 },
            ]}
          >
            <Text style={styles.categoryText}>{ticket.category}</Text>
          </View>
          {ticket.unit_id && (
            <Text style={styles.unitId}>Unit {ticket.unit_id}</Text>
          )}
          {isCompleted && (
            <Text style={styles.completedLabel}>Inspected</Text>
          )}
        </View>

        <Text style={[styles.description, isCompleted && styles.completedText]} numberOfLines={2}>
          {ticket.description_clean}
        </Text>

        <View style={styles.footer}>
          <View style={styles.indicators}>
            {ticket.is_ghost && (
              <View style={styles.indicator}>
                <Text style={styles.indicatorText}>{'👻'} Recurring</Text>
              </View>
            )}
            {ticket.human_flagged && (
              <View style={[styles.indicator, styles.flaggedIndicator]}>
                <Text style={styles.indicatorText}>{'🚩'} Flagged</Text>
              </View>
            )}
          </View>

          {!isCompleted && (
            <View style={styles.scoreContainer}>
              <Text style={styles.scoreLabel}>Priority</Text>
              <Text style={styles.scoreValue}>{Math.round(ticket.priority_score)}</Text>
            </View>
          )}
        </View>

        {/* Score breakdown - hidden for completed cards */}
        {!isCompleted && (
          <View style={styles.scoreBreakdown}>
            <View style={styles.scoreBar}>
              <View
                style={[
                  styles.scoreSegment,
                  styles.severitySegment,
                  { width: `${ticket.severity_score * 0.5}%` },
                ]}
              />
              <View
                style={[
                  styles.scoreSegment,
                  styles.recurrenceSegment,
                  { width: `${ticket.recurrence_score * 0.3}%` },
                ]}
              />
              <View
                style={[
                  styles.scoreSegment,
                  styles.humanSegment,
                  { width: `${ticket.human_flag_score * 0.2}%` },
                ]}
              />
            </View>
            <View style={styles.scoreLegend}>
              <Text style={styles.scoreLegendText}>
                Sev: {Math.round(ticket.severity_score)} | Rec: {Math.round(ticket.recurrence_score)} | Flag: {Math.round(ticket.human_flag_score)}
              </Text>
            </View>
          </View>
        )}
      </View>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: '#1a1a2e',
    borderRadius: 12,
    marginBottom: 12,
    flexDirection: 'row',
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#2a2a4e',
  },
  completedCard: {
    backgroundColor: 'rgba(74, 222, 128, 0.06)',
    borderColor: 'rgba(74, 222, 128, 0.2)',
    opacity: 0.85,
  },
  rankContainer: {
    width: 48,
    backgroundColor: '#0f0f1e',
    justifyContent: 'center',
    alignItems: 'center',
  },
  completedRankContainer: {
    backgroundColor: 'rgba(74, 222, 128, 0.1)',
  },
  rankBadge: {
    width: 32,
    height: 32,
    borderRadius: 16,
    justifyContent: 'center',
    alignItems: 'center',
    borderWidth: 2,
  },
  completedBadge: {
    width: 32,
    height: 32,
    borderRadius: 16,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#4ade80',
  },
  completedCheckmark: {
    color: '#0f0f1e',
    fontSize: 18,
    fontWeight: 'bold',
  },
  completedLabel: {
    color: '#4ade80',
    fontSize: 10,
    fontWeight: '600',
    marginLeft: 8,
  },
  completedText: {
    opacity: 0.7,
  },
  rankText: {
    color: '#fff',
    fontSize: 12,
    fontWeight: 'bold',
  },
  content: {
    flex: 1,
    padding: 14,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 8,
  },
  categoryBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 4,
  },
  categoryText: {
    color: '#fff',
    fontSize: 10,
    fontWeight: 'bold',
  },
  unitId: {
    color: '#888',
    fontSize: 12,
    marginLeft: 8,
  },
  description: {
    color: '#fff',
    fontSize: 14,
    lineHeight: 20,
    marginBottom: 10,
  },
  footer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  indicators: {
    flexDirection: 'row',
    gap: 8,
  },
  indicator: {
    backgroundColor: 'rgba(255, 159, 67, 0.1)',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 4,
  },
  flaggedIndicator: {
    backgroundColor: 'rgba(255, 68, 68, 0.1)',
  },
  indicatorText: {
    color: '#ff9f43',
    fontSize: 10,
  },
  scoreContainer: {
    alignItems: 'flex-end',
  },
  scoreLabel: {
    color: '#666',
    fontSize: 10,
  },
  scoreValue: {
    color: '#4f8cff',
    fontSize: 20,
    fontWeight: 'bold',
  },
  scoreBreakdown: {
    marginTop: 4,
  },
  scoreBar: {
    height: 4,
    backgroundColor: '#2a2a4e',
    borderRadius: 2,
    flexDirection: 'row',
    overflow: 'hidden',
  },
  scoreSegment: {
    height: '100%',
  },
  severitySegment: {
    backgroundColor: '#4f8cff',
  },
  recurrenceSegment: {
    backgroundColor: '#ff9f43',
  },
  humanSegment: {
    backgroundColor: '#ff4444',
  },
  scoreLegend: {
    marginTop: 4,
  },
  scoreLegendText: {
    color: '#666',
    fontSize: 9,
  },
});
