package com.frauddetection.dto;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import com.frauddetection.dto.response.AlertResponse;
import com.frauddetection.dto.response.AlertDetailResponse;
import com.frauddetection.dto.response.DashboardStatisticsResponse;
import com.frauddetection.dto.response.ErrorResponse;
import com.frauddetection.dto.response.FraudAnalysisResponse;
import com.frauddetection.dto.response.TransactionCreateResponse;
import com.frauddetection.dto.response.TransactionDetailResponse;
import com.frauddetection.dto.response.TransactionSummaryResponse;
import com.frauddetection.domain.enums.AlertStatus;
import com.frauddetection.domain.enums.AlertDecision;
import com.frauddetection.domain.enums.RiskLevel;
import org.junit.jupiter.api.Test;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Serialization/deserialization tests for API contracts (Stage C).
 * Verifies that nullable fields are emitted as null (not omitted),
 * optional fields are present when set, and unknown information is
 * represented as null rather than zero/false/empty string.
 */
class JsonContractTest {

    private final ObjectMapper om = new ObjectMapper().registerModule(new JavaTimeModule());

    private static final UUID UUID1 = UUID.fromString("a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11");
    private static final UUID UUID2 = UUID.fromString("b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22");

    // ── TransactionSummary ──────────────────────────────────────────────

    @Test
    void transactionSummary_withAnalysis_emitsRiskFields() throws Exception {
        TransactionSummaryResponse dto = TransactionSummaryResponse.builder()
                .transactionId(UUID1.toString())
                .externalUserId("usr_1001")
                .amount(new BigDecimal("2500.50"))
                .timestamp(Instant.parse("2023-01-01T10:00:00Z"))
                .country("USA")
                .merchantId("mch_05")
                .riskLevel(RiskLevel.CRITICAL.name())
                .riskScore(new BigDecimal("0.8700"))
                .analysisStatus("ANALYZED")
                .currency("USD")
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"riskLevel\":\"CRITICAL\"");
        assertThat(json).contains("\"riskScore\":0.87");
        assertThat(json).contains("\"analysisStatus\":\"ANALYZED\"");
        assertThat(json).contains("\"currency\":\"USD\"");
    }

    @Test
    void transactionSummary_withoutAnalysis_emitsNullRiskFields() throws Exception {
        TransactionSummaryResponse dto = TransactionSummaryResponse.builder()
                .transactionId(UUID1.toString())
                .externalUserId("usr_1001")
                .amount(new BigDecimal("15.00"))
                .timestamp(Instant.parse("2023-01-01T10:00:00Z"))
                .country("GBR")
                .merchantId("mch_12")
                .riskLevel(null)
                .riskScore(null)
                .analysisStatus("NOT_ANALYZED_UNKNOWN")
                .currency("GBP")
                .build();

        String json = om.writeValueAsString(dto);

        // Nullable fields must be present as null (not omitted)
        assertThat(json).contains("\"riskLevel\":null");
        assertThat(json).contains("\"riskScore\":null");
        assertThat(json).contains("\"analysisStatus\":\"NOT_ANALYZED_UNKNOWN\"");
        assertThat(json).contains("\"currency\":\"GBP\"");
    }

    // ── TransactionDetail ─────────────────────────────────────────────

    @Test
    void transactionDetail_withoutAnalysis_emitsAnalysisNull() throws Exception {
        TransactionDetailResponse dto = TransactionDetailResponse.builder()
                .transactionId(UUID1.toString())
                .externalUserId("usr_1001")
                .amount(new BigDecimal("15.00"))
                .timestamp(Instant.parse("2023-01-01T10:00:00Z"))
                .country("GBR")
                .deviceId("dev_882")
                .merchantId("mch_12")
                .currency("GBP")
                .analysisStatus("NOT_ANALYZED_UNKNOWN")
                .createdAt(Instant.parse("2023-01-01T10:00:00Z"))
                .analysis(null)
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"analysis\":null");
        assertThat(json).contains("\"analysisStatus\":\"NOT_ANALYZED_UNKNOWN\"");
        assertThat(json).contains("\"currency\":\"GBP\"");
    }

    // ── TransactionCreateResponse ─────────────────────────────────────

    @Test
    void transactionCreateResponse_withoutAnalysis_emitsAnalysisNull() throws Exception {
        TransactionCreateResponse dto = TransactionCreateResponse.builder()
                .transactionId(UUID1.toString())
                .status("PENDING_ANALYSIS")
                .analysis(null)
                .alertGenerated(false)
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"analysis\":null");
        assertThat(json).contains("\"status\":\"PENDING_ANALYSIS\"");
        assertThat(json).contains("\"alertGenerated\":false");
    }

    // ── FraudAnalysisResponse ─────────────────────────────────────────

    @Test
    void fraudAnalysisResponse_emitsNewMetadataFields() throws Exception {
        FraudAnalysisResponse dto = FraudAnalysisResponse.builder()
                .analysisId(UUID1.toString())
                .transactionId(UUID2.toString())
                .fraudProbability(new BigDecimal("0.8500"))
                .anomalyScore(new BigDecimal("0.9000"))
                .behavioralDeviation(new BigDecimal("0.8200"))
                .riskScore(new BigDecimal("0.8700"))
                .riskLevel(RiskLevel.CRITICAL.name())
                .explanations(List.of("Unusual amount", "High risk country"))
                .modelVersion("v1.0.0")
                .anomalyAlert(true)
                .isColdStart(false)
                .modelContractVersion("v2")
                .analyzedAt(Instant.parse("2023-01-01T10:00:00Z"))
                .analyzedBy("analyst@example.com")
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"anomalyAlert\":true");
        assertThat(json).contains("\"isColdStart\":false");
        assertThat(json).contains("\"modelContractVersion\":\"v2\"");
        assertThat(json).contains("\"analyzedBy\":\"analyst@example.com\"");
        assertThat(json).doesNotContain("\"analyzedId\"");
    }

    @Test
    void fraudAnalysisResponse_withNullMetadata_emitsNulls() throws Exception {
        FraudAnalysisResponse dto = FraudAnalysisResponse.builder()
                .analysisId(UUID1.toString())
                .transactionId(UUID2.toString())
                .fraudProbability(new BigDecimal("0.0500"))
                .anomalyScore(new BigDecimal("0.1000"))
                .behavioralDeviation(new BigDecimal("0.0800"))
                .riskScore(new BigDecimal("0.0600"))
                .riskLevel(RiskLevel.LOW.name())
                .explanations(List.of("Normal activity"))
                .modelVersion("v1.0.0")
                .anomalyAlert(null)
                .isColdStart(null)
                .modelContractVersion(null)
                .analyzedAt(Instant.parse("2023-01-01T10:00:00Z"))
                .analyzedBy(null)
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"anomalyAlert\":null");
        assertThat(json).contains("\"isColdStart\":null");
        assertThat(json).contains("\"modelContractVersion\":null");
        assertThat(json).contains("\"analyzedBy\":null");
    }

    // ── AlertResponse ─────────────────────────────────────────────────

    @Test
    void alertResponse_emitsRiskLevel() throws Exception {
        AlertResponse dto = AlertResponse.builder()
                .alertId(UUID1.toString())
                .transactionId(UUID2.toString())
                .severity("CRITICAL")
                .description("High risk transaction")
                .status(AlertStatus.OPEN.name())
                .decision(AlertDecision.FRAUD_CONFIRMED.name())
                .notes("Reviewed")
                .createdAt(Instant.parse("2023-01-01T10:00:00Z"))
                .riskScore(new BigDecimal("0.8700"))
                .riskLevel(RiskLevel.CRITICAL.name())
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"riskLevel\":\"CRITICAL\"");
        assertThat(json).contains("\"riskScore\":0.87");
    }

    // ── AlertDetailResponse ───────────────────────────────────────────

    @Test
    void alertDetailResponse_emitsTopLevelTransactionIdAndRiskScore() throws Exception {
        AlertDetailResponse dto = AlertDetailResponse.builder()
                .alertId(UUID1.toString())
                .transactionId(UUID2.toString())
                .severity("CRITICAL")
                .description("High risk transaction")
                .status(AlertStatus.OPEN.name())
                .decision(null)
                .notes(null)
                .createdAt(Instant.parse("2023-01-01T10:00:00Z"))
                .reviewedAt(null)
                .reviewedBy(null)
                .riskScore(new BigDecimal("0.8700"))
                .riskLevel(RiskLevel.CRITICAL.name())
                .transaction(null)
                .analysis(null)
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"transactionId\":\"" + UUID2 + "\"");
        assertThat(json).contains("\"riskScore\":0.87");
        assertThat(json).contains("\"riskLevel\":\"CRITICAL\"");
    }

    // ── ErrorResponse ─────────────────────────────────────────────────

    @Test
    void errorResponse_withValidationErrors_emitsDetailsAsArray() throws Exception {
        ErrorResponse.FieldError fe = ErrorResponse.FieldError.builder()
                .field("externalUserId")
                .rejectedValue("")
                .message("External user ID is required")
                .build();

        ErrorResponse dto = ErrorResponse.builder()
                .timestamp(Instant.parse("2023-01-01T10:00:00Z"))
                .status(400)
                .error("VALIDATION_ERROR")
                .message("The request contains invalid fields")
                .path("/api/v1/transactions")
                .requestId("req-123")
                .details(List.of(fe))
                .build();

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"details\":[{");
        assertThat(json).contains("\"field\":\"externalUserId\"");
        assertThat(json).contains("\"message\":\"External user ID is required\"");
        assertThat(json).contains("\"rejectedValue\":\"\"");
    }

    @Test
    void errorResponse_withoutDetails_emitsEmptyArrayNotNull() throws Exception {
        ErrorResponse dto = ErrorResponse.builder()
                .timestamp(Instant.parse("2023-01-01T10:00:00Z"))
                .status(500)
                .error("INTERNAL_ERROR")
                .message("Unexpected error")
                .path("/api/v1/transactions")
                .requestId(null)
                .build(); // details omitted → @Builder.Default → empty list

        String json = om.writeValueAsString(dto);

        assertThat(json).contains("\"details\":[]");
        assertThat(json).doesNotContain("\"details\":null");
    }
}
