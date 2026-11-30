package com.frauddetection.security;

import jakarta.servlet.http.HttpServletRequest;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PasswordChangeRateLimiterTest {

    private PasswordChangeRateLimiter limiter;

    @BeforeEach
    void setUp() {
        limiter = new PasswordChangeRateLimiter();
    }

    @Test
    void allowsUpToMaxAttempts() {
        UUID userId = UUID.randomUUID();
        HttpServletRequest req = mock(HttpServletRequest.class);
        when(req.getRemoteAddr()).thenReturn("127.0.0.1");
        String key = limiter.resolveKey(req, userId);
        for (int i = 0; i < 5; i++) {
            assertThat(limiter.tryAcquire(key)).isTrue();
        }
    }

    @Test
    void blocksAfterMaxAttempts() {
        UUID userId = UUID.randomUUID();
        HttpServletRequest req = mock(HttpServletRequest.class);
        when(req.getRemoteAddr()).thenReturn("127.0.0.1");
        String key = limiter.resolveKey(req, userId);
        for (int i = 0; i < 5; i++) {
            limiter.tryAcquire(key);
        }
        assertThat(limiter.tryAcquire(key)).isFalse();
    }

    @Test
    void differentUsersHaveSeparateLimits() {
        HttpServletRequest req = mock(HttpServletRequest.class);
        when(req.getRemoteAddr()).thenReturn("127.0.0.1");
        String key1 = limiter.resolveKey(req, UUID.randomUUID());
        String key2 = limiter.resolveKey(req, UUID.randomUUID());
        for (int i = 0; i < 5; i++) {
            limiter.tryAcquire(key1);
        }
        assertThat(limiter.tryAcquire(key2)).isTrue();
    }

    @Test
    void unauthenticatedUsesIp() {
        HttpServletRequest req = mock(HttpServletRequest.class);
        when(req.getRemoteAddr()).thenReturn("10.0.0.1");
        String key = limiter.resolveKey(req, null);
        assertThat(key).startsWith("ip:");
    }
}