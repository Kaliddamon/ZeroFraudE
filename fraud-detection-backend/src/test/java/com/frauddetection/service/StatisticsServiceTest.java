package com.frauddetection.service;

import com.frauddetection.domain.enums.AlertStatus;
import com.frauddetection.domain.enums.RiskLevel;
import com.frauddetection.dto.response.DashboardStatisticsResponse;
import com.frauddetection.repository.AlertRepository;
import com.frauddetection.repository.FraudAnalysisRepository;
import com.frauddetection.repository.TransactionRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class StatisticsServiceTest {

    private TransactionRepository transactionRepository;
    private FraudAnalysisRepository fraudAnalysisRepository;
    private AlertRepository alertRepository;
    private StatisticsService statisticsService;

    @BeforeEach
    void setUp() {
        transactionRepository = mock(TransactionRepository.class);
        fraudAnalysisRepository = mock(FraudAnalysisRepository.class);
        alertRepository = mock(AlertRepository.class);
        statisticsService = new StatisticsService(transactionRepository, fraudAnalysisRepository, alertRepository);
    }

    @Test
    void getDashboardStatistics_shouldCalculateMetricsCorrectly() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        // Total LIVE transactions in period
        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(100L);
        // Analyzed LIVE transactions in period (timestamp-based)
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(90L);
        // Alerted LIVE transactions in period (distinct)
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(15L);
        // Confirmed fraud LIVE transactions (distinct, timestamp-based)
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(8L);
        // Reviewed-based metrics
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(6L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(12L);

        // Average risk score
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(new BigDecimal("0.2450"));

        // Risk distribution (analysis-based)
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(60L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(20L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(7L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(3L);

        // Open alerts
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(4L);

        // Amounts by currency (alerted transactions)
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("12500.00"), "EUR", new BigDecimal("8300.00")));
        // Confirmed fraud amounts by currency
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("9800.00"), "EUR", new BigDecimal("5400.00")));

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getTotalTransactions()).isEqualTo(100L);
        assertThat(stats.getAnalyzedTransactions()).isEqualTo(90L);
        assertThat(stats.getAlertedTransactions()).isEqualTo(15L);
        assertThat(stats.getFraudConfirmed()).isEqualTo(8L);

        // fraudRate = 8 / 90 = 0.0889
        assertThat(stats.getFraudRate()).isEqualByComparingTo(new BigDecimal("0.0889"));
        // alertRate = 15 / 90 = 0.1667
        assertThat(stats.getAlertRate()).isEqualByComparingTo(new BigDecimal("0.1667"));
        // analysisCoverage = 90 / 100 = 0.9000
        assertThat(stats.getAnalysisCoverage()).isEqualByComparingTo(new BigDecimal("0.9000"));
        // fraudRateByReviewDate = 6 / 12 = 0.5000
        assertThat(stats.getFraudRateByReviewDate()).isEqualByComparingTo(new BigDecimal("0.5000"));

        assertThat(stats.getAverageRiskScore()).isEqualTo(new BigDecimal("0.2450"));
        assertThat(stats.getOpenAlerts()).isEqualTo(4L);
        assertThat(stats.getRiskDistribution().get("LOW")).isEqualTo(60L);
        assertThat(stats.getRiskDistribution().get("CRITICAL")).isEqualTo(3L);
        assertThat(stats.getRiskTrend()).hasSize(7);

        // Amounts by currency
        assertThat(stats.getAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("12500.00"));
        assertThat(stats.getAmountsByCurrency().get("EUR")).isEqualByComparingTo(new BigDecimal("8300.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("9800.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("EUR")).isEqualByComparingTo(new BigDecimal("5400.00"));
    }

    @Test
    void getDashboardStatistics_shouldDefaultToLast24Hours_whenDatesAreNull() {
        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(0L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(0L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(BigDecimal.ZERO);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(Map.of());
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(Map.of());

        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(0L);

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(null, null);

        assertThat(stats.getTotalTransactions()).isEqualTo(0L);
        assertThat(stats.getAnalyzedTransactions()).isEqualTo(0L);
        assertThat(stats.getFraudRate()).isNull();
        assertThat(stats.getAlertRate()).isNull();
        assertThat(stats.getAnalysisCoverage()).isNull();
        assertThat(stats.getFraudRateByReviewDate()).isNull();
        assertThat(stats.getAmountsByCurrency()).isEmpty();
        assertThat(stats.getConfirmedFraudAmountsByCurrency()).isEmpty();
        assertThat(stats.getPeriod().getFrom()).isNotNull();
        assertThat(stats.getPeriod().getTo()).isNotNull();
        assertThat(stats.getRiskTrend()).hasSize(7);
    }

    // ── Escenarios específicos A1 ─────────────────────────────────────────

    @Test
    void multipleAlertsSameTransaction_shouldNotDuplicateAmounts() {
        // Una transacción con dos alertas FRAUD_CONFIRMED: debe contarse como 1 transacción
        // y su importe no debe duplicarse
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(1L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(1L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(1L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(new BigDecimal("0.5000"));
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(1L);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("1000.00")));
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("1000.00")));

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getTotalTransactions()).isEqualTo(1L);
        assertThat(stats.getAnalyzedTransactions()).isEqualTo(1L);
        assertThat(stats.getAlertedTransactions()).isEqualTo(1L);
        assertThat(stats.getFraudConfirmed()).isEqualTo(1L);
        assertThat(stats.getAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("1000.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("1000.00"));
    }

    @Test
    void multipleCurrencies_shouldGroupAmountsByCurrency() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(2L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(2L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(2L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(1L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(new BigDecimal("0.5000"));
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(1L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(1L);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("500.00"), "EUR", new BigDecimal("300.00")));
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("500.00")));

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("500.00"));
        assertThat(stats.getAmountsByCurrency().get("EUR")).isEqualByComparingTo(new BigDecimal("300.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("500.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("EUR")).isNull();
    }

    @Test
    void confirmedVsNonConfirmedAlerts_shouldOnlyCountConfirmed() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        // 2 transacciones alertadas, pero solo 1 con FRAUD_CONFIRMED
        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(2L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(2L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(2L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(2L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(new BigDecimal("0.3000"));
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(1L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(1L);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("2000.00")));
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("1000.00")));

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getAlertedTransactions()).isEqualTo(2L);
        assertThat(stats.getFraudConfirmed()).isEqualTo(1L);
        assertThat(stats.getFraudRate()).isEqualByComparingTo(new BigDecimal("0.5000"));
        assertThat(stats.getAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("2000.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("1000.00"));
    }

    @Test
    void differentCreationAndReviewDates_shouldUseCorrectTimestamp() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        // Transacción con timestamp ayer, pero alerta revisada hoy
        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(1L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(1L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(0L); // review es hoy, fuera de periodo
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(1L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(new BigDecimal("0.5000"));
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(1L);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("1000.00")));
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(
                Map.of("USD", new BigDecimal("1000.00")));

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        // fraudRate usa timestamp de transacción: 1/1 = 1.0
        assertThat(stats.getFraudRate()).isEqualByComparingTo(new BigDecimal("1.0000"));
        // fraudRateByReviewDate usa reviewed_at: 0/1 = 0.0 (la alerta fue revisada hoy, fuera del periodo)
        assertThat(stats.getFraudRateByReviewDate()).isEqualByComparingTo(new BigDecimal("0.0000"));
    }

    @Test
    void emptyPeriod_shouldReturnNullRates() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(0L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(0L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(BigDecimal.ZERO);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(Map.of());
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(Map.of());

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getFraudRate()).isNull();
        assertThat(stats.getAlertRate()).isNull();
        assertThat(stats.getAnalysisCoverage()).isNull();
        assertThat(stats.getFraudRateByReviewDate()).isNull();
        assertThat(stats.getAmountsByCurrency()).isEmpty();
        assertThat(stats.getConfirmedFraudAmountsByCurrency()).isEmpty();
    }

    @Test
    void demoAndUnknownData_shouldNotBeCounted() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, java.time.temporal.ChronoUnit.DAYS);

        // La consulta countAnalyzedTransactionsBetween ya filtra por provenance='LIVE',
        // por lo que transacciones DEMO/UNKNOWN no se cuentan
        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(5L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(0L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(BigDecimal.ZERO);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(0L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(Map.of());
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(Map.of());

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getTotalTransactions()).isEqualTo(5L);
        assertThat(stats.getAnalyzedTransactions()).isEqualTo(0L);
        assertThat(stats.getFraudRate()).isNull();
        assertThat(stats.getAlertRate()).isNull();
        // analysisCoverage = 0 / 5 = 0.0000 (no null, porque denominador es 5)
        assertThat(stats.getAnalysisCoverage()).isEqualByComparingTo(new BigDecimal("0.0000"));
    }

    @Test
    void nullCurrencyKey_shouldBeDroppedWithoutBreakingDashboardResponse() {
        Instant now = Instant.now();
        Instant yesterday = now.minus(1, ChronoUnit.DAYS);

        Map<String, BigDecimal> withNullKey = new java.util.LinkedHashMap<>();
        withNullKey.put(null, new BigDecimal("999.99"));
        withNullKey.put("USD", new BigDecimal("100.00"));

        when(transactionRepository.countByTimestampBetween(any(), any())).thenReturn(1L);
        when(transactionRepository.countAnalyzedTransactionsBetween(any(), any())).thenReturn(1L);
        when(transactionRepository.countAlertedTransactionsBetween(any(), any())).thenReturn(1L);
        when(alertRepository.countConfirmedFraudTransactionsBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countConfirmedFraudTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(alertRepository.countAlertedTransactionsReviewedBetween(any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.findAverageRiskScoreBetween(any(), any())).thenReturn(BigDecimal.ZERO);
        when(alertRepository.countByStatus(AlertStatus.OPEN)).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.LOW), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.MEDIUM), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.HIGH), any(), any())).thenReturn(0L);
        when(fraudAnalysisRepository.countByRiskLevelAndAnalyzedAtBetween(eq(RiskLevel.CRITICAL), any(), any())).thenReturn(1L);
        when(transactionRepository.sumAlertedAmountByCurrencyBetween(any(), any())).thenReturn(withNullKey);
        when(transactionRepository.sumConfirmedFraudAmountByCurrencyBetween(any(), any())).thenReturn(withNullKey);

        DashboardStatisticsResponse stats = statisticsService.getDashboardStatistics(yesterday, now);

        assertThat(stats.getAmountsByCurrency()).doesNotContainKey(null);
        assertThat(stats.getAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("100.00"));
        assertThat(stats.getConfirmedFraudAmountsByCurrency()).doesNotContainKey(null);
        assertThat(stats.getConfirmedFraudAmountsByCurrency().get("USD")).isEqualByComparingTo(new BigDecimal("100.00"));
    }
}