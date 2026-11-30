package com.frauddetection.dto.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class DemoBatchResultItem {
    private int inputIndex;
    private int sequenceIndex;
    private String transactionId;
    private String status;
    private Double fraudProbability;
    private Double anomalyScore;
    private Double behavioralDeviation;
    private Boolean isColdStart;
    private Double metaScore;
    private Double riskScore;
    private String riskLevel;
    private Boolean anomalyAlert;
    private String error;
    private String message;
}