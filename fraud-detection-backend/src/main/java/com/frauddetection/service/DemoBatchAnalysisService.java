package com.frauddetection.service;

import com.frauddetection.dto.request.DemoBatchAnalyzeRequest;
import com.frauddetection.dto.request.DemoBatchTransactionRequest;
import com.frauddetection.dto.response.DemoBatchAnalyzeResponse;
import com.frauddetection.dto.response.DemoBatchResultItem;
import com.frauddetection.exception.InvalidMLResponseException;
import com.frauddetection.exception.MLServiceException;
import com.frauddetection.ml.adapter.MLInferenceAdapter;
import com.frauddetection.ml.dto.MLBatchAnalyzeRequest;
import com.frauddetection.ml.dto.MLBatchAnalyzeResponse;
import com.frauddetection.ml.dto.MLBatchResultItem;
import com.frauddetection.ml.dto.MLInferenceRequest;
import com.frauddetection.service.port.MLInferencePort;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

@Service
public class DemoBatchAnalysisService {

    private static final Logger log = LoggerFactory.getLogger(DemoBatchAnalysisService.class);

    private final MLInferencePort mlInferencePort;

    public DemoBatchAnalysisService(MLInferencePort mlInferencePort) {
        this.mlInferencePort = mlInferencePort;
    }

    public DemoBatchAnalyzeResponse analyze(DemoBatchAnalyzeRequest request) {
        // Validacion adicional de IDs duplicados (bean validation ya cubre vacio/limite).
        Set<String> ids = new HashSet<>();
        for (DemoBatchTransactionRequest tx : request.getTransactions()) {
            if (!ids.add(tx.getTransactionId())) {
                throw new IllegalArgumentException("Duplicate transaction_id in batch");
            }
        }

        String batchId = UUID.randomUUID().toString();

        // Construir request ML unico.
        List<MLInferenceRequest> mlTransactions = new ArrayList<>();
        for (DemoBatchTransactionRequest tx : request.getTransactions()) {
            mlTransactions.add(MLInferenceRequest.builder()
                    .transactionId(tx.getTransactionId())
                    .userId(tx.getUserId())
                    .amount(tx.getAmount().doubleValue())
                    .timestamp(tx.getTimestamp().toString())
                    .country(tx.getCountry())
                    .deviceId(tx.getDeviceId())
                    .merchantId(tx.getMerchantId())
                    .build());
        }

        MLBatchAnalyzeRequest mlRequest = MLBatchAnalyzeRequest.builder()
                .datasetInstance(request.getDatasetInstance())
                .transactions(mlTransactions)
                .build();

        MLBatchAnalyzeResponse mlResponse;
        try {
            mlResponse = mlInferencePort.predictBatch(mlRequest);
        } catch (MLServiceException ex) {
            log.warn("demo_batch_failed batch_id={} count={} error={}", batchId,
                    request.getTransactions().size(), ex.getClass().getSimpleName());
            throw ex;
        }

        if (mlResponse == null || mlResponse.getResults() == null) {
            throw new InvalidMLResponseException("ML batch response is null or has no results");
        }
        if (!"COMPLETED".equals(mlResponse.getStatus())) {
            throw new InvalidMLResponseException("ML batch response not completed");
        }

        // Correlacion por transaction_id.
        List<DemoBatchResultItem> results = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (MLBatchResultItem item : mlResponse.getResults()) {
            if (item.getTransactionId() == null || !seen.add(item.getTransactionId())) {
                throw new InvalidMLResponseException("Duplicate or missing transaction_id in ML response");
            }
        }

        // Validar que todos los IDs de entrada esten presentes.
        Set<String> inputIds = new HashSet<>();
        for (DemoBatchTransactionRequest tx : request.getTransactions()) {
            inputIds.add(tx.getTransactionId());
        }
        Set<String> responseIds = new HashSet<>();
        for (MLBatchResultItem item : mlResponse.getResults()) {
            responseIds.add(item.getTransactionId());
        }
        if (!inputIds.equals(responseIds)) {
            throw new InvalidMLResponseException("ML response transaction ids do not match request");
        }

        for (DemoBatchTransactionRequest tx : request.getTransactions()) {
            MLBatchResultItem match = null;
            for (MLBatchResultItem item : mlResponse.getResults()) {
                if (tx.getTransactionId().equals(item.getTransactionId())) {
                    match = item;
                    break;
                }
            }
            if (match == null) {
                throw new InvalidMLResponseException("Missing ML result for " + tx.getTransactionId());
            }
            DemoBatchResultItem out = new DemoBatchResultItem();
            out.setInputIndex(match.getInputIndex() == null ? 0 : match.getInputIndex());
            out.setSequenceIndex(match.getSequenceIndex() == null ? 0 : match.getSequenceIndex());
            out.setTransactionId(match.getTransactionId());
            out.setStatus(match.getStatus() == null ? "ERROR" : match.getStatus());
            out.setFraudProbability(match.getFraudProbability());
            out.setAnomalyScore(match.getAnomalyScore());
            out.setBehavioralDeviation(match.getBehavioralDeviation());
            out.setIsColdStart(match.getIsColdStart());
            out.setMetaScore(match.getMetaScore());
            out.setRiskScore(match.getRiskScore());
            out.setRiskLevel(match.getRiskLevel());
            out.setAnomalyAlert(match.getAnomalyAlert());
            out.setError(match.getError());
            out.setMessage(match.getMessage());
            results.add(out);
        }

        log.info("demo_batch_completed batch_id={} count={} status={}", batchId,
                request.getTransactions().size(), mlResponse.getStatus());

        return DemoBatchAnalyzeResponse.builder()
                .batchId(batchId)
                .status("COMPLETED")
                .modelVariant(mlResponse.getModelVariant())
                .artifactVersion(mlResponse.getArtifactVersion())
                .policyVersion(mlResponse.getPolicyVersion())
                .historyScope("batch_ephemeral")
                .processedCount(mlResponse.getProcessedCount() == null ? results.size() : mlResponse.getProcessedCount())
                .results(results)
                .metaScoreRole("informational_only")
                .build();
    }
}