package com.frauddetection.dto.request;

import jakarta.validation.constraints.*;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.Instant;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class DemoBatchTransactionRequest {
    @NotBlank
    @Size(min = 1, max = 100)
    private String transactionId;

    @NotBlank
    @Size(min = 1, max = 100)
    private String userId;

    @NotNull
    @DecimalMin(value = "0.0001", inclusive = false)
    @DecimalMax(value = "1000000")
    private BigDecimal amount;

    @NotNull
    private Instant timestamp;

    @NotBlank
    @Size(min = 2, max = 3)
    private String country;

    @NotBlank
    @Size(min = 1, max = 100)
    private String deviceId;

    @NotBlank
    @Size(min = 1, max = 100)
    private String merchantId;
}