package com.frauddetection.ml.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class MLBatchResultItem {
    @JsonProperty("input_index")
    private Integer inputIndex;

    @JsonProperty("sequence_index")
    private Integer sequenceIndex;

    @JsonProperty("transaction_id")
    private String transactionId;

    @JsonProperty("status")
    private String status;

    @JsonProperty("fraud_probability")
    private Double fraudProbability;

    @JsonProperty("anomaly_score")
    private Double anomalyScore;

    @JsonProperty("behavioral_deviation")
    private Double behavioralDeviation;

    @JsonProperty("is_cold_start")
    private Boolean isColdStart;

    @JsonProperty("meta_score")
    private Double metaScore;

    @JsonProperty("risk_score")
    private Double riskScore;

    @JsonProperty("risk_level")
    private String riskLevel;

    @JsonProperty("anomaly_alert")
    private Boolean anomalyAlert;

    @JsonProperty("error")
    private String error;

    @JsonProperty("message")
    private String message;
}