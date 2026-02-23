/**
 * Priority ticket card for morning briefing
 */

import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import { getShieldConfig } from '@/constants/shieldConfig';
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
        return '#FF3B30';
      case 'SAFETY_FIRE':
        return '#ff6b35';
      case 'MEP_PLUMBING':
        return '#00F2FF';
      case 'MEP_HEATING':
        return '#FFAB00';
      case 'MEP_ELECTRIC':
        return '#FFD600';
      default:
        return '#5A7A94';
    }
  };

  const getRankBadgeStyle = (rank: number) => {
    switch (rank) {
      case 1:
        return { backgroundColor: '#FF3B30', borderColor: '#FF3B30' };
      case 2:
        return { backgroundColor: '#FFAB00', borderColor: '#FFAB00' };
      case 3:
        return { backgroundColor: '#FFD600', borderColor: '#FFD600' };
      default:
        return { backgroundColor: '#5A7A94', borderColor: '#5A7A94' };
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

        {!isCompleted && getShieldConfig(ticket.category).hardGate && (
          <View style={styles.shieldGoal}>
            <Text style={styles.shieldGoalText}>
              {getShieldConfig(ticket.category).label} ({getShieldConfig(ticket.category).hint})
            </Text>
          </View>
        )}

        <View style={styles.footer}>
          <View style={styles.indicators}>
            {ticket.status === 'work_done' && (
              <View style={[styles.indicator, styles.verificationIndicator]}>
                <Text style={styles.verificationText}>Verification Needed</Text>
              </View>
            )}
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
    backgroundColor: '#111B26',
    borderRadius: 12,
    marginBottom: 12,
    flexDirection: 'row',
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: '#1A2B3C',
  },
  completedCard: {
    backgroundColor: 'rgba(0, 200, 83, 0.06)',
    borderColor: 'rgba(0, 200, 83, 0.2)',
    opacity: 0.85,
  },
  rankContainer: {
    width: 48,
    backgroundColor: '#0A1018',
    justifyContent: 'center',
    alignItems: 'center',
  },
  completedRankContainer: {
    backgroundColor: 'rgba(0, 200, 83, 0.1)',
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
    backgroundColor: '#00C853',
  },
  completedCheckmark: {
    color: '#0A1018',
    fontSize: 18,
    fontWeight: 'bold',
  },
  completedLabel: {
    color: '#00C853',
    fontSize: 10,
    fontWeight: '600',
    marginLeft: 8,
  },
  completedText: {
    opacity: 0.7,
  },
  rankText: {
    color: '#E8EDF2',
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
    color: '#E8EDF2',
    fontSize: 10,
    fontWeight: 'bold',
  },
  unitId: {
    color: '#5A7A94',
    fontSize: 12,
    marginLeft: 8,
  },
  description: {
    color: '#E8EDF2',
    fontSize: 14,
    lineHeight: 20,
    marginBottom: 10,
  },
  shieldGoal: {
    backgroundColor: 'rgba(255, 59, 48, 0.1)',
    borderRadius: 4,
    paddingHorizontal: 8,
    paddingVertical: 4,
    alignSelf: 'flex-start',
    marginBottom: 8,
  },
  shieldGoalText: {
    color: '#FF3B30',
    fontSize: 10,
    fontWeight: '600',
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
    backgroundColor: 'rgba(255, 171, 0, 0.1)',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 4,
  },
  flaggedIndicator: {
    backgroundColor: 'rgba(255, 59, 48, 0.1)',
  },
  verificationIndicator: {
    backgroundColor: 'rgba(255, 171, 0, 0.15)',
    borderWidth: 1,
    borderColor: 'rgba(255, 171, 0, 0.4)',
  },
  verificationText: {
    color: '#FFAB00',
    fontSize: 10,
    fontWeight: '700',
  },
  indicatorText: {
    color: '#FFAB00',
    fontSize: 10,
  },
  scoreContainer: {
    alignItems: 'flex-end',
  },
  scoreLabel: {
    color: '#3A5268',
    fontSize: 10,
  },
  scoreValue: {
    color: '#00F2FF',
    fontSize: 20,
    fontWeight: 'bold',
  },
  scoreBreakdown: {
    marginTop: 4,
  },
  scoreBar: {
    height: 4,
    backgroundColor: '#1A2B3C',
    borderRadius: 2,
    flexDirection: 'row',
    overflow: 'hidden',
  },
  scoreSegment: {
    height: '100%',
  },
  severitySegment: {
    backgroundColor: '#00F2FF',
  },
  recurrenceSegment: {
    backgroundColor: '#FFAB00',
  },
  humanSegment: {
    backgroundColor: '#FF3B30',
  },
  scoreLegend: {
    marginTop: 4,
  },
  scoreLegendText: {
    color: '#3A5268',
    fontSize: 9,
  },
});
