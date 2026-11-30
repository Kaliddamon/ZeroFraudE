package com.frauddetection.config;

import com.frauddetection.repository.UserRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;

@Component
@Order(2)
@org.springframework.context.annotation.Profile("prod & !dev & !test")
public class DefaultCredentialGuard implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DefaultCredentialGuard.class);
    private static final String DEFAULT_HASH = "$2b$12$H/hFnDw7/Y9WZpitUuVqRu8pfX05yU/7NI8UI8Ew60Jgy805xb7mi";
    private static final String DEV_JWT_DEFAULT = "ThisIsADevelopmentSecretKeyThatMustBeAtLeast32Characters";

    private final UserRepository userRepository;
    private final Environment environment;

    @Value("${jwt.secret}")
    private String jwtSecret;

    @Value("${DB_PASSWORD:}")
    private String dbPassword;

    @Value("${cors.allowed-origins:}")
    private String corsOrigins;

    public DefaultCredentialGuard(UserRepository userRepository, Environment environment) {
        this.userRepository = userRepository;
        this.environment = environment;
    }

    @Override
    public void run(ApplicationArguments args) {
        check();
    }

    private void check() {
        // 1. No user (active or inactive) with the V6 default hash
        boolean hasDefaultCred = userRepository.findAll().stream()
                .anyMatch(u -> DEFAULT_HASH.equals(u.getPasswordHash()));
        if (hasDefaultCred) {
            throw new IllegalStateException(
                    "A user still has the default V6 credential. Run bootstrap or rotate it before starting.");
        }

        // 2. No active or inactive user with bootstrapDefault=true
        boolean hasBootstrapDefault = userRepository.findAll().stream()
                .anyMatch(u -> Boolean.TRUE.equals(u.getBootstrapDefault()));
        if (hasBootstrapDefault) {
            throw new IllegalStateException(
                    "A user is still marked bootstrap_default. Complete bootstrap rotation.");
        }

        // 3. JWT secret not weak (validate effective bytes)
        if (jwtSecret == null || jwtSecret.isBlank() || jwtSecret.equals(DEV_JWT_DEFAULT)) {
            throw new IllegalStateException(
                    "JWT secret is missing or a known default. Set JWT_SECRET.");
        }
        byte[] secretBytes;
        if (jwtSecret.startsWith("base64:")) {
            try {
                secretBytes = java.util.Base64.getDecoder().decode(jwtSecret.substring("base64:".length()));
            } catch (IllegalArgumentException e) {
                throw new IllegalStateException("JWT secret has invalid base64 format.");
            }
        } else if (jwtSecret.startsWith("hex:")) {
            String hex = jwtSecret.substring("hex:".length());
            if (hex.length() % 2 != 0) {
                throw new IllegalStateException("JWT secret has invalid hex format.");
            }
            secretBytes = new byte[hex.length() / 2];
            for (int i = 0; i < secretBytes.length; i++) {
                secretBytes[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
            }
        } else {
            String value = jwtSecret.startsWith("utf8:") ? jwtSecret.substring("utf8:".length()) : jwtSecret;
            secretBytes = value.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        }
        if (secretBytes.length < 32) {
            throw new IllegalStateException(
                    "JWT secret material must be at least 32 bytes (256 bits).");
        }

        // 4. DB password not default (prod)
        if ("postgres".equals(dbPassword)) {
            throw new IllegalStateException("DB_PASSWORD must not be the default 'postgres' in production.");
        }

        // 5. CORS allowlist defined
        if (corsOrigins == null || corsOrigins.isBlank() || "*".equals(corsOrigins.trim())) {
            throw new IllegalStateException("CORS_ALLOWED_ORIGINS must be defined and not '*' in production.");
        }

        // 6. Profile contains prod
        if (!environment.acceptsProfiles(org.springframework.core.env.Profiles.of("prod"))) {
            throw new IllegalStateException("Production deployment must activate the 'prod' profile.");
        }

        log.info("DefaultCredentialGuard passed.");
    }
}