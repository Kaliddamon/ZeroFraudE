package com.frauddetection.service;

import com.frauddetection.domain.enums.AlertDecision;
import com.frauddetection.domain.enums.RiskLevel;
import com.frauddetection.dto.response.OperationalObservabilityResponse;
import com.frauddetection.dto.response.OperationalObservabilityResponse.ModelVersionScoreCoverage;
import com.frauddetection.dto.response.OperationalObservabilityResponse.Period;
import com.frauddetection.repository.AlertRepository;
import com.frauddetection.repository.FraudAnalysisRepository;
import com.frauddetection.repository.TransactionRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Privacy-preserving aggregates over persisted LIVE traffic. A missing denominator
 * produces a null ratio/status, never a numeric zero masquerading as an observation.
 */
@Service
public class OperationalObservabilityService {
    private static final List<String> SCORE_BINS = List.of(
            "0.0-0.1", "0.1-0.2", "0.2-0.3", "0.3-0.4", "0.4-0.5",
            "0.5-0.6", "0.6-0.7", "0.7-0.8", "0.8-0.9", "0.9-1.0");

    private final TransactionRepository transactionRepository;
    private final FraudAnalysisRepository fraudAnalysisRepository;
    private final AlertRepository alertRepository;

    public OperationalObservabilityService(TransactionRepository transactionRepository,
                                           FraudAnalysisRepository fraudAnalysisRepository,
                                           AlertRepository alertRepository) {
        this.transactionRepository = transactionRepository;
        this.fraudAnalysisRepository = fraudAnalysisRepository;
        this.alertRepository = alertRepository;
    }

    @Transactional(readOnly = true)
    public OperationalObservabilityResponse getOperationalObservability(Instant from, Instant to) {
        if (from == null || to == null) {
            to = Instant.now();
            from = to.minusSeconds(86_400);
        }

        long received = transactionRepository.countByTimestampBetween(from, to);
        long analyzed = transactionRepository.countAnalyzedTransactionsBetween(from, to);
        long unanalyzed = Math.max(0L, received - analyzed);
        boolean available = received > 0 || analyzed > 0;

        long analyzedLive = fraudAnalysisRepository.countLiveAnalyses(from, to);
        long coldTrue = fraudAnalysisRepository.countLiveColdStartTrue(from, to);
        long coldFalse = fraudAnalysisRepository.countLiveColdStartFalse(from, to);
        long coldUnknown = Math.max(fraudAnalysisRepository.countLiveColdStartUnknown(from, to), analyzedLive - coldTrue - coldFalse);
        long coldKnown = coldTrue + coldFalse;

        long anomalyKnown = fraudAnalysisRepository.countLiveAnomalyAlertKnown(from, to);
        long anomalyUnknown = Math.max(fraudAnalysisRepository.countLiveAnomalyAlertUnknown(from, to), analyzedLive - fraudAnalysisRepository.countLiveAnomalyAlertKnown(from, to));
        long fraudProbabilityAvailable = fraudAnalysisRepository.countLiveAnalysesWithFraudProbability(from, to);
        long anomalyScoreAvailable = fraudAnalysisRepository.countLiveAnalysesWithAnomalyScore(from, to);
        long behavioralAvailable = fraudAnalysisRepository.countLiveAnalysesWithBehavioralDeviation(from, to);
        long riskScoreAvailable = fraudAnalysisRepository.countLiveAnalysesWithRiskScore(from, to);

        long scoreObservations = fraudAnalysisRepository.countLiveAnalysesWithRiskScore(from, to);
        Map<String, Long> scoreHistogram = scoreObservations == 0 ? null : scoreHistogram(from, to);
        Map<String, Long> riskBands = available ? riskBands(from, to) : null;
        Map<String, Long> modelVersions = available ? modelVersions(from, to) : null;
        Map<String, ModelVersionScoreCoverage> modelVersionScoreCoverage =
                available ? modelVersionScoreCoverage(from, to) : null;
        // Población candidata observada; la cobertura real de etiquetas maduras no existe en el esquema persistido.
        Long matureLabelCandidateCount = available ? received : null;

        long alerts = alertRepository.countLiveAlertsByTransactionTime(from, to);
        long confirmedFraud = alertRepository.countLiveAlertsByDecisionAndTransactionTime(AlertDecision.FRAUD_CONFIRMED, from, to);
        long falsePositive = alertRepository.countLiveAlertsByDecisionAndTransactionTime(AlertDecision.FALSE_POSITIVE, from, to);
        long followUp = alertRepository.countLiveAlertsByDecisionAndTransactionTime(AlertDecision.REQUIRES_FOLLOWUP, from, to);
        long reviewed = confirmedFraud + falsePositive + followUp;
        long noDecision = Math.max(0L, alerts - reviewed);
        long terminal = confirmedFraud + falsePositive;

        Map<String, Long> decisions = available ? new LinkedHashMap<>() : null;
        if (decisions != null) {
            decisions.put(AlertDecision.FRAUD_CONFIRMED.name(), confirmedFraud);
            decisions.put(AlertDecision.FALSE_POSITIVE.name(), falsePositive);
            decisions.put(AlertDecision.REQUIRES_FOLLOWUP.name(), followUp);
            decisions.put("NO_DECISION", noDecision);
        }

        return OperationalObservabilityResponse.builder()
                .period(Period.builder().from(from).to(to).build())
                .dataAvailable(available)
                .liveTransactionsReceived(received)
                .liveTransactionsAnalyzed(analyzed)
                .liveTransactionsUnanalyzed(unanalyzed)
                .analysisCoverage(ratio(analyzed, received))
                .coldStartTrue(coldTrue)
                .coldStartFalse(coldFalse)
                .coldStartUnknown(coldUnknown)
                .coldStartKnownDenominator(coldKnown)
                .coldStartRate(ratio(coldTrue, coldKnown))
                .scoreObservations(scoreObservations)
                .riskScoreHistogram(scoreHistogram)
                .riskBandCounts(riskBands)
                .modelVersionCounts(modelVersions)
                .analysesWithoutModelVersion(fraudAnalysisRepository.countLiveAnalysesWithoutModelVersion(from, to))
                .modelVersionScoreCoverage(modelVersionScoreCoverage)
                .anomalyAlertKnown(anomalyKnown)
                .anomalyAlertUnknown(anomalyUnknown)
                .fraudProbabilityAvailable(fraudProbabilityAvailable)
                .anomalyScoreAvailable(anomalyScoreAvailable)
                .behavioralDeviationAvailable(behavioralAvailable)
                .riskScoreAvailable(riskScoreAvailable)
                .alertsGenerated(alerts)
                .alertsWithDecision(reviewed)
                .alertsWithoutDecision(noDecision)
                .reviewDecisionCounts(decisions)
                .followUpDecisions(followUp)
                .terminalReviewDecisions(terminal)
                .alertReviewCoverage(ratio(reviewed, alerts))
                .falsePositiveShareOfTerminalReviews(ratio(falsePositive, terminal))
                .populationPrevalence(null)
                .populationFalsePositiveRate(null)
                .matureLabelCandidateCount(matureLabelCandidateCount)
                .matureLabelCount(null)
                .matureLabelCoverage(null)
                .labelMaturityStatus("NO_CALCULADA: la decision del analista cubre alertas, no toda la población; no hay campo ni regla de etiqueta madura en el esquema persistido. La población candidata son las transacciones LIVE recibidas en el periodo.")
                .scoreDriftStatus(scoreObservations == 0 ? "SIN_DATOS" : "DISTRIBUCION_DISPONIBLE; falta baseline aprobado para PSI.")
                .scoreDriftIndex(null)
                .featureDriftStatus("NO_CALCULABLE: el esquema persistido no guarda las features de entrada.")
                .featureCoverageStatus("NO_CALCULABLE: sin features persistidas no hay cobertura de entradas por versión de modelo; no se devuelve cero.")
                .calibrationDriftStatus("NO_CALCULABLE: solo se calcularía con etiquetas maduras representativas; no existen para tráfico no alertado.")
                .build();
    }

    private Map<String, Long> riskBands(Instant from, Instant to) {
        Map<String, Long> result = new LinkedHashMap<>();
        for (RiskLevel level : RiskLevel.values()) {
            result.put(level.name(), fraudAnalysisRepository.countLiveByRiskLevel(level, from, to));
        }
        return result;
    }

    private Map<String, Long> modelVersions(Instant from, Instant to) {
        Map<String, Long> result = new LinkedHashMap<>();
        for (Object[] row : fraudAnalysisRepository.countLiveByModelVersion(from, to)) {
            result.put((String) row[0], ((Number) row[1]).longValue());
        }
        return result;
    }

    private Map<String, ModelVersionScoreCoverage> modelVersionScoreCoverage(Instant from, Instant to) {
        Map<String, ModelVersionScoreCoverage> result = new LinkedHashMap<>();
        for (Object[] row : fraudAnalysisRepository.liveModelVersionScoreCoverage(from, to)) {
            long analyses = ((Number) row[1]).longValue();
            long observations = ((Number) row[2]).longValue();
            result.put((String) row[0], ModelVersionScoreCoverage.builder()
                    .analyses(analyses)
                    .scoreObservations(observations)
                    .scoreCoverage(ratio(observations, analyses))
                    .build());
        }
        return result;
    }

    private Map<String, Long> scoreHistogram(Instant from, Instant to) {
        Map<String, Long> result = new LinkedHashMap<>();
        for (String bin : SCORE_BINS) result.put(bin, 0L);
        for (Object[] row : fraudAnalysisRepository.liveRiskScoreHistogram(from, to)) {
            result.put((String) row[0], ((Number) row[1]).longValue());
        }
        return result;
    }

    private static BigDecimal ratio(long numerator, long denominator) {
        return denominator > 0
                ? BigDecimal.valueOf(numerator).divide(BigDecimal.valueOf(denominator), 6, RoundingMode.HALF_UP)
                : null;
    }
}
