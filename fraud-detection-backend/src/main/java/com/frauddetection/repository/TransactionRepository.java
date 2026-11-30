package com.frauddetection.repository;

import com.frauddetection.domain.Transaction;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.frauddetection.domain.enums.AlertDecision;

@Repository
public interface TransactionRepository extends JpaRepository<Transaction, UUID> {

    Page<Transaction> findByExternalUserId(String externalUserId, Pageable pageable);

    /**
     * Dynamic filtered query for the Transaction Explorer.
     * All filter parameters are optional — when null, they are ignored.
     *
     * NOTE: Does NOT use JOIN FETCH with Pageable to avoid Hibernate in-memory pagination.
     * FraudAnalysis is loaded via @EntityGraph after pagination.
     */
    @Query(value = """
            SELECT t FROM Transaction t
            LEFT JOIN t.fraudAnalysis fa
            WHERE (cast(:externalUserId as string) IS NULL OR t.externalUserId = :externalUserId)
              AND (cast(:country as string) IS NULL OR t.country = :country)
              AND (cast(:from as timestamp) IS NULL OR t.timestamp >= :from)
              AND (cast(:to as timestamp) IS NULL OR t.timestamp <= :to)
              AND (cast(:minAmount as BigDecimal) IS NULL OR t.amount >= :minAmount)
              AND (cast(:maxAmount as BigDecimal) IS NULL OR t.amount <= :maxAmount)
              AND (cast(:riskLevel as string) IS NULL OR fa.riskLevel = :riskLevel)
            """,
            countQuery = """
            SELECT COUNT(t) FROM Transaction t
            LEFT JOIN t.fraudAnalysis fa
            WHERE (cast(:externalUserId as string) IS NULL OR t.externalUserId = :externalUserId)
              AND (cast(:country as string) IS NULL OR t.country = :country)
              AND (cast(:from as timestamp) IS NULL OR t.timestamp >= :from)
              AND (cast(:to as timestamp) IS NULL OR t.timestamp <= :to)
              AND (cast(:minAmount as BigDecimal) IS NULL OR t.amount >= :minAmount)
              AND (cast(:maxAmount as BigDecimal) IS NULL OR t.amount <= :maxAmount)
              AND (cast(:riskLevel as string) IS NULL OR fa.riskLevel = :riskLevel)
            """)
    @EntityGraph(attributePaths = {"fraudAnalysis"})
    Page<Transaction> findWithFilters(
            @Param("externalUserId") String externalUserId,
            @Param("country") String country,
            @Param("from") Instant from,
            @Param("to") Instant to,
            @Param("minAmount") BigDecimal minAmount,
            @Param("maxAmount") BigDecimal maxAmount,
            @Param("riskLevel") com.frauddetection.domain.enums.RiskLevel riskLevel,
            Pageable pageable
    );


    /**
     * Count LIVE transactions within a time period (for dashboard statistics).
     * Filters out DEMO/SYNTHETIC data to avoid mixing operational with demo data.
     */
    @Query("""
            SELECT COUNT(t) FROM Transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND t.timestamp BETWEEN :from AND :to
            """)
    long countByTimestampBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count analyzed LIVE transactions within a time period (by transaction timestamp).
     */
    @Query("""
            SELECT COUNT(DISTINCT t) FROM Transaction t
            JOIN t.fraudAnalysis fa
            WHERE t.dataProvenance = 'LIVE'
              AND t.analysisStatus = 'ANALYZED'
              AND t.timestamp BETWEEN :from AND :to
            """)
    long countAnalyzedTransactionsBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count distinct LIVE transactions with at least one alert within a time period (by transaction timestamp).
     */
    @Query("""
            SELECT COUNT(DISTINCT t) FROM Transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND t.timestamp BETWEEN :from AND :to
              AND EXISTS (SELECT 1 FROM Alert a WHERE a.fraudAnalysis.transaction.id = t.id)
            """)
    long countAlertedTransactionsBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Sum amounts of distinct LIVE alerted transactions grouped by currency within a time period.
     */
    @Query("""
            SELECT t.currency, COALESCE(SUM(DISTINCT t.amount), 0) FROM Transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND t.timestamp BETWEEN :from AND :to
              AND EXISTS (SELECT 1 FROM Alert a WHERE a.fraudAnalysis.transaction.id = t.id)
            GROUP BY t.currency
            """)
    Map<String, BigDecimal> sumAlertedAmountByCurrencyBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Sum amounts of distinct LIVE transactions with FRAUD_CONFIRMED alert grouped by currency within a time period.
     */
    @Query("""
            SELECT t.currency, COALESCE(SUM(DISTINCT t.amount), 0) FROM Transaction t
            WHERE t.dataProvenance = 'LIVE'
              AND t.timestamp BETWEEN :from AND :to
              AND EXISTS (
                  SELECT 1 FROM Alert a
                  WHERE a.fraudAnalysis.transaction.id = t.id
                    AND a.decision = com.frauddetection.domain.enums.AlertDecision.FRAUD_CONFIRMED
              )
            GROUP BY t.currency
            """)
    Map<String, BigDecimal> sumConfirmedFraudAmountByCurrencyBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Find distinct countries used by an external user.
     */
    @Query("SELECT DISTINCT t.country FROM Transaction t WHERE t.externalUserId = :userId")
    List<String> findDistinctCountriesByExternalUserId(@Param("userId") String userId);

    /**
     * Find distinct devices used by an external user.
     */
    @Query("SELECT DISTINCT t.deviceId FROM Transaction t WHERE t.externalUserId = :userId")
    List<String> findDistinctDevicesByExternalUserId(@Param("userId") String userId);

    /**
     * Find top merchants for an external user.
     */
    @Query("""
            SELECT t.merchantId FROM Transaction t
            WHERE t.externalUserId = :userId
            GROUP BY t.merchantId
            ORDER BY COUNT(t) DESC
            """)
    List<String> findTopMerchantsByExternalUserId(@Param("userId") String userId, Pageable pageable);

    /**
     * Average transaction amount for a user.
     */
    @Query("SELECT COALESCE(AVG(t.amount), 0) FROM Transaction t WHERE t.externalUserId = :userId")
    BigDecimal findAverageAmountByExternalUserId(@Param("userId") String userId);

    /**
     * Count transactions for a user.
     */
    long countByExternalUserId(String externalUserId);

    /**
     * Check if a user has any transactions.
     */
    boolean existsByExternalUserId(String externalUserId);

    /**
     * Find a transaction by idempotency key and creator (for replay).
     */
    java.util.Optional<Transaction> findByIdempotencyKeyAndCreatedByUserId(String idempotencyKey, UUID createdByUserId);

    /**
     * Find transactions with PENDING status and expired lease (for reaper).
     */
    @Query("SELECT t FROM Transaction t WHERE t.analysisStatus = 'PENDING' AND t.processingLeaseExpiresAt < :now")
    List<Transaction> findPendingWithExpiredLease(@Param("now") Instant now);

    /**
     * Find transactions with PROCESSING status and expired lease (for reaper).
     */
    @Query("SELECT t FROM Transaction t WHERE t.analysisStatus = 'PROCESSING' AND t.processingLeaseExpiresAt < :now")
    List<Transaction> findProcessingWithExpiredLease(@Param("now") Instant now);

    /**
     * Find the most recent transaction timestamp for a user.
     */
    @Query("SELECT MAX(t.timestamp) FROM Transaction t WHERE t.externalUserId = :userId")
    Instant findLastTransactionTimestampByExternalUserId(@Param("userId") String userId);
}
