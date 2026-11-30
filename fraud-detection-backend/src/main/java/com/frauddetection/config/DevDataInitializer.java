package com.frauddetection.config;

import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.Role;
import com.frauddetection.repository.UserRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

import java.util.UUID;

@Component
@Order(2)
@org.springframework.context.annotation.Profile("dev & !prod & !test")
public class DevDataInitializer implements ApplicationRunner {

    private static final Logger log = LoggerFactory.getLogger(DevDataInitializer.class);
    private static final String DEFAULT_HASH = "$2b$12$H/hFnDw7/Y9WZpitUuVqRu8pfX05yU/7NI8UI8Ew60Jgy805xb7mi";
    private static final UUID SEEDED_ADMIN_ID = UUID.fromString("a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11");

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;

    @Value("${DEV_ADMIN_EMAIL:}")
    private String devEmail;

    @Value("${DEV_ADMIN_PASSWORD:}")
    private String devPassword;

    public DevDataInitializer(UserRepository userRepository, PasswordEncoder passwordEncoder) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Override
    public void run(ApplicationArguments args) {
        // Rotate seeded admin if it still has the default hash
        userRepository.findById(SEEDED_ADMIN_ID).ifPresent(seeded -> {
            if (DEFAULT_HASH.equals(seeded.getPasswordHash())) {
                if (devPassword == null || devPassword.isBlank()) {
                    throw new IllegalStateException(
                            "DEV_ADMIN_PASSWORD must be set in dev profile: the seeded admin still has the default credential.");
                }
                seeded.setPasswordHash(passwordEncoder.encode(devPassword));
                seeded.setBootstrapDefault(false);
                seeded.setMustChangePassword(true);
                userRepository.save(seeded);
                log.info("Rotated default admin credential in dev for {}", seeded.getEmail());
            }
        });

        // Create dev admin if configured
        if (devEmail != null && !devEmail.isBlank() && devPassword != null && !devPassword.isBlank()) {
            if (!userRepository.existsByEmail(devEmail)) {
                User admin = User.builder()
                        .id(UUID.randomUUID())
                        .email(devEmail)
                        .passwordHash(passwordEncoder.encode(devPassword))
                        .role(Role.ADMIN)
                        .active(true)
                        .mustChangePassword(false)
                        .bootstrapDefault(false)
                        .authVersion(0L)
                        .build();
                userRepository.save(admin);
                log.info("Created dev admin: {}", devEmail);
            }
        } else {
            log.warn("DEV_ADMIN_EMAIL/DEV_ADMIN_PASSWORD not set; skipping dev admin creation");
        }
    }
}