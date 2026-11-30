package com.frauddetection.scheduler;

import com.frauddetection.domain.Transaction;
import com.frauddetection.repository.TransactionRepository;
import com.frauddetection.service.TransactionService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

/**
 * Internal reaper: retries or fails transactions stuck in PENDING/PROCESSING.
 * No REST endpoint. Runs every 30 seconds.
 */
@Component
public class AnalysisReaper {

    private static final Logger log = LoggerFactory.getLogger(AnalysisReaper.class);
    private static final int MAX_RETRIES = 3;
    private static final int LEASE_SECONDS = 60;

    private final TransactionRepository transactionRepository;
    private final TransactionService transactionService;

    public AnalysisReaper(TransactionRepository transactionRepository, TransactionService transactionService) {
        this.transactionRepository = transactionRepository;
        this.transactionService = transactionService;
    }

    @Scheduled(fixedDelay = 30_000)
    public void reap() {
        Instant now = Instant.now();

        // PENDING with expired lease
        List<Transaction> pendingExpired = transactionRepository.findPendingWithExpiredLease(now);
        for (Transaction tx : pendingExpired) {
            if (tx.getAnalysisRetryCount() != null && tx.getAnalysisRetryCount() >= MAX_RETRIES) {
                markFailed(tx, "Max retries exceeded");
            } else {
                retry(tx);
            }
        }

        // PROCESSING with expired lease (analysis crashed)
        List<Transaction> processingExpired = transactionRepository.findProcessingWithExpiredLease(now);
        for (Transaction tx : processingExpired) {
            if (tx.getAnalysisRetryCount() != null && tx.getAnalysisRetryCount() >= MAX_RETRIES) {
                markFailed(tx, "Max retries exceeded after crash");
            } else {
                // Reset to PENDING for retry
                tx.setAnalysisStatus("PENDING");
                tx.setAnalysisRetryCount((tx.getAnalysisRetryCount() != null ? tx.getAnalysisRetryCount() : 0) + 1);
                tx.setProcessingLeaseExpiresAt(now.plusSeconds(LEASE_SECONDS));
                transactionRepository.save(tx);
            }
        }
    }

    private void retry(Transaction tx) {
        try {
            tx.setAnalysisRetryCount((tx.getAnalysisRetryCount() != null ? tx.getAnalysisRetryCount() : 0) + 1);
            tx.setAnalysisStatus("PROCESSING");
            tx.setProcessingLeaseExpiresAt(Instant.now().plusSeconds(LEASE_SECONDS));
            transactionRepository.save(tx);
            transactionService.analyzeTransaction(tx.getId(), tx.getCreatedByUserId());
        } catch (Exception e) {
            log.warn("Retry failed for transaction {}: {}", tx.getId(), e.getMessage());
            tx.setAnalysisStatus("PENDING");
            transactionRepository.save(tx);
        }
    }

    private void markFailed(Transaction tx, String reason) {
        tx.setAnalysisStatus("FAILED");
        tx.setAnalysisError(reason);
        transactionRepository.save(tx);
    }
}