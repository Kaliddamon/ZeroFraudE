package com.frauddetection.service;

import com.frauddetection.domain.enums.AlertDecision;
import com.frauddetection.domain.enums.AlertStatus;
import com.frauddetection.domain.enums.RiskLevel;
import com.frauddetection.dto.response.DashboardStatisticsResponse;
import com.frauddetection.dto.response.DashboardStatisticsResponse.PeriodInfo;
import com.frauddetection.dto.response.DashboardStatisticsResponse.RiskTrendEntry;
import com.frauddetection.repository.AlertRepository;
import com.frauddetection.repository.FraudAnalysisRepository;
import com.frauddetection.repository.TransactionRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.*;

/**
 * Aggregated statistics for the Frontend dashboard.
 * Per TDD §27: single endpoint returns all KPIs to minimize Frontend API calls.
 */
@Service
public class StatisticsService {

    private final TransactionRepository transactionRepository;
    private final FraudAnalysisRepository fraudAnalysisRepository;
    private final AlertRepository alertRepository;

    public StatisticsService(TransactionRepository transactionRepository,
                              FraudAnalysisRepository fraudAnalysisRepository,
                              AlertRepository alertRepository) {
        this.transactionRepository = transactionRepository;
        this.fraudAnalysisRepository = fraudAnalysisRepository;
        this.alertRepository = alertRepository;
    }

    @Transactional(readOnly = true)
    public DashboardStatisticsResponse getDashboardStatistics(Instant from, Instant to) {
        // Default: last 24 hours
        if (from == null || to == null) {
            to = Instant.now();
            from = to.minusSeconds(86400);
        }

        long totalTransactions = transactionRepository.countByTimestampBetween(from, to);
        long analyzedTransactions = transactionRepository.countAnalyzedTransactionsBetween(from, to);
        long alertedTransactions = transactionRepository.countAlertedTransactionsBetween(from, to);
        long fraudConfirmed = alertRepository.countConfirmedFraudTransactionsBetween(from, to);

        BigDecimal fraudRate = analyzedTransactions > 0
                ? BigDecimal.valueOf(fraudConfirmed)
                        .divide(BigDecimal.valueOf(analyzedTransactions), 4, RoundingMode.HALF_UP)
                : null;

        BigDecimal alertRate = analyzedTransactions > 0
                ? BigDecimal.valueOf(alertedTransactions)
                        .divide(BigDecimal.valueOf(analyzedTransactions), 4, RoundingMode.HALF_UP)
                : null;

        BigDecimal analysisCoverage = totalTransactions > 0
                ? BigDecimal.valueOf(analyzedTransactions)
                        .divide(BigDecimal.valueOf(totalTransactions), 4, RoundingMode.HALF_UP)
                : null;

        BigDecimal fraudRateByReviewDate = computeFraudRateByReviewDate(from, to);

        BigDecimal averageRiskScore = fraudAnalysisRepository.findAverageRiskScoreBetween(from, to);

        Map<String, Long> riskDistribution = new LinkedHashMap<>();
        for (RiskLevel level : RiskLevel.values()) {
            long count = fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(level, from, to);
            riskDistribution.put(level.name(), count);
        }

        long openAlerts = alertRepository.countByStatus(AlertStatus.OPEN);
        List<RiskTrendEntry> riskTrend = buildRiskTrend(from, to);

        Map<String, BigDecimal> amountsByCurrency = sanitize(transactionRepository.sumAlertedAmountByCurrencyBetween(from, to));
        Map<String, BigDecimal> confirmedFraudAmountsByCurrency = sanitize(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(from, to));

        return DashboardStatisticsResponse.builder()
                .period(PeriodInfo.builder().from(from).to(to).build())
                .totalTransactions(totalTransactions)
                .analyzedTransactions(analyzedTransactions)
                .alertedTransactions(alertedTransactions)
                .fraudConfirmed(fraudConfirmed)
                .fraudRate(fraudRate)
                .fraudRateByReviewDate(fraudRateByReviewDate)
                .alertRate(alertRate)
                .averageRiskScore(averageRiskScore)
                .riskDistribution(riskDistribution)
                .openAlerts(openAlerts)
                .riskTrend(riskTrend)
                .amountsByCurrency(amountsByCurrency)
                .confirmedFraudAmountsByCurrency(confirmedFraudAmountsByCurrency)
                .analysisCoverage(analysisCoverage)
                .build();
    }

    /**
     * Computes fraud rate by review date: confirmed frauds reviewed in [from,to)
     * divided by analyzed transactions reviewed in [from,to).
     * This is a separate metric from fraudRate (which uses transaction timestamp).
     */
    private BigDecimal computeFraudRateByReviewDate(Instant from, Instant to) {
        Long confirmedReviewed = alertRepository.countConfirmedFraudTransactionsReviewedBetween(from, to);
        Long analyzedReviewed = alertRepository.countAlertedTransactionsReviewedBetween(from, to);

        if (analyzedReviewed == null || analyzedReviewed == 0) {
            return null;
        }
        return BigDecimal.valueOf(confirmedReviewed != null ? confirmedReviewed : 0L)
                .divide(BigDecimal.valueOf(analyzedReviewed), 4, RoundingMode.HALF_UP);
    }

    private List<RiskTrendEntry> buildRiskTrend(Instant from, Instant to) {
        List<RiskTrendEntry> trend = new ArrayList<>();
        LocalDate endDate = LocalDate.ofInstant(to, ZoneOffset.UTC);
        LocalDate startDate = from != null
                ? LocalDate.ofInstant(from, ZoneOffset.UTC)
                : endDate.minusDays(6);

        // If requested window is narrower than 7 days, guarantee 7 days ending at endDate
        if (startDate.isAfter(endDate.minusDays(6))) {
            startDate = endDate.minusDays(6);
        }

        for (LocalDate date = startDate; !date.isAfter(endDate); date = date.plusDays(1)) {
            Instant dayStart = date.atStartOfDay(ZoneOffset.UTC).toInstant();
            Instant dayEnd = date.plusDays(1).atStartOfDay(ZoneOffset.UTC).toInstant();

            long high = fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(RiskLevel.HIGH, dayStart, dayEnd)
                    + fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(RiskLevel.CRITICAL, dayStart, dayEnd);
            long medium = fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(RiskLevel.MEDIUM, dayStart, dayEnd);
            long low = fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(RiskLevel.LOW, dayStart, dayEnd);

            trend.add(RiskTrendEntry.builder()
                    .date(date.toString())
                    .high(high)
                    .medium(medium)
                    .low(low)
                    .build());
        }

        return trend;
    }

    /**
     * Normalizes aggregation maps whose grouping key may be null (e.g. transactions
     * without currency). A null key would otherwise be serialized into the JSON
     * response and break the dashboard contract.
     */
    private static Map<String, BigDecimal> sanitize(Map<?, ?> origen) {
        Map<String, BigDecimal> destino = new LinkedHashMap<>();
        if (origen != null) {
            origen.forEach((clave, valor) -> {
                if (clave != null && valor != null) {
                    destino.put(clave.toString(), new BigDecimal(valor.toString()));
                }
            });
        }
        return destino;
    }
}
