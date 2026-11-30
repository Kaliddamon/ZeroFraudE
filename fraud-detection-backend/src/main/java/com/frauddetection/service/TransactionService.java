package com.frauddetection.service;

import com.frauddetection.domain.Transaction;
import com.frauddetection.domain.FraudAnalysis;
import com.frauddetection.domain.enums.RiskLevel;
import com.frauddetection.dto.request.CreateTransactionRequest;
import com.frauddetection.dto.response.TransactionCreateResponse;
import com.frauddetection.dto.response.TransactionDetailResponse;
import com.frauddetection.dto.response.TransactionSummaryResponse;
import com.frauddetection.dto.response.FraudAnalysisResponse;
import com.frauddetection.dto.response.PagedResponse;
import com.frauddetection.exception.MLServiceException;
import com.frauddetection.exception.ResourceNotFoundException;
import com.frauddetection.mapper.FraudAnalysisMapper;
import com.frauddetection.mapper.TransactionMapper;
import com.frauddetection.ml.dto.MLInferenceRequest;
import com.frauddetection.ml.dto.MLPredictionResult;
import com.frauddetection.repository.FraudAnalysisRepository;
import com.frauddetection.repository.TransactionRepository;
import com.frauddetection.repository.UserRepository;
import com.frauddetection.service.port.MLInferencePort;
import com.frauddetection.util.IdempotencyCanonicalizer;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Service
public class TransactionService {

    private static final Logger log = LoggerFactory.getLogger(TransactionService.class);

    private final TransactionRepository transactionRepository;
    private final FraudAnalysisRepository fraudAnalysisRepository;
    private final UserRepository userRepository;
    private final MLInferencePort mlInferencePort;
    private final AlertService alertService;

    @Value("${app.idempotency.required:false}")
    private boolean idempotencyRequired;

    public TransactionService(TransactionRepository transactionRepository,
                               FraudAnalysisRepository fraudAnalysisRepository,
                               UserRepository userRepository,
                               MLInferencePort mlInferencePort,
                               AlertService alertService) {
        this.transactionRepository = transactionRepository;
        this.fraudAnalysisRepository = fraudAnalysisRepository;
        this.userRepository = userRepository;
        this.mlInferencePort = mlInferencePort;
        this.alertService = alertService;
    }

    /**
     * Creates a transaction, runs ML analysis, and generates alert if needed.
     * Supports idempotency via Idempotency-Key header.
     */
    @Transactional
    public TransactionCreateResponse createAndAnalyze(CreateTransactionRequest request, UUID analyzerUserId,
                                                     String idempotencyKey, HttpServletRequest httpRequest) {
        // Idempotency check
        if (idempotencyKey != null && !idempotencyKey.isBlank()) {
            String requestHash = IdempotencyCanonicalizer.hash(request);
            var existing = transactionRepository.findByIdempotencyKeyAndCreatedByUserId(idempotencyKey, analyzerUserId);
            if (existing.isPresent()) {
                Transaction tx = existing.get();
                if (requestHash.equals(tx.getRequestHash())) {
                    // Replay
                    if (httpRequest != null) httpRequest.setAttribute("idempotentReplay", true);
                    return buildReplayResponse(tx);
                } else {
                    throw new com.frauddetection.exception.IdempotencyKeyReusedException(
                            "Idempotency key reused with different content");
                }
            }
        } else if (idempotencyRequired) {
            throw new com.frauddetection.exception.IdempotencyKeyRequiredException(
                    "Idempotency-Key header is required");
        } else {
            log.warn("Request without Idempotency-Key header (deprecated). Consider providing one.");
        }

        // Build transaction
        Transaction transaction = Transaction.builder()
                .externalUserId(request.getExternalUserId())
                .amount(request.getAmount())
                .timestamp(request.getTimestamp())
                .country(request.getCountry().toUpperCase())
                .deviceId(request.getDeviceId())
                .merchantId(request.getMerchantId())
                .currency(request.getCurrency() != null ? request.getCurrency() : "USD")
                .createdByUserId(analyzerUserId)
                .idempotencyKey(idempotencyKey)
                .requestHash(idempotencyKey != null ? IdempotencyCanonicalizer.hash(request) : null)
                .dataProvenance("LIVE")
                .analysisStatus("PENDING")
                .build();

        try {
            transaction = transactionRepository.save(transaction);
        } catch (org.springframework.dao.DataIntegrityViolationException ex) {
            // Race condition: another request with same key committed first
            if (idempotencyKey != null) {
                var raceExisting = transactionRepository.findByIdempotencyKeyAndCreatedByUserId(idempotencyKey, analyzerUserId);
                if (raceExisting.isPresent()) {
                    Transaction tx = raceExisting.get();
                    String requestHash = IdempotencyCanonicalizer.hash(request);
                    if (requestHash.equals(tx.getRequestHash())) {
                        if (httpRequest != null) httpRequest.setAttribute("idempotentReplay", true);
                        return buildReplayResponse(tx);
                    } else {
                        throw new com.frauddetection.exception.IdempotencyKeyReusedException(
                                "Idempotency key reused with different content");
                    }
                }
            }
            throw ex;
        }

        log.info("Transaction {} saved for user {}", transaction.getId(), request.getExternalUserId());

        // Analyze
        return analyzeTransaction(transaction, analyzerUserId);
    }

    /**
     * Runs ML analysis for a transaction. Idempotent: skips if already ANALYZED.
     */
    @Transactional
    public TransactionCreateResponse analyzeTransaction(UUID transactionId, UUID analyzerUserId) {
        Transaction transaction = transactionRepository.findById(transactionId)
                .orElseThrow(() -> new ResourceNotFoundException("Transaction", transactionId.toString()));
        return analyzeTransaction(transaction, analyzerUserId);
    }

    @Transactional
    public TransactionCreateResponse analyzeTransaction(Transaction transaction, UUID analyzerUserId) {
        // Skip if already analyzed
        if ("ANALYZED".equals(transaction.getAnalysisStatus())) {
            FraudAnalysisResponse analysisResponse = transaction.getFraudAnalysis() != null
                    ? FraudAnalysisMapper.toResponse(transaction.getFraudAnalysis(), userRepository) : null;
            return TransactionCreateResponse.builder()
                    .transactionId(transaction.getId().toString())
                    .status("ANALYZED")
                    .analysis(analysisResponse)
                    .alertGenerated(false)
                    .build();
        }

        // Set processing lease
        transaction.setAnalysisStatus("PROCESSING");
        transaction.setAnalysisAttemptedAt(Instant.now());
        transaction.setProcessingLeaseExpiresAt(Instant.now().plusSeconds(60));
        transactionRepository.save(transaction);

        // Call ML
        CreateTransactionRequest request = null; // not available in retry; use transaction data
        MLInferenceRequest mlRequest = MLInferenceRequest.builder()
                .transactionId(transaction.getId().toString())
                .userId(transaction.getExternalUserId())
                .amount(transaction.getAmount().doubleValue())
                .timestamp(transaction.getTimestamp().toString())
                .country(transaction.getCountry())
                .deviceId(transaction.getDeviceId())
                .merchantId(transaction.getMerchantId())
                .build();

        MLPredictionResult mlResult;
        try {
            mlResult = mlInferencePort.predict(mlRequest);
        } catch (MLServiceException ex) {
            transaction.setAnalysisStatus("FAILED");
            transaction.setAnalysisError(ex.getMessage());
            transactionRepository.save(transaction);
            log.warn("ML Service unavailable for transaction {}. Saved without analysis.", transaction.getId());
            return TransactionCreateResponse.builder()
                    .transactionId(transaction.getId().toString())
                    .status("PENDING_ANALYSIS")
                    .alertGenerated(false)
                    .build();
        }

        // Persist FraudAnalysis
        FraudAnalysis analysis = FraudAnalysis.builder()
                .transaction(transaction)
                .fraudProbability(BigDecimal.valueOf(mlResult.getFraudProbability()))
                .anomalyScore(BigDecimal.valueOf(mlResult.getAnomalyScore()))
                .behavioralDeviation(BigDecimal.valueOf(mlResult.getBehavioralDeviation()))
                .riskScore(BigDecimal.valueOf(mlResult.getRiskScore()))
                .riskLevel(RiskLevel.valueOf(mlResult.getRiskLevel()))
                .explanations(mlResult.getExplanations())
                .modelVersion(mlResult.getModelVersion())
                .anomalyAlert(mlResult.getAnomalyAlert())
                .isColdStart(mlResult.getIsColdStart())
                .modelContractVersion(mlResult.getModelContractVersion())
                .analyzedByUserId(analyzerUserId)
                .build();
        analysis = fraudAnalysisRepository.save(analysis);
        transaction.setFraudAnalysis(analysis);
        transaction.setAnalysisStatus("ANALYZED");
        transaction.setProcessingLeaseExpiresAt(null);
        transactionRepository.save(transaction);

        log.info(
            "analysis_completed",
            "transaction_id={} risk_score={} risk_level={} fraud_probability={} model_version={}",
            transaction.getId(),
            analysis.getRiskScore(),
            analysis.getRiskLevel(),
            analysis.getFraudProbability(),
            analysis.getModelVersion()
        );

        boolean alertGenerated = alertService.generateIfRequired(analysis);

        FraudAnalysisResponse analysisResponse = FraudAnalysisMapper.toResponse(analysis, userRepository);

        return TransactionCreateResponse.builder()
                .transactionId(transaction.getId().toString())
                .status("ANALYZED")
                .analysis(analysisResponse)
                .alertGenerated(alertGenerated)
                .build();
    }

    private TransactionCreateResponse buildReplayResponse(Transaction tx) {
        if ("ANALYZED".equals(tx.getAnalysisStatus()) && tx.getFraudAnalysis() != null) {
            return TransactionCreateResponse.builder()
                    .transactionId(tx.getId().toString())
                    .status("ANALYZED")
                    .analysis(FraudAnalysisMapper.toResponse(tx.getFraudAnalysis(), userRepository))
                    .alertGenerated(false)
                    .build();
        }
        return TransactionCreateResponse.builder()
                .transactionId(tx.getId().toString())
                .status("PENDING_ANALYSIS")
                .alertGenerated(false)
                .build();
    }

    @Transactional(readOnly = true)
    public TransactionDetailResponse findById(UUID id) {
        Transaction tx = transactionRepository.findById(id)
                .orElseThrow(() -> new ResourceNotFoundException("Transaction", id.toString()));
        return TransactionMapper.toDetail(tx);
    }

    @Transactional(readOnly = true)
    public PagedResponse<TransactionSummaryResponse> findWithFilters(
            String externalUserId, String country, Instant from, Instant to,
            BigDecimal minAmount, BigDecimal maxAmount, RiskLevel riskLevel,
            boolean includeNonLive, Pageable pageable) {

        Page<Transaction> page = transactionRepository.findWithFilters(
                externalUserId, country, from, to, minAmount, maxAmount, riskLevel, pageable);

        return PagedResponse.<TransactionSummaryResponse>builder()
                .content(page.getContent().stream()
                        .filter(tx -> includeNonLive || "LIVE".equals(tx.getDataProvenance()) || "IMPORTED".equals(tx.getDataProvenance()))
                        .map(TransactionMapper::toSummary).toList())
                .page(page.getNumber())
                .size(page.getSize())
                .totalElements(page.getTotalElements())
                .totalPages(page.getTotalPages())
                .build();
    }

    @Transactional(readOnly = true)
    public PagedResponse<TransactionSummaryResponse> findByExternalUserId(
            String externalUserId, Pageable pageable) {

        if (!transactionRepository.existsByExternalUserId(externalUserId)) {
            throw new ResourceNotFoundException("User", externalUserId);
        }

        Page<Transaction> page = transactionRepository.findByExternalUserId(externalUserId, pageable);

        return PagedResponse.<TransactionSummaryResponse>builder()
                .content(page.getContent().stream().map(TransactionMapper::toSummary).toList())
                .page(page.getNumber())
                .size(page.getSize())
                .totalElements(page.getTotalElements())
                .totalPages(page.getTotalPages())
                .build();
    }
}