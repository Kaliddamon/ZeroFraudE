package com.frauddetection.domain;

import jakarta.persistence.*;
import lombok.*;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

/**
 * E-commerce transaction received for fraud analysis.
 * The externalUserId identifies the e-commerce customer (not a system user).
 * A transaction may have 0 or 1 associated FraudAnalysis.
 */
@Entity
@Table(name = "transactions")
@EntityListeners(AuditingEntityListener.class)
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Transaction {

    @Id
    @Column(nullable = false, updatable = false)
    private UUID id;

    @Column(name = "external_user_id", nullable = false, length = 100)
    private String externalUserId;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal amount;

    @Column(nullable = false)
    private Instant timestamp;

    @Column(nullable = false, length = 3)
    private String country;

    @Column(name = "device_id", nullable = false, length = 100)
    private String deviceId;

    @Column(name = "merchant_id", nullable = false, length = 100)
    private String merchantId;

    @Column(length = 3)
    @Builder.Default
    private String currency = "USD";

    @Column(name = "data_provenance", nullable = false, length = 16)
    @Builder.Default
    private String dataProvenance = "UNKNOWN";

    @Column(name = "created_by_user_id")
    private UUID createdByUserId;

    @Column(name = "idempotency_key", length = 64)
    private String idempotencyKey;

    @Column(name = "request_hash", length = 64)
    private String requestHash;

    @Column(name = "analysis_status", nullable = false, length = 24)
    @Builder.Default
    private String analysisStatus = "NOT_ANALYZED_UNKNOWN";

    @Column(name = "analysis_attempted_at")
    private Instant analysisAttemptedAt;

    @Column(name = "processing_lease_expires_at")
    private Instant processingLeaseExpiresAt;

    @Column(name = "analysis_error", columnDefinition = "TEXT")
    private String analysisError;

    @Column(name = "analysis_retry_count", nullable = false)
    @Builder.Default
    private Integer analysisRetryCount = 0;

    @Version
    @Column(nullable = false)
    @Builder.Default
    private Long version = 0L;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @OneToOne(mappedBy = "transaction", fetch = FetchType.LAZY, cascade = CascadeType.ALL)
    private FraudAnalysis fraudAnalysis;

    @PrePersist
    public void prePersist() {
        if (id == null) {
            id = UUID.randomUUID();
        }
        if (currency == null) {
            currency = "USD";
        }
        if (dataProvenance == null) {
            dataProvenance = "UNKNOWN";
        }
        if (analysisStatus == null) {
            analysisStatus = "NOT_ANALYZED_UNKNOWN";
        }
        if (analysisRetryCount == null) {
            analysisRetryCount = 0;
        }
        if (version == null) {
            version = 0L;
        }
    }
}