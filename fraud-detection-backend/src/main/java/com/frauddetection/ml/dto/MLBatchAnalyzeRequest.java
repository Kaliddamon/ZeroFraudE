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
public class MLBatchAnalyzeRequest {
    @JsonProperty("dataset_instance")
    private String datasetInstance;

    @JsonProperty("transactions")
    private List<MLInferenceRequest> transactions;
}