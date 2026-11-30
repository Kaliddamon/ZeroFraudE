package com.frauddetection.service;

import com.frauddetection.dto.request.DemoBatchAnalyzeRequest;
import com.frauddetection.dto.request.DemoBatchTransactionRequest;
import com.frauddetection.exception.InvalidMLResponseException;
import com.frauddetection.exception.MLTimeoutException;
import com.frauddetection.ml.dto.MLBatchAnalyzeResponse;
import com.frauddetection.ml.dto.MLBatchResultItem;
import com.frauddetection.ml.dto.MLInferenceRequest;
import com.frauddetection.service.port.MLInferencePort;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.junit.jupiter.MockitoExtension;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class DemoBatchAnalysisServiceTest {

    @Test
    void callsAdapterOnceAndCorrelatesOutOfOrder() {
        MLInferencePort port = mock(MLInferencePort.class);
        DemoBatchAnalysisService service = new DemoBatchAnalysisService(port);

        DemoBatchAnalyzeRequest req = DemoBatchAnalyzeRequest.builder()
                .datasetInstance("small/seed0")
                .transactions(List.of(
                        DemoBatchTransactionRequest.builder()
                                .transactionId("tx-1").userId("U1").amount(BigDecimal.TEN)
                                .timestamp(Instant.parse("2023-10-27T14:32:00Z"))
                                .country("CO").deviceId("D1").merchantId("M1").build(),
                        DemoBatchTransactionRequest.builder()
                                .transactionId("tx-2").userId("U2").amount(BigDecimal.ONE)
                                .timestamp(Instant.parse("2023-10-27T14:33:00Z"))
                                .country("CO").deviceId("D2").merchantId("M2").build()
                ))
                .build();

        MLBatchResultItem r2 = MLBatchResultItem.builder()
                .inputIndex(1).sequenceIndex(0).transactionId("tx-2")
                .status("SCORED").fraudProbability(0.1).anomalyScore(0.2)
                .behavioralDeviation(0.3).isColdStart(false).metaScore(0.4)
                .riskScore(0.5).riskLevel("LOW").anomalyAlert(false).build();
        MLBatchResultItem r1 = MLBatchResultItem.builder()
                .inputIndex(0).sequenceIndex(1).transactionId("tx-1")
                .status("SCORED").fraudProbability(0.9).anomalyScore(0.8)
                .behavioralDeviation(0.7).isColdStart(true).metaScore(0.6)
                .riskScore(0.95).riskLevel("HIGH").anomalyAlert(true).build();

        MLBatchAnalyzeResponse mlResp = MLBatchAnalyzeResponse.builder()
                .status("COMPLETED").modelVariant("s08@e18")
                .artifactVersion("s08_e18_lab/0.1.0").policyVersion("3.1.1")
                .processedCount(2).results(List.of(r2, r1)).metaScoreRole("informational_only").build();
        when(port.predictBatch(any())).thenReturn(mlResp);

        var resp = service.analyze(req);

        verify(port, times(1)).predictBatch(any());
        assertThat(resp.getResults()).hasSize(2);
        assertThat(resp.getResults().get(0).getTransactionId()).isEqualTo("tx-1");
        assertThat(resp.getResults().get(0).getRiskLevel()).isEqualTo("HIGH");
        assertThat(resp.getResults().get(1).getTransactionId()).isEqualTo("tx-2");
    }

    @Test
    void timeoutPropagates() {
        MLInferencePort port = mock(MLInferencePort.class);
        DemoBatchAnalysisService service = new DemoBatchAnalysisService(port);

        DemoBatchAnalyzeRequest req = DemoBatchAnalyzeRequest.builder()
                .datasetInstance("small/seed0")
                .transactions(List.of(DemoBatchTransactionRequest.builder()
                        .transactionId("tx-1").userId("U1").amount(BigDecimal.TEN)
                        .timestamp(Instant.parse("2023-10-27T14:32:00Z"))
                        .country("CO").deviceId("D1").merchantId("M1").build()))
                .build();

        when(port.predictBatch(any())).thenThrow(new MLTimeoutException("timeout", null));

        assertThatThrownBy(() -> service.analyze(req)).isInstanceOf(MLTimeoutException.class);
    }

    @Test
    void missingResultRejected() {
        MLInferencePort port = mock(MLInferencePort.class);
        DemoBatchAnalysisService service = new DemoBatchAnalysisService(port);

        DemoBatchAnalyzeRequest req = DemoBatchAnalyzeRequest.builder()
                .datasetInstance("small/seed0")
                .transactions(List.of(DemoBatchTransactionRequest.builder()
                        .transactionId("tx-1").userId("U1").amount(BigDecimal.TEN)
                        .timestamp(Instant.parse("2023-10-27T14:32:00Z"))
                        .country("CO").deviceId("D1").merchantId("M1").build()))
                .build();

        MLBatchAnalyzeResponse mlResp = MLBatchAnalyzeResponse.builder()
                .status("COMPLETED").modelVariant("s08@e18")
                .artifactVersion("s08_e18_lab/0.1.0").policyVersion("3.1.1")
                .processedCount(0).results(List.of()).metaScoreRole("informational_only").build();
        when(port.predictBatch(any())).thenReturn(mlResp);

        assertThatThrownBy(() -> service.analyze(req)).isInstanceOf(InvalidMLResponseException.class);
    }
}
