package com.frauddetection.dto.response;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class DemoBatchAnalyzeResponse {
    private String batchId;
    private String status;
    private String modelVariant;
    private String artifactVersion;
    private String policyVersion;
    private String historyScope;
    private int processedCount;
    private List<DemoBatchResultItem> results;
    private String metaScoreRole;
}