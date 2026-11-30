package com.frauddetection.config;

import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.Role;
import com.frauddetection.repository.UserRepository;
import jakarta.persistence.EntityManager;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Component
@Order(1)
@org.springframework.context.annotation.Profile("prod & !dev & !test")
@org.springframework.boot.autoconfigure.condition.ConditionalOnProperty(name = "app.bootstrap.enabled", havingValue = "true")
public class AdminBootstrapRunner implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(AdminBootstrapRunner.class);
    private static final String DEFAULT_HASH = "$2b$12$H/hFnDw7/Y9WZpitUuVqRu8pfX05yU/7NI8UI8Ew60Jgy805xb7mi";
    private static final UUID SEEDED_ADMIN_ID = UUID.fromString("a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11");

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final EntityManager entityManager;

    @Value("${app.bootstrap.admin-email:}")
    private String bootstrapEmail;

    @Value("${app.bootstrap.admin-password:}")
    private String bootstrapPassword;

    public AdminBootstrapRunner(UserRepository userRepository, PasswordEncoder passwordEncoder, EntityManager entityManager) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.entityManager = entityManager;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (bootstrapEmail == null || bootstrapEmail.isBlank() || bootstrapPassword == null || bootstrapPassword.isBlank()) {
            throw new IllegalStateException("APP_BOOTSTRAP_ADMIN_EMAIL and APP_BOOTSTRAP_ADMIN_PASSWORD must be set when app.bootstrap.enabled=true");
        }
        if (bootstrapPassword.length() < 12) {
            throw new IllegalStateException("Bootstrap admin password must be at least 12 characters");
        }

        // Advisory lock for concurrency
        entityManager.createNativeQuery("SELECT pg_advisory_xact_lock(42)").getSingleResult();

        // Scenario: email belongs to non-admin user -> fail
        userRepository.findByEmail(bootstrapEmail).ifPresent(existing -> {
            if (existing.getRole() != Role.ADMIN) {
                throw new IllegalStateException("Bootstrap email belongs to a non-admin user: " + bootstrapEmail);
            }
        });

        // Rotate seeded admin if still using default hash
        userRepository.findById(SEEDED_ADMIN_ID).ifPresent(seeded -> {
            if (DEFAULT_HASH.equals(seeded.getPasswordHash())) {
                seeded.setPasswordHash(passwordEncoder.encode(bootstrapPassword));
                seeded.setBootstrapDefault(false);
                seeded.setMustChangePassword(false);
                seeded.setAuthVersion((seeded.getAuthVersion() != null ? seeded.getAuthVersion() : 0L) + 1);
                userRepository.save(seeded);
                log.info("Rotated default admin credential for {}", seeded.getEmail());
            } else {
                // Already rotated; ensure marker is false
                if (Boolean.TRUE.equals(seeded.getBootstrapDefault())) {
                    seeded.setBootstrapDefault(false);
                    userRepository.save(seeded);
                }
            }
            if (!Boolean.TRUE.equals(seeded.getActive())) {
                // keep inactive but rotated
                seeded.setMustChangePassword(true);
                userRepository.save(seeded);
            }
        });

        // Create new admin if none active
        long activeAdmins = userRepository.findAll().stream()
                .filter(u -> u.getRole() == Role.ADMIN && Boolean.TRUE.equals(u.getActive()))
                .count();

        if (activeAdmins == 0) {
            User admin = User.builder()
                    .id(UUID.randomUUID())
                    .email(bootstrapEmail)
                    .passwordHash(passwordEncoder.encode(bootstrapPassword))
                    .role(Role.ADMIN)
                    .active(true)
                    .mustChangePassword(false)
                    .bootstrapDefault(false)
                    .authVersion(0L)
                    .build();
            userRepository.save(admin);
            log.info("Created bootstrap admin: {}", bootstrapEmail);
        } else {
            log.info("Active admin(s) already exist; skipping creation");
        }
    }
}