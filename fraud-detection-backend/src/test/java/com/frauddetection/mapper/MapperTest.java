package com.frauddetection.mapper;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.frauddetection.domain.Alert;
import com.frauddetection.domain.FraudAnalysis;
import com.frauddetection.domain.Transaction;
import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.AlertStatus;
import com.frauddetection.domain.enums.RiskLevel;
import com.frauddetection.dto.response.AlertDetailResponse;
import com.frauddetection.dto.response.AlertResponse;
import com.frauddetection.dto.response.FraudAnalysisResponse;
import com.frauddetection.dto.response.TransactionCreateResponse;
import com.frauddetection.dto.response.TransactionDetailResponse;
import com.frauddetection.dto.response.TransactionSummaryResponse;
import com.frauddetection.repository.UserRepository;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class MapperTest {

    private final ObjectMapper objectMapper = new ObjectMapper().registerModule(new JavaTimeModule());

    @Test
    void testTransactionMapper() {
        UUID txId = UUID.randomUUID();
        Transaction tx = Transaction.builder()
                .id(txId)
                .externalUserId("U01")
                .amount(new BigDecimal("99.99"))
                .timestamp(Instant.now())
                .country("US")
                .deviceId("DEV-01")
                .merchantId("MERCH-01")
                .currency("USD")
                .createdAt(Instant.now())
                .build();

        TransactionSummaryResponse summaryWithoutAnalysis = TransactionMapper.toSummary(tx);
        assertThat(summaryWithoutAnalysis.getTransactionId()).isEqualTo(txId.toString());
        assertThat(summaryWithoutAnalysis.getRiskLevel()).isNull();

        FraudAnalysis analysis = FraudAnalysis.builder()
                .id(UUID.randomUUID())
                .transaction(tx)
                .riskLevel(RiskLevel.CRITICAL)
                .fraudProbability(new BigDecimal("0.89"))
                .riskScore(new BigDecimal("0.89"))
                .explanations(List.of("Suspicious high amount"))
                .build();
        tx.setFraudAnalysis(analysis);

        TransactionSummaryResponse summary = TransactionMapper.toSummary(tx);
        assertThat(summary.getRiskLevel()).isEqualTo("CRITICAL");
        assertThat(summary.getRiskScore()).isEqualTo(new BigDecimal("0.89"));

        TransactionDetailResponse detail = TransactionMapper.toDetail(tx);
        assertThat(detail.getTransactionId()).isEqualTo(txId.toString());
        assertThat(detail.getDeviceId()).isEqualTo("DEV-01");
        assertThat(detail.getAnalysis()).isNotNull();
    }

    @Test
    void testAlertMapper() {
        UUID txId = UUID.randomUUID();
        UUID alertId = UUID.randomUUID();
        UUID reviewerId = UUID.randomUUID();

        Transaction tx = Transaction.builder()
                .id(txId)
                .externalUserId("U01")
                .amount(new BigDecimal("99.99"))
                .timestamp(Instant.now())
                .country("US")
                .merchantId("MERCH-01")
                .build();

        FraudAnalysis analysis = FraudAnalysis.builder()
                .id(UUID.randomUUID())
                .transaction(tx)
                .riskLevel(RiskLevel.HIGH)
                .fraudProbability(new BigDecimal("0.75"))
                .riskScore(new BigDecimal("0.75"))
                .build();

        Alert alert = Alert.builder()
                .id(alertId)
                .fraudAnalysis(analysis)
                .severity("HIGH")
                .description("High risk alert")
                .status(AlertStatus.REVIEWED)
                .createdAt(Instant.now())
                .reviewedAt(Instant.now())
                .reviewedByUserId(reviewerId)
                .build();

        AlertResponse response = AlertMapper.toResponse(alert);
        assertThat(response.getAlertId()).isEqualTo(alertId.toString());
        assertThat(response.getSeverity()).isEqualTo("HIGH");
        assertThat(response.getStatus()).isEqualTo("REVIEWED");

        UserRepository userRepository = mock(UserRepository.class);
        User user = User.builder().id(reviewerId).email("analyst@fraude.com").build();
        when(userRepository.findById(reviewerId)).thenReturn(Optional.of(user));

        AlertDetailResponse detailResponse = AlertMapper.toDetailResponse(alert, userRepository);
        assertThat(detailResponse.getAlertId()).isEqualTo(alertId.toString());
        assertThat(detailResponse.getReviewedBy()).isEqualTo("analyst@fraude.com");
    }

    @Test
    void testAlertResponseIncludesRiskLevel() throws Exception {
        UUID txId = UUID.randomUUID();
        UUID alertId = UUID.randomUUID();

        Transaction tx = Transaction.builder()
                .id(txId)
                .externalUserId("U01")
                .amount(new BigDecimal("99.99"))
                .timestamp(Instant.now())
                .country("US")
                .merchantId("MERCH-01")
                .build();

        FraudAnalysis analysis = FraudAnalysis.builder()
                .id(UUID.randomUUID())
                .transaction(tx)
                .riskLevel(RiskLevel.CRITICAL)
                .fraudProbability(new BigDecimal("0.89"))
                .riskScore(new BigDecimal("0.89"))
                .build();

        Alert alert = Alert.builder()
                .id(alertId)
                .fraudAnalysis(analysis)
                .severity("CRITICAL")
                .description("Critical risk alert")
                .status(AlertStatus.OPEN)
                .createdAt(Instant.now())
                .build();

        AlertResponse response = AlertMapper.toResponse(alert);

        assertThat(response.getRiskLevel()).isEqualTo("CRITICAL");
        assertThat(response.getRiskScore()).isEqualTo(new BigDecimal("0.89"));

        // Serialización JSON debe incluir riskLevel
        String json = objectMapper.writeValueAsString(response);
        assertThat(json).contains("\"riskLevel\":\"CRITICAL\"");
        assertThat(json).contains("\"riskScore\":0.89");
    }

    @Test
    void testAlertDetailResponseIncludesTopLevelFields() throws Exception {
        UUID txId = UUID.randomUUID();
        UUID alertId = UUID.randomUUID();

        Transaction tx = Transaction.builder()
                .id(txId)
                .externalUserId("U01")
                .amount(new BigDecimal("99.99"))
                .timestamp(Instant.now())
                .country("US")
                .merchantId("MERCH-01")
                .build();

        FraudAnalysis analysis = FraudAnalysis.builder()
                .id(UUID.randomUUID())
                .transaction(tx)
                .riskLevel(RiskLevel.HIGH)
                .fraudProbability(new BigDecimal("0.75"))
                .riskScore(new BigDecimal("0.75"))
                .build();

        Alert alert = Alert.builder()
                .id(alertId)
                .fraudAnalysis(analysis)
                .severity("HIGH")
                .description("High risk alert")
                .status(AlertStatus.OPEN)
                .createdAt(Instant.now())
                .build();

        UserRepository userRepository = mock(UserRepository.class);
        AlertDetailResponse response = AlertMapper.toDetailResponse(alert, userRepository);

        assertThat(response.getTransactionId()).isEqualTo(txId.toString());
        assertThat(response.getRiskScore()).isEqualTo(new BigDecimal("0.75"));
        assertThat(response.getRiskLevel()).isEqualTo("HIGH");

        // Serialización JSON debe incluir los campos de nivel superior
        String json = objectMapper.writeValueAsString(response);
        assertThat(json).contains("\"transactionId\":\"" + txId.toString() + "\"");
        assertThat(json).contains("\"riskScore\":0.75");
        assertThat(json).contains("\"riskLevel\":\"HIGH\"");
    }

    @Test
    void testTransactionSummaryNullAnalysisStillIncludesRiskFields() throws Exception {
        UUID txId = UUID.randomUUID();

        Transaction tx = Transaction.builder()
                .id(txId)
                .externalUserId("U01")
                .amount(new BigDecimal("50.00"))
                .timestamp(Instant.now())
                .country("US")
                .merchantId("MERCH-01")
                .currency("USD")
                .analysisStatus("NOT_ANALYZED_UNKNOWN")
                .build();

        TransactionSummaryResponse response = TransactionMapper.toSummary(tx);

        assertThat(response.getAnalysisStatus()).isEqualTo("NOT_ANALYZED_UNKNOWN");
        assertThat(response.getCurrency()).isEqualTo("USD");
        // Con non_null y ALWAYS, los campos null se emiten como null
        String json = objectMapper.writeValueAsString(response);
        assertThat(json).contains("\"riskLevel\":null");
        assertThat(json).contains("\"riskScore\":null");
    }

    @Test
    void testFraudAnalysisResponseIncludesMLMetadata() throws Exception {
        UUID txId = UUID.randomUUID();
        UUID analysisId = UUID.randomUUID();

        Transaction tx = Transaction.builder()
                .id(txId)
                .externalUserId("U01")
                .amount(new BigDecimal("100.00"))
                .timestamp(Instant.now())
                .country("US")
                .deviceId("DEV-01")
                .merchantId("MERCH-01")
                .build();

        FraudAnalysis analysis = FraudAnalysis.builder()
                .id(analysisId)
                .transaction(tx)
                .fraudProbability(new BigDecimal("0.15"))
                .anomalyScore(new BigDecimal("0.80"))
                .behavioralDeviation(new BigDecimal("0.40"))
                .riskScore(new BigDecimal("0.15"))
                .riskLevel(RiskLevel.MEDIUM)
                .explanations(List.of("Normal transaction"))
                .modelVersion("3.0.0")
                .anomalyAlert(true)
                .isColdStart(false)
                .modelContractVersion("1.0")
                .analyzedByUserId(UUID.randomUUID())
                .build();

        UserRepository userRepository = mock(UserRepository.class);
        User user = User.builder().id(analysis.getAnalyzedByUserId()).email("analyst@fraude.com").build();
        when(userRepository.findById(analysis.getAnalyzedByUserId())).thenReturn(Optional.of(user));

        FraudAnalysisResponse response = FraudAnalysisMapper.toResponse(analysis, userRepository);

        assertThat(response.getAnomalyAlert()).isTrue();
        assertThat(response.getIsColdStart()).isFalse();
        assertThat(response.getModelContractVersion()).isEqualTo("1.0");
        assertThat(response.getAnalyzedBy()).isEqualTo("analyst@fraude.com");
    }

    @Test
    void testFraudAnalysisResponseAnalyzedByNormalizedToEmail() {
        UUID analysisId = UUID.randomUUID();
        UUID userId = UUID.randomUUID();

        Transaction tx = Transaction.builder()
                .id(UUID.randomUUID())
                .externalUserId("U01")
                .amount(new BigDecimal("100.00"))
                .timestamp(Instant.now())
                .country("US")
                .deviceId("DEV-01")
                .merchantId("MERCH-01")
                .build();

        FraudAnalysis analysis = FraudAnalysis.builder()
                .id(analysisId)
                .transaction(tx)
                .fraudProbability(new BigDecimal("0.15"))
                .anomalyScore(new BigDecimal("0.80"))
                .behavioralDeviation(new BigDecimal("0.40"))
                .riskScore(new BigDecimal("0.15"))
                .riskLevel(RiskLevel.MEDIUM)
                .explanations(List.of("Normal transaction"))
                .modelVersion("3.0.0")
                .anomalyAlert(false)
                .isColdStart(false)
                .modelContractVersion("1.0")
                .analyzedByUserId(userId)
                .build();

        UserRepository userRepository = mock(UserRepository.class);
        User user = User.builder().id(userId).email("analyst@fraude.com").build();
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));

        FraudAnalysisResponse response = FraudAnalysisMapper.toResponse(analysis, userRepository);

        assertThat(response.getAnalyzedBy()).isEqualTo("analyst@fraude.com");
    }

    @Test
    void testTransactionCreateResponseIncludesNullAnalysis() throws Exception {
        UUID txId = UUID.randomUUID();

        TransactionCreateResponse response = TransactionCreateResponse.builder()
                .transactionId(txId.toString())
                .status("PENDING_ANALYSIS")
                .analysis(null)
                .alertGenerated(false)
                .build();

        String json = objectMapper.writeValueAsString(response);
        assertThat(json).contains("\"analysis\":null");
        assertThat(json).contains("\"status\":\"PENDING_ANALYSIS\"");
        assertThat(json).contains("\"alertGenerated\":false");
    }
}
