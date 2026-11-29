package com.frauddetection.repository;

import com.frauddetection.domain.Alert;
import com.frauddetection.domain.enums.AlertStatus;
import com.frauddetection.domain.enums.AlertDecision;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

@Repository
public interface AlertRepository extends JpaRepository<Alert, UUID> {

    /**
     * Filtered query for the Alert Center.
     * All filter parameters are optional — when null, they are ignored.
     */
    @Query("""
            SELECT DISTINCT a FROM Alert a
            LEFT JOIN FETCH a.fraudAnalysis fa
            LEFT JOIN FETCH fa.transaction
            WHERE (cast(:status as string) IS NULL OR a.status = :status)
              AND (cast(:severity as string) IS NULL OR a.severity = :severity)
              AND (cast(:from as timestamp) IS NULL OR a.createdAt >= :from)
              AND (cast(:to as timestamp) IS NULL OR a.createdAt <= :to)
            """)
    Page<Alert> findWithFilters(
            @Param("status") AlertStatus status,
            @Param("severity") String severity,
            @Param("from") Instant from,
            @Param("to") Instant to,
            Pageable pageable
    );

    /**
     * Count open alerts (for dashboard KPI).
     */
    long countByStatus(AlertStatus status);

    @Query("""
            SELECT COUNT(a) FROM Alert a JOIN a.fraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND t.timestamp BETWEEN :from AND :to
            """)
    long countLiveAlertsByTransactionTime(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(a) FROM Alert a JOIN a.fraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND t.timestamp BETWEEN :from AND :to
              AND a.decision IS NULL
            """)
    long countLiveAlertsWithoutDecisionByTransactionTime(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(a) FROM Alert a JOIN a.fraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND t.timestamp BETWEEN :from AND :to
              AND a.decision = :decision
            """)
    long countLiveAlertsByDecisionAndTransactionTime(@Param("decision") AlertDecision decision,
                                                  @Param("from") Instant from,
                                                  @Param("to") Instant to);

    /**
     * Check if an alert exists for a given transaction and status (e.g., OPEN).
     */
    @Query("""
            SELECT COUNT(a) > 0 FROM Alert a
            WHERE a.fraudAnalysis.transaction.id = :transactionId
              AND a.status = :status
            """)
    boolean existsByTransactionIdAndStatus(
            @Param("transactionId") UUID transactionId,
            @Param("status") AlertStatus status
    );

    /**
     * Sum transaction amounts of distinct LIVE transactions with FRAUD_CONFIRMED alert,
     * grouped by currency, using transaction timestamp (not reviewedAt).
     */
    @Query("""
            SELECT t.currency, COALESCE(SUM(DISTINCT t.amount), 0) FROM Alert a
            JOIN a.fraudAnalysis fa
            JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND a.decision = com.frauddetection.domain.enums.AlertDecision.FRAUD_CONFIRMED
              AND t.timestamp BETWEEN :from AND :to
            GROUP BY t.currency
            """)
    Map<String, BigDecimal> sumConfirmedFraudAmountByCurrencyBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count distinct LIVE transactions with FRAUD_CONFIRMED alert, by transaction timestamp.
     */
    @Query("""
            SELECT COUNT(DISTINCT t) FROM Alert a
            JOIN a.fraudAnalysis fa
            JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND a.decision = com.frauddetection.domain.enums.AlertDecision.FRAUD_CONFIRMED
              AND t.timestamp BETWEEN :from AND :to
            """)
    long countConfirmedFraudTransactionsBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count distinct LIVE transactions with FRAUD_CONFIRMED alert, by review timestamp.
     */
    @Query("""
            SELECT COUNT(DISTINCT t) FROM Alert a
            JOIN a.fraudAnalysis fa
            JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND a.decision = com.frauddetection.domain.enums.AlertDecision.FRAUD_CONFIRMED
              AND a.reviewedAt BETWEEN :from AND :to
            """)
    long countConfirmedFraudTransactionsReviewedBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count distinct LIVE transactions with any alert, by review timestamp.
     */
    @Query("""
            SELECT COUNT(DISTINCT t) FROM Alert a
            JOIN a.fraudAnalysis fa
            JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND a.reviewedAt BETWEEN :from AND :to
            """)
    long countAlertedTransactionsReviewedBetween(@Param("from") Instant from, @Param("to") Instant to);
}
