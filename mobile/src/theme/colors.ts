/**
 * BAUKWELI Brand Colors — Dark Schema
 *
 * Centralized color palette derived from the BAUKWELI brand identity system.
 * All components should import from here instead of using hardcoded hex values.
 */

// ─── Brand Primaries ─────────────────────────────────────────
export const BAU_COBALT = '#1A2B3C';      // Stability · structure · borders
export const UKWELI_CYAN = '#00F2FF';      // Intelligence · accent · interactive
export const TRUTH_GREEN = '#00C853';      // Verified · success · synced
export const RISK_AMBER = '#FFAB00';       // Recurring issues · ghost tickets

// ─── Backgrounds ─────────────────────────────────────────────
export const BG_DEEP = '#0A1018';          // Deepest container background
export const BG_CARD = '#111B26';          // Card / surface background
export const BG_ELEVATED = '#162231';      // Elevated / hover surfaces

// ─── Text ────────────────────────────────────────────────────
export const TEXT_PRIMARY = '#E8EDF2';     // Primary text (headings, values)
export const TEXT_LIGHT = '#8FA3B8';       // Light secondary (descriptions)
export const TEXT_SECONDARY = '#5A7A94';   // Secondary text (labels)
export const TEXT_MUTED = '#3A5268';       // Muted text (hints, placeholders)

// ─── Semantic ────────────────────────────────────────────────
export const SUCCESS = TRUTH_GREEN;
export const WARNING = RISK_AMBER;
export const DANGER = '#FF3B30';           // Error / critical
export const CAUTION = '#FFD600';          // Medium risk / monitor
export const INFO = UKWELI_CYAN;

// ─── Borders ─────────────────────────────────────────────────
export const BORDER = BAU_COBALT;
export const BORDER_SUBTLE = '#0E1A26';    // Very subtle separator

// ─── Status Colors ───────────────────────────────────────────
export const STATUS_DETECTED = TEXT_SECONDARY;
export const STATUS_ASSIGNED = RISK_AMBER;
export const STATUS_INSPECTED = UKWELI_CYAN;
export const STATUS_RESOLVED = TRUTH_GREEN;

// ─── Risk Level Colors ───────────────────────────────────────
export const RISK_CRITICAL = DANGER;
export const RISK_HIGH = RISK_AMBER;
export const RISK_MEDIUM = CAUTION;
export const RISK_LOW = TRUTH_GREEN;

// ─── Category-Specific Accent ────────────────────────────────
export const CATEGORY_MOLD = DANGER;
export const CATEGORY_PLUMBING = UKWELI_CYAN;
export const CATEGORY_FIRE = '#FF6B35';
export const CATEGORY_HEATING = RISK_AMBER;
export const CATEGORY_ELECTRIC = CAUTION;

// ─── Interactive ─────────────────────────────────────────────
export const BUTTON_PRIMARY = UKWELI_CYAN;
export const BUTTON_PRIMARY_TEXT = BG_DEEP;
export const BUTTON_SECONDARY_BORDER = UKWELI_CYAN;
export const BUTTON_SECONDARY_TEXT = UKWELI_CYAN;
