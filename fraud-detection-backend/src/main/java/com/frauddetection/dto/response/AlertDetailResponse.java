package com.frauddetection.dto.response;

import com.fasterxml.jackson.annotation.JsonInclude;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.Instant;

/**
 * Full alert detail with nested transaction and analysis objects.
 * Used by GET /api/v1/alerts/{id}.
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class AlertDetailResponse {

    private String alertId;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String transactionId;
    private String severity;
    private String description;
    private String status;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String decision;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String notes;
    private Instant createdAt;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private Instant reviewedAt;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String reviewedBy;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private BigDecimal riskScore;
    @JsonInclude(JsonInclude.Include.ALWAYS)
    private String riskLevel;
    private TransactionDetailResponse transaction;
    private FraudAnalysisResponse analysis;
}