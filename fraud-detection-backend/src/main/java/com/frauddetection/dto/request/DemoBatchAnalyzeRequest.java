package com.frauddetection.dto.request;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.Size;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class DemoBatchAnalyzeRequest {
    @NotBlank
    private String datasetInstance;

    @NotEmpty
    @Size(max = 500)
    @Valid
    private List<DemoBatchTransactionRequest> transactions;
}