package com.frauddetection.exception;

public class IdempotencyKeyReusedException extends FraudSystemException {
    public IdempotencyKeyReusedException(String message) {
        super("IDEMPOTENCY_KEY_REUSED", message);
    }
}