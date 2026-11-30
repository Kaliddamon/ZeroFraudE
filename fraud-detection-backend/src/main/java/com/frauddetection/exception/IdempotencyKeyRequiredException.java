package com.frauddetection.exception;

public class IdempotencyKeyRequiredException extends FraudSystemException {
    public IdempotencyKeyRequiredException(String message) {
        super("IDEMPOTENCY_KEY_REQUIRED", message);
    }
}