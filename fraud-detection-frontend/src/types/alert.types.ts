import type { RiskLevel, AlertStatus, AlertSeverity, PaginationParams } from './api.types';

// ── Alert Decisions ───────────────────────────────────────────────────────────

export type AlertDecision = 'FRAUD_CONFIRMED' | 'FALSE_POSITIVE' | 'REQUIRES_FOLLOWUP';

// ── Alert Types ───────────────────────────────────────────────────────────────

export interface Alert {
  alertId: string;
  transactionId: string;
  severity: AlertSeverity;
  description: string;
  status: AlertStatus;
  decision?: AlertDecision;
  notes?: string;
  createdAt: string;
  riskScore: number;
  riskLevel?: RiskLevel;
  reviewedAt?: string;
  reviewedBy?: string;
}

export interface AlertDetail extends Alert {
  transaction: import('./transaction.types').TransactionDetail;
}

export interface AlertReviewResponse {
  alertId: string;
  status: AlertStatus;
  decision: AlertDecision;
  reviewedAt: string;
  reviewedBy: string;
  notes?: string;
}

export interface AlertFilters extends PaginationParams {
  status?: AlertStatus;
  severity?: AlertSeverity;
  from?: string;
  to?: string;
}

export interface ReviewAlertRequest {
  decision: AlertDecision;
  notes?: string;
}

export interface CreateAlertRequest {
  transactionId: string;
  severity: 'HIGH' | 'CRITICAL';
  description: string;
}

export interface CreateAlertResponse {
  alertId: string;
  transactionId: string;
  severity: AlertSeverity;
  description: string;
  status: AlertStatus;
  createdAt: string;
  riskScore: number;
}

// ── Dashboard Statistics ──────────────────────────────────────────────────────

export interface DashboardStatistics {
  period: {
    from: string;
    to: string;
  };
  totalTransactions: number;
  analyzedTransactions: number;
  alertedTransactions?: number;
  fraudConfirmed?: number;
  fraudRate: number | null;
  fraudRateByReviewDate?: number | null;
  alertRate?: number | null;
  averageRiskScore: number;
  riskDistribution: Record<RiskLevel, number>;
  openAlerts: number;
  riskTrend: Array<{
    date: string;
    high: number;
    medium: number;
    low: number;
  }>;
  amountsByCurrency?: Record<string, number>;
  confirmedFraudAmountsByCurrency?: Record<string, number>;
  analysisCoverage?: number | null;
  fraudDetected?: number;
  protectedCapital?: number;
  amountAtRisk?: number;
}

// ── User Behavior ─────────────────────────────────────────────────────────────

export interface UserBehavior {
  externalUserId: string;
  transactionCount: number;
  averageAmount: number;
  typicalHourRange: string;
  typicalCountries: string[];
  knownDevices: string[];
  topMerchants: string[];
  lastActivityAt: string;
  riskSummary: {
    totalHighRisk: number;
    totalMediumRisk: number;
    fraudConfirmed: number;
  };
}
