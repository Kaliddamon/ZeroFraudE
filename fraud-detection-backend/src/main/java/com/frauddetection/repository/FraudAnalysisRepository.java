package com.frauddetection.repository;

import com.frauddetection.domain.FraudAnalysis;
import com.frauddetection.domain.enums.RiskLevel;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface FraudAnalysisRepository extends JpaRepository<FraudAnalysis, UUID> {

    Optional<FraudAnalysis> findByTransactionId(UUID transactionId);

    boolean existsByTransactionId(UUID transactionId);

    /**
     * Count analyses by risk level within a time period (for dashboard risk distribution).
     */
    long countByRiskLevelAndAnalyzedAtBetween(RiskLevel riskLevel, Instant from, Instant to);

    /**
     * Count total analyses within a time period.
     */
    long countByAnalyzedAtBetween(Instant from, Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.isColdStart = true
            """)
    long countLiveColdStartTrue(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
            """)
    long countLiveAnalyses(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.isColdStart = false
            """)
    long countLiveColdStartFalse(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.isColdStart IS NULL
            """)
    long countLiveColdStartUnknown(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.anomalyAlert IS NOT NULL
            """)
    long countLiveAnomalyAlertKnown(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.anomalyAlert IS NULL
            """)
    long countLiveAnomalyAlertUnknown(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.fraudProbability IS NOT NULL
            """)
    long countLiveAnalysesWithFraudProbability(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.anomalyScore IS NOT NULL
            """)
    long countLiveAnalysesWithAnomalyScore(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.behavioralDeviation IS NOT NULL
            """)
    long countLiveAnalysesWithBehavioralDeviation(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.riskScore IS NOT NULL
            """)
    long countLiveAnalysesWithRiskScore(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND fa.riskLevel = :riskLevel
            """)
    long countLiveByRiskLevel(@Param("riskLevel") RiskLevel riskLevel,
                              @Param("from") Instant from,
                              @Param("to") Instant to);

    @Query("""
            SELECT fa.modelVersion, COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
            GROUP BY fa.modelVersion
            """)
    List<Object[]> countLiveByModelVersion(@Param("from") Instant from, @Param("to") Instant to);

    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa JOIN fa.transaction t
            WHERE t.dataProvenance = 'LIVE' AND fa.analyzedAt BETWEEN :from AND :to
              AND (fa.modelVersion IS NULL OR fa.modelVersion = '')
            """)
    long countLiveAnalysesWithoutModelVersion(@Param("from") Instant from, @Param("to") Instant to);

    @Query(value = """
            SELECT COALESCE(NULLIF(fa.model_version, ''), 'UNKNOWN') AS model_version,
                   COUNT(*) AS analyses,
                   COUNT(fa.risk_score) AS score_observations
            FROM fraud_analyses fa
            JOIN transactions t ON t.id = fa.transaction_id
            WHERE t.data_provenance = 'LIVE' AND fa.analyzed_at BETWEEN :from AND :to
            GROUP BY COALESCE(NULLIF(fa.model_version, ''), 'UNKNOWN')
            ORDER BY model_version
            """, nativeQuery = true)
    List<Object[]> liveModelVersionScoreCoverage(@Param("from") Instant from, @Param("to") Instant to);

    @Query(value = """
            SELECT CASE
                WHEN fa.risk_score < 0.1 THEN '0.0-0.1'
                WHEN fa.risk_score < 0.2 THEN '0.1-0.2'
                WHEN fa.risk_score < 0.3 THEN '0.2-0.3'
                WHEN fa.risk_score < 0.4 THEN '0.3-0.4'
                WHEN fa.risk_score < 0.5 THEN '0.4-0.5'
                WHEN fa.risk_score < 0.6 THEN '0.5-0.6'
                WHEN fa.risk_score < 0.7 THEN '0.6-0.7'
                WHEN fa.risk_score < 0.8 THEN '0.7-0.8'
                WHEN fa.risk_score < 0.9 THEN '0.8-0.9'
                ELSE '0.9-1.0'
            END AS score_bin, COUNT(*)
            FROM fraud_analyses fa
            JOIN transactions t ON t.id = fa.transaction_id
            WHERE t.data_provenance = 'LIVE' AND fa.analyzed_at BETWEEN :from AND :to
              AND fa.risk_score IS NOT NULL
            GROUP BY score_bin ORDER BY score_bin
            """, nativeQuery = true)
    List<Object[]> liveRiskScoreHistogram(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Average risk score within a time period.
     */
    @Query("SELECT COALESCE(AVG(fa.riskScore), 0) FROM FraudAnalysis fa WHERE fa.analyzedAt BETWEEN :from AND :to")
    BigDecimal findAverageRiskScoreBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count fraud detected (HIGH + CRITICAL) within a time period.
     */
    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa
            WHERE fa.riskLevel IN ('HIGH', 'CRITICAL')
              AND fa.analyzedAt BETWEEN :from AND :to
            """)
    long countFraudDetectedBetween(@Param("from") Instant from, @Param("to") Instant to);

    /**
     * Count analyses by risk level for a specific external user.
     */
    @Query("""
            SELECT COUNT(fa) FROM FraudAnalysis fa
            JOIN fa.transaction t
            WHERE t.externalUserId = :userId
              AND fa.riskLevel = :riskLevel
            """)
    long countByExternalUserIdAndRiskLevel(
            @Param("userId") String userId,
            @Param("riskLevel") RiskLevel riskLevel
    );
}
