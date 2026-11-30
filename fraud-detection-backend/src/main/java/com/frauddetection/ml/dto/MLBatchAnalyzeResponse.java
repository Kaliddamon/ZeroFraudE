package com.frauddetection.ml.dto;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class MLBatchAnalyzeResponse {
    @JsonProperty("batch_id")
    private String batchId;

    @JsonProperty("status")
    private String status;

    @JsonProperty("model_variant")
    private String modelVariant;

    @JsonProperty("artifact_version")
    private String artifactVersion;

    @JsonProperty("policy_version")
    private String policyVersion;

    @JsonProperty("history_scope")
    private String historyScope;

    @JsonProperty("processed_count")
    private Integer processedCount;

    @JsonProperty("results")
    private List<MLBatchResultItem> results;

    @JsonProperty("meta_score_role")
    private String metaScoreRole;
}