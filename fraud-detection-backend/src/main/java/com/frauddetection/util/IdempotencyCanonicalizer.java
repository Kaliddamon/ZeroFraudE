package com.frauddetection.util;

import com.frauddetection.dto.request.CreateTransactionRequest;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/**
 * Canonicalizes a transaction creation request into a deterministic JSON string
 * and computes its SHA-256 hash for idempotency comparison.
 */
public final class IdempotencyCanonicalizer {

    private IdempotencyCanonicalizer() {
    }

    public static String canonicalize(CreateTransactionRequest request) {
        String currency = request.getCurrency() != null ? request.getCurrency() : "USD";
        BigDecimal amount = request.getAmount().setScale(2);
        return "{"
                + "\"externalUserId\":\"" + escape(request.getExternalUserId()) + "\","
                + "\"amount\":\"" + amount + "\","
                + "\"timestamp\":\"" + request.getTimestamp() + "\","
                + "\"country\":\"" + request.getCountry().toUpperCase() + "\","
                + "\"deviceId\":\"" + escape(request.getDeviceId()) + "\","
                + "\"merchantId\":\"" + escape(request.getMerchantId()) + "\","
                + "\"currency\":\"" + currency + "\""
                + "}";
    }

    public static String hash(String canonical) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hashBytes = digest.digest(canonical.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (byte b : hashBytes) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 not available", e);
        }
    }

    public static String hash(CreateTransactionRequest request) {
        return hash(canonicalize(request));
    }

    private static String escape(String value) {
        if (value == null) return "";
        return value.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}