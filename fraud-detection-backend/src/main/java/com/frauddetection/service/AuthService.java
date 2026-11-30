package com.frauddetection.service;

import com.frauddetection.domain.User;
import com.frauddetection.dto.request.ChangePasswordRequest;
import com.frauddetection.dto.request.LoginRequest;
import com.frauddetection.dto.response.AuthResponse;
import com.frauddetection.repository.UserRepository;
import com.frauddetection.security.JwtService;
import com.frauddetection.exception.RateLimitExceededException;
import com.frauddetection.security.PasswordChangeRateLimiter;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.UUID;

@Service
public class AuthService {

    private static final Logger log = LoggerFactory.getLogger(AuthService.class);
    private static final int MAX_PASSWORD_BYTES = 72;

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final PasswordChangeRateLimiter rateLimiter;

    public AuthService(UserRepository userRepository,
                        PasswordEncoder passwordEncoder,
                        JwtService jwtService,
                        PasswordChangeRateLimiter rateLimiter) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.rateLimiter = rateLimiter;
    }

    public AuthResponse login(LoginRequest request) {
        User user = userRepository.findByEmail(request.getEmail())
                .orElseThrow(() -> new BadCredentialsException("Invalid email or password"));

        if (!Boolean.TRUE.equals(user.getActive())) {
            throw new BadCredentialsException("Invalid email or password");
        }

        byte[] pwdBytes = request.getPassword().getBytes(StandardCharsets.UTF_8);
        if (pwdBytes.length > MAX_PASSWORD_BYTES) {
            throw new BadCredentialsException("Invalid email or password");
        }

        if (!passwordEncoder.matches(request.getPassword(), user.getPasswordHash())) {
            throw new BadCredentialsException("Invalid email or password");
        }

        String token = jwtService.generateToken(user);
        long expiresInSeconds = jwtService.getExpirationMs() / 1000;

        return AuthResponse.builder()
                .token(token)
                .tokenType("Bearer")
                .expiresIn(expiresInSeconds)
                .userId(user.getId().toString())
                .role(user.getRole().name())
                .mustChangePassword(Boolean.TRUE.equals(user.getMustChangePassword()))
                .build();
    }

    @Transactional
    public AuthResponse changePassword(UUID userId, ChangePasswordRequest request, HttpServletRequest httpRequest) {
        String rateKey = rateLimiter.resolveKey(httpRequest, userId);
        if (!rateLimiter.tryAcquire(rateKey)) {
            throw new RateLimitExceededException("Too many password change attempts. Try again later.");
        }

        User user = userRepository.findById(userId)
                .orElseThrow(() -> new BadCredentialsException("Invalid credentials"));

        if (!Boolean.TRUE.equals(user.getActive())) {
            throw new BadCredentialsException("Invalid credentials");
        }

        if (request.getCurrentPassword() == null || request.getCurrentPassword().isBlank()) {
            throw new IllegalArgumentException("Current password is required");
        }

        byte[] newPwdBytes = request.getNewPassword().getBytes(StandardCharsets.UTF_8);
        if (newPwdBytes.length > MAX_PASSWORD_BYTES) {
            throw new IllegalArgumentException("Password exceeds maximum length");
        }

        if (!passwordEncoder.matches(request.getCurrentPassword(), user.getPasswordHash())) {
            throw new BadCredentialsException("Current password is incorrect");
        }

        // Prevent immediate reuse
        if (passwordEncoder.matches(request.getNewPassword(), user.getPasswordHash())) {
            throw new IllegalArgumentException("New password must differ from current password");
        }

        long expectedVersion = user.getAuthVersion() != null ? user.getAuthVersion() : 0L;
        String newHash = passwordEncoder.encode(request.getNewPassword());

        int updated = userRepository.updatePasswordAndIncrementVersion(
                user.getId(), newHash, Instant.now(), user.getPasswordHash(), expectedVersion);

        if (updated == 0) {
            throw new IllegalStateException("Concurrent password change detected. Please retry.");
        }

        // Reload to get updated authVersion
        User updatedUser = userRepository.findById(userId)
                .orElseThrow(() -> new IllegalStateException("User not found after update"));

        log.info("Password changed for user {} from IP {}", userId, httpRequest.getRemoteAddr());

        String token = jwtService.generateToken(updatedUser);
        long expiresInSeconds = jwtService.getExpirationMs() / 1000;

        return AuthResponse.builder()
                .token(token)
                .tokenType("Bearer")
                .expiresIn(expiresInSeconds)
                .userId(updatedUser.getId().toString())
                .role(updatedUser.getRole().name())
                .mustChangePassword(false)
                .build();
    }
}
