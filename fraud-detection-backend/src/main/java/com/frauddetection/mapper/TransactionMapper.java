package com.frauddetection.mapper;

import com.frauddetection.domain.Transaction;
import com.frauddetection.dto.response.TransactionDetailResponse;
import com.frauddetection.dto.response.TransactionSummaryResponse;
import com.frauddetection.repository.UserRepository;

/**
 * Converts Transaction entities to DTOs.
 * Static utility methods �?" no state, no Spring bean needed.
 */
public final class TransactionMapper {

    private TransactionMapper() {
    }

    public static TransactionSummaryResponse toSummary(Transaction tx) {
        var builder = TransactionSummaryResponse.builder()
                .transactionId(tx.getId().toString())
                .externalUserId(tx.getExternalUserId())
                .amount(tx.getAmount())
                .timestamp(tx.getTimestamp())
                .country(tx.getCountry())
                .merchantId(tx.getMerchantId());

        if (tx.getFraudAnalysis() != null) {
            builder.riskLevel(tx.getFraudAnalysis().getRiskLevel().name())
                    .riskScore(tx.getFraudAnalysis().getRiskScore());
        }

        builder.analysisStatus(tx.getAnalysisStatus())
                .currency(tx.getCurrency());

        return builder.build();
    }

    public static TransactionDetailResponse toDetail(Transaction tx) {
        return toDetail(tx, null);
    }

    public static TransactionDetailResponse toDetail(Transaction tx, UserRepository userRepository) {
        var builder = TransactionDetailResponse.builder()
                .transactionId(tx.getId().toString())
                .externalUserId(tx.getExternalUserId())
                .amount(tx.getAmount())
                .timestamp(tx.getTimestamp())
                .country(tx.getCountry())
                .deviceId(tx.getDeviceId())
                .merchantId(tx.getMerchantId())
                .currency(tx.getCurrency())
                .analysisStatus(tx.getAnalysisStatus())
                .createdAt(tx.getCreatedAt());

        if (tx.getFraudAnalysis() != null) {
            if (userRepository != null) {
                builder.analysis(FraudAnalysisMapper.toResponse(tx.getFraudAnalysis(), userRepository));
            } else {
                builder.analysis(FraudAnalysisMapper.toResponse(tx.getFraudAnalysis()));
            }
        }

        return builder.build();
    }
}