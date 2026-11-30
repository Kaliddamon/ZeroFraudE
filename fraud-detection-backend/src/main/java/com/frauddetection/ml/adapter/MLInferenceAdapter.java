package com.frauddetection.ml.adapter;

import com.frauddetection.exception.InvalidMLResponseException;
import com.frauddetection.exception.MLServiceException;
import com.frauddetection.exception.MLTimeoutException;
import com.frauddetection.exception.MLUnavailableException;
import com.frauddetection.ml.dto.MLBatchAnalyzeRequest;
import com.frauddetection.ml.dto.MLBatchAnalyzeResponse;
import com.frauddetection.ml.dto.MLInferenceRequest;
import com.frauddetection.ml.dto.MLPredictionResult;
import com.frauddetection.service.port.MLInferencePort;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;

import java.net.SocketTimeoutException;
import java.util.List;
import java.util.Set;
import java.util.concurrent.TimeUnit;

/**
 * HTTP Adapter that implements MLInferencePort.
 *
 * Responsibilities:
 * - Sends POST /predict to the ML Service via RestTemplate
 * - Validates the ML response against the expected contract
 * - Handles timeouts, connection failures, and invalid responses
 * - Implements a single retry with configurable delay
 */
@Component
public class MLInferenceAdapter implements MLInferencePort {

    private static final Logger log = LoggerFactory.getLogger(MLInferenceAdapter.class);
    private static final Set<String> VALID_RISK_LEVELS = Set.of("LOW", "MEDIUM", "HIGH", "CRITICAL");
    private static final String REQUEST_ID_HEADER = "X-Request-ID";
    private static final String SERVICE_TOKEN_HEADER = "X-ML-Service-Token";

    private final RestTemplate restTemplate;
    private final String mlServiceUrl;
    private final int retryDelayMs;
    private final String serviceToken;

    @Autowired
    public MLInferenceAdapter(
            RestTemplate restTemplate,
            @Value("${ml.service.url}") String mlServiceUrl,
            @Value("${ml.service.retry.delay-ms:500}") int retryDelayMs,
            @Value("${ml.service.token:}") String serviceToken) {
        this.restTemplate = restTemplate;
        this.mlServiceUrl = mlServiceUrl;
        this.retryDelayMs = retryDelayMs;
        this.serviceToken = serviceToken == null ? "" : serviceToken.trim();
    }

    /** Constructor de pruebas: sin token, para servidores HTTP simulados. */
    MLInferenceAdapter(RestTemplate restTemplate, String mlServiceUrl, int retryDelayMs) {
        this(restTemplate, mlServiceUrl, retryDelayMs, "");
    }

    @Override
    public MLPredictionResult predict(MLInferenceRequest request) {
        String url = mlServiceUrl + "/predict";
        log.info("ml_request_started requestId={} status=CALLING", requestId());

        try {
            return callMLService(url, request);
        } catch (MLTimeoutException e) {
            // Unico reintento por solicitud; cuenta como parte de la misma llamada.
            log.warn("ml_request_timeout requestId={} status=RETRYING delay_ms={}",
                    requestId(), retryDelayMs);
            sleep(retryDelayMs);
            return callMLService(url, request);
        }
    }

    @Override
    public MLBatchAnalyzeResponse predictBatch(MLBatchAnalyzeRequest request) throws MLServiceException {
        String url = mlServiceUrl + "/predict/batch-sequential";
        long started = System.nanoTime();
        try {
            ResponseEntity<MLBatchAnalyzeResponse> response = restTemplate.exchange(
                    url, HttpMethod.POST, new HttpEntity<>(request, mlHeaders()),
                    MLBatchAnalyzeResponse.class);
            if (response.getBody() == null) {
                throw new InvalidMLResponseException("ML Service returned empty batch response body");
            }
            MLBatchAnalyzeResponse result = response.getBody();
            if (result.getStatus() == null || !"COMPLETED".equals(result.getStatus())) {
                throw new InvalidMLResponseException("ML batch response not completed");
            }
            if (result.getResults() == null) {
                throw new InvalidMLResponseException("ML batch response contains no results");
            }
            long durationMs = elapsedMs(started);
            log.info("ml_batch_completed requestId={} status=OK duration_ms={} count={}",
                    requestId(), durationMs, result.getResults().size());
            return result;
        } catch (HttpStatusCodeException ex) {
            long durationMs = elapsedMs(started);
            log.warn("ml_batch_failed requestId={} status=HTTP_ERROR duration_ms={} http_status={}",
                    requestId(), durationMs, ex.getStatusCode().value());
            if (ex.getStatusCode() == HttpStatus.GATEWAY_TIMEOUT) {
                throw new MLTimeoutException("ML Service timed out", ex);
            }
            throw new MLUnavailableException("ML Service rejected the batch request", ex);
        } catch (ResourceAccessException ex) {
            long durationMs = elapsedMs(started);
            log.warn("ml_batch_failed requestId={} status=TRANSPORT_ERROR duration_ms={}",
                    requestId(), durationMs);
            if (ex.getCause() instanceof SocketTimeoutException) {
                throw new MLTimeoutException("ML Service timed out", ex);
            }
            throw new MLUnavailableException("ML Service is unreachable", ex);
        } catch (RestClientException ex) {
            long durationMs = elapsedMs(started);
            log.warn("ml_batch_failed requestId={} status=CLIENT_ERROR duration_ms={}",
                    requestId(), durationMs);
            throw new MLUnavailableException("ML Service communication error", ex);
        }
    }

    private MLPredictionResult callMLService(String url, MLInferenceRequest request) {
        long started = System.nanoTime();
        try {
            ResponseEntity<MLPredictionResult> response = restTemplate.exchange(
                    url, HttpMethod.POST, new HttpEntity<>(request, mlHeaders()),
                    MLPredictionResult.class);

            if (response.getBody() == null) {
                throw new InvalidMLResponseException("ML Service returned empty response body");
            }

            MLPredictionResult result = response.getBody();
            validateMLResponse(result, request.getTransactionId());

            long durationMs = elapsedMs(started);
            log.info("ml_request_completed requestId={} status=OK duration_ms={} variant={} artifact={} policy={} risk_level={}",
                    requestId(), durationMs, header(response, "X-Model-Variant"),
                    header(response, "X-Model-Version"), header(response, "X-Policy-Version"),
                    result.getRiskLevel());
            return result;

        } catch (HttpStatusCodeException ex) {
            long durationMs = elapsedMs(started);
            String code = "ML_HTTP_" + ex.getStatusCode().value();
            log.warn("ml_request_failed requestId={} status=HTTP_ERROR duration_ms={} http_status={} error_code={}",
                    requestId(), durationMs, ex.getStatusCode().value(), code);
            if (ex.getStatusCode() == HttpStatus.GATEWAY_TIMEOUT) {
                throw new MLTimeoutException("ML Service timed out (" + code + ")", ex);
            }
            throw new MLUnavailableException("ML Service rejected the request (" + code + ")", ex);
        } catch (ResourceAccessException ex) {
            long durationMs = elapsedMs(started);
            log.warn("ml_request_failed requestId={} status=TRANSPORT_ERROR duration_ms={}",
                    requestId(), durationMs);
            if (ex.getCause() instanceof SocketTimeoutException) {
                throw new MLTimeoutException("ML Service timed out", ex);
            }
            throw new MLUnavailableException("ML Service is unreachable", ex);
        } catch (RestClientException ex) {
            long durationMs = elapsedMs(started);
            log.warn("ml_request_failed requestId={} status=CLIENT_ERROR duration_ms={}",
                    requestId(), durationMs);
            throw new MLUnavailableException("ML Service communication error", ex);
        }
    }

    private HttpHeaders mlHeaders() {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        String requestId = requestId();
        if (!requestId.isBlank()) {
            headers.set(REQUEST_ID_HEADER, requestId);
        }
        if (!serviceToken.isBlank()) {
            headers.set(SERVICE_TOKEN_HEADER, serviceToken);
        }
        return headers;
    }

    private static String requestId() {
        String value = MDC.get("requestId");
        return value == null ? "" : value;
    }

    private static String header(ResponseEntity<?> response, String name) {
        return response.getHeaders().getFirst(name);
    }

    private static long elapsedMs(long startedNanos) {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos);
    }

    /**
     * Validates the ML response against the expected contract per TDD §14:
     * - All required fields present and non-null
     * - Scores in range [0, 1]
     * - risk_level in {LOW, MEDIUM, HIGH, CRITICAL}
     * - transaction_id matches the request
     */
    private void validateMLResponse(MLPredictionResult result, String expectedTransactionId) {
        if (result.getTransactionId() == null || !result.getTransactionId().equals(expectedTransactionId)) {
            throw new InvalidMLResponseException("ML response transaction_id mismatch");
        }

        if (result.getFraudProbability() == null || result.getAnomalyScore() == null
                || result.getBehavioralDeviation() == null || result.getRiskScore() == null) {
            throw new InvalidMLResponseException("ML response contains null score fields");
        }

        validateRange("fraud_probability", result.getFraudProbability());
        validateRange("anomaly_score", result.getAnomalyScore());
        validateRange("behavioral_deviation", result.getBehavioralDeviation());
        validateRange("risk_score", result.getRiskScore());

        if (result.getRiskLevel() == null || !VALID_RISK_LEVELS.contains(result.getRiskLevel())) {
            throw new InvalidMLResponseException(
                    "ML response contains invalid risk_level: " + result.getRiskLevel());
        }

        if (result.getExplanations() == null || result.getExplanations().isEmpty()) {
            throw new InvalidMLResponseException("ML response contains no explanations");
        }

        if (result.getModelVersion() == null || result.getModelVersion().isBlank()) {
            throw new InvalidMLResponseException("ML response contains no model_version");
        }
    }

    private void validateRange(String fieldName, double value) {
        if (value < 0.0 || value > 1.0) {
            throw new InvalidMLResponseException(
                    "ML response field " + fieldName + " out of range [0,1]: " + value);
        }
    }

    private void sleep(int ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
