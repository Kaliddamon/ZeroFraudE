package com.frauddetection.security;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Component;

import java.util.Deque;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentLinkedDeque;

/**
 * In-memory rate limiter for password change attempts.
 * Key: authenticated userId (or remote IP if unauthenticated). Bounded memory.
 */
@Component
public class PasswordChangeRateLimiter {

    private static final int MAX_ATTEMPTS = 5;
    private static final long WINDOW_MS = 15 * 60 * 1000L;
    private static final int MAX_ENTRIES = 10_000;

    private final ConcurrentHashMap<String, Deque<Long>> attempts = new ConcurrentHashMap<>();

    public boolean tryAcquire(String key) {
        cleanup();
        Deque<Long> deque = attempts.computeIfAbsent(key, k -> new ConcurrentLinkedDeque<>());
        long now = System.currentTimeMillis();
        // Remove expired entries
        while (!deque.isEmpty() && now - deque.peekFirst() > WINDOW_MS) {
            deque.pollFirst();
        }
        if (deque.size() >= MAX_ATTEMPTS) {
            return false;
        }
        deque.addLast(now);
        return true;
    }

    private void cleanup() {
        if (attempts.size() > MAX_ENTRIES) {
            // Remove oldest entries
            attempts.entrySet().stream()
                    .sorted((a, b) -> {
                        long ta = a.getValue().peekFirst() != null ? a.getValue().peekFirst() : 0;
                        long tb = b.getValue().peekFirst() != null ? b.getValue().peekFirst() : 0;
                        return Long.compare(ta, tb);
                    })
                    .limit(attempts.size() - MAX_ENTRIES + 100)
                    .map(e -> e.getKey())
                    .forEach(attempts::remove);
        }
        // Remove fully expired entries
        attempts.entrySet().removeIf(e -> {
            Deque<Long> d = e.getValue();
            long now = System.currentTimeMillis();
            while (!d.isEmpty() && now - d.peekFirst() > WINDOW_MS) {
                d.pollFirst();
            }
            return d.isEmpty();
        });
    }

    public String resolveKey(HttpServletRequest request, java.util.UUID userId) {
        if (userId != null) {
            return "user:" + userId;
        }
        return "ip:" + request.getRemoteAddr();
    }
}