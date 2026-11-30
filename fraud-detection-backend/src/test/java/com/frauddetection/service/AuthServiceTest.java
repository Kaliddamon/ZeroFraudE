package com.frauddetection.service;

import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.Role;
import com.frauddetection.dto.request.ChangePasswordRequest;
import com.frauddetection.dto.response.AuthResponse;
import com.frauddetection.exception.RateLimitExceededException;
import com.frauddetection.repository.UserRepository;
import com.frauddetection.security.JwtService;
import com.frauddetection.security.PasswordChangeRateLimiter;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.crypto.password.PasswordEncoder;

import jakarta.servlet.http.HttpServletRequest;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class AuthServiceTest {

    @Mock private UserRepository userRepository;
    @Mock private PasswordEncoder passwordEncoder;
    @Mock private JwtService jwtService;
    @Mock private PasswordChangeRateLimiter rateLimiter;
    @Mock private HttpServletRequest httpRequest;

    private AuthService authService;

    @BeforeEach
    void setUp() {
        authService = new AuthService(userRepository, passwordEncoder, jwtService, rateLimiter);
    }

    @Test
    void changePasswordRejectsWhenRateLimited() {
        UUID userId = UUID.randomUUID();
        when(rateLimiter.resolveKey(httpRequest, userId)).thenReturn("user:" + userId);
        when(rateLimiter.tryAcquire("user:" + userId)).thenReturn(false);

        ChangePasswordRequest req = ChangePasswordRequest.builder()
                .currentPassword("oldPass123456").newPassword("newPass123456").build();

        assertThatThrownBy(() -> authService.changePassword(userId, req, httpRequest))
                .isInstanceOf(RateLimitExceededException.class);
    }

    @Test
    void changePasswordRejectsIncorrectCurrentPassword() {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("hash").authVersion(0L).build();
        when(rateLimiter.resolveKey(httpRequest, userId)).thenReturn("user:" + userId);
        when(rateLimiter.tryAcquire("user:" + userId)).thenReturn(true);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));
        when(passwordEncoder.matches("wrong", "hash")).thenReturn(false);

        ChangePasswordRequest req = ChangePasswordRequest.builder()
                .currentPassword("wrong").newPassword("newPass123456").build();

        assertThatThrownBy(() -> authService.changePassword(userId, req, httpRequest))
                .isInstanceOf(org.springframework.security.authentication.BadCredentialsException.class);
        verify(userRepository, never()).updatePasswordAndIncrementVersion(
                any(), anyString(), any(Instant.class), anyString(), any(long.class));
    }

    @Test
    void changePasswordRejectsReuse() {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("hash").authVersion(0L).build();
        when(rateLimiter.resolveKey(httpRequest, userId)).thenReturn("user:" + userId);
        when(rateLimiter.tryAcquire("user:" + userId)).thenReturn(true);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));
        when(passwordEncoder.matches("samePass123", "hash")).thenReturn(true); // current matches
        when(passwordEncoder.matches("samePass123", "hash")).thenReturn(true); // reuse check

        ChangePasswordRequest req = ChangePasswordRequest.builder()
                .currentPassword("samePass123").newPassword("samePass123").build();

        assertThatThrownBy(() -> authService.changePassword(userId, req, httpRequest))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("must differ");
    }

    @Test
    void changePasswordRejectsTooLong() {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("hash").authVersion(0L).build();
        when(rateLimiter.resolveKey(httpRequest, userId)).thenReturn("user:" + userId);
        when(rateLimiter.tryAcquire("user:" + userId)).thenReturn(true);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));

        String longPwd = "a".repeat(73);
        ChangePasswordRequest req = ChangePasswordRequest.builder()
                .currentPassword("currentPass").newPassword(longPwd).build();

        assertThatThrownBy(() -> authService.changePassword(userId, req, httpRequest))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("exceeds maximum");
    }

    @Test
    void changePasswordSuccessIncrementsVersionAndIssuesToken() {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("hash").authVersion(0L).build();
        User updated = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("newhash").authVersion(1L).build();
        when(rateLimiter.resolveKey(httpRequest, userId)).thenReturn("user:" + userId);
        when(rateLimiter.tryAcquire("user:" + userId)).thenReturn(true);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user), Optional.of(updated));
        when(passwordEncoder.matches("currentPass", "hash")).thenReturn(true);
        when(passwordEncoder.matches("newPass123456", "hash")).thenReturn(false);
        when(passwordEncoder.encode("newPass123456")).thenReturn("newhash");
        when(userRepository.updatePasswordAndIncrementVersion(
                eq(userId), eq("newhash"), any(Instant.class), eq("hash"), eq(0L))).thenReturn(1);
        when(jwtService.generateToken(updated)).thenReturn("new-token");
        when(jwtService.getExpirationMs()).thenReturn(86400000L);

        ChangePasswordRequest req = ChangePasswordRequest.builder()
                .currentPassword("currentPass").newPassword("newPass123456").build();

        AuthResponse response = authService.changePassword(userId, req, httpRequest);

        assertThat(response.getToken()).isEqualTo("new-token");
        verify(userRepository).updatePasswordAndIncrementVersion(
                eq(userId), eq("newhash"), any(Instant.class), eq("hash"), eq(0L));
    }

    @Test
    void changePasswordConcurrentReturnsConflict() {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("hash").authVersion(0L).build();
        when(rateLimiter.resolveKey(httpRequest, userId)).thenReturn("user:" + userId);
        when(rateLimiter.tryAcquire("user:" + userId)).thenReturn(true);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));
        when(passwordEncoder.matches("currentPass", "hash")).thenReturn(true);
        when(passwordEncoder.matches("newPass123456", "hash")).thenReturn(false);
        when(passwordEncoder.encode("newPass123456")).thenReturn("newhash");
        when(userRepository.updatePasswordAndIncrementVersion(
                eq(userId), eq("newhash"), any(Instant.class), eq("hash"), eq(0L))).thenReturn(0);

        ChangePasswordRequest req = ChangePasswordRequest.builder()
                .currentPassword("currentPass").newPassword("newPass123456").build();

        assertThatThrownBy(() -> authService.changePassword(userId, req, httpRequest))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("Concurrent");
    }
}