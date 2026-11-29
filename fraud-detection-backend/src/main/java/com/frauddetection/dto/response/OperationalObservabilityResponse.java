package com.frauddetection.dto.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;

/** Aggregated operational ML signals. Contains no transaction or user identifiers. */
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class OperationalObservabilityResponse {
    private Period period;
    private boolean dataAvailable;
    private long liveTransactionsReceived;
    private long liveTransactionsAnalyzed;
    private long liveTransactionsUnanalyzed;
    private BigDecimal analysisCoverage;

    private long coldStartTrue;
    private long coldStartFalse;
    private long coldStartUnknown;
    private long coldStartKnownDenominator;
    private BigDecimal coldStartRate;

    private long scoreObservations;
    private Map<String, Long> riskScoreHistogram;
    private Map<String, Long> riskBandCounts;
    private Map<String, Long> modelVersionCounts;
    private long analysesWithoutModelVersion;

    private long anomalyAlertKnown;
    private long anomalyAlertUnknown;
    private long fraudProbabilityAvailable;
    private long anomalyScoreAvailable;
    private long behavioralDeviationAvailable;
    private long riskScoreAvailable;

    private long alertsGenerated;
    private long alertsWithDecision;
    private long alertsWithoutDecision;
    private Map<String, Long> reviewDecisionCounts;
    private long followUpDecisions;
    private long terminalReviewDecisions;
    private BigDecimal alertReviewCoverage;
    private BigDecimal falsePositiveShareOfTerminalReviews;
    private BigDecimal populationPrevalence;
    private BigDecimal populationFalsePositiveRate;
    private Long matureLabelCount;
    private String labelMaturityStatus;
    private String scoreDriftStatus;
    private BigDecimal scoreDriftIndex;
    private String featureDriftStatus;
    private String calibrationDriftStatus;

    @Data
    @NoArgsConstructor
    @AllArgsConstructor
    @Builder
    public static class Period {
        private Instant from;
        private Instant to;
    }
}
