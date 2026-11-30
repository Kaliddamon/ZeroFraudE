package com.frauddetection.config;

import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.Role;
import com.frauddetection.repository.UserRepository;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AdminBootstrapRunnerTest {

    private UserRepository userRepository;
    private PasswordEncoder passwordEncoder;
    private EntityManager entityManager;
    private AdminBootstrapRunner runner;

    @BeforeEach
    void setUp() {
        userRepository = mock(UserRepository.class);
        passwordEncoder = mock(PasswordEncoder.class);
        entityManager = mock(EntityManager.class);
        runner = new AdminBootstrapRunner(userRepository, passwordEncoder, entityManager);
        ReflectionTestUtils.setField(runner, "bootstrapEmail", "admin@test.com");
        ReflectionTestUtils.setField(runner, "bootstrapPassword", "securePassword123");
        when(entityManager.createNativeQuery(anyString())).thenReturn(mock(jakarta.persistence.Query.class));
        when(entityManager.createNativeQuery(anyString()).getSingleResult()).thenReturn(1);
    }

    @Test
    void failsWhenCredentialsMissing() {
        ReflectionTestUtils.setField(runner, "bootstrapEmail", "");
        ReflectionTestUtils.setField(runner, "bootstrapPassword", "securePassword123");
        assertThatThrownBy(() -> runner.run(null))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("must be set");
    }

    @Test
    void failsWhenPasswordTooShort() {
        ReflectionTestUtils.setField(runner, "bootstrapPassword", "short");
        assertThatThrownBy(() -> runner.run(null))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("at least 12");
    }

    @Test
    void failsWhenEmailBelongsToNonAdmin() {
        User existing = User.builder().id(UUID.randomUUID()).email("admin@test.com")
                .role(Role.ANALYST).active(true).passwordHash("hash").build();
        when(userRepository.findByEmail("admin@test.com")).thenReturn(Optional.of(existing));

        assertThatThrownBy(() -> runner.run(null))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("non-admin");
    }

    @Test
    void createsAdminWhenNoneExist() {
        when(userRepository.findByEmail("admin@test.com")).thenReturn(Optional.empty());
        when(userRepository.findById(any(UUID.class))).thenReturn(Optional.empty());
        when(userRepository.findAll()).thenReturn(List.of());
        when(passwordEncoder.encode("securePassword123")).thenReturn("encoded");

        runner.run(null);

        verify(userRepository).save(org.mockito.ArgumentMatchers.argThat(u ->
                u.getEmail().equals("admin@test.com") && u.getRole() == Role.ADMIN));
    }

    @Test
    void skipsCreationWhenActiveAdminExists() {
        User existingAdmin = User.builder().id(UUID.randomUUID()).email("other@test.com")
                .role(Role.ADMIN).active(true).passwordHash("hash").build();
        when(userRepository.findByEmail("admin@test.com")).thenReturn(Optional.empty());
        when(userRepository.findById(any(UUID.class))).thenReturn(Optional.empty());
        when(userRepository.findAll()).thenReturn(List.of(existingAdmin));

        runner.run(null);

        verify(userRepository, never()).save(org.mockito.ArgumentMatchers.argThat(u ->
                u.getEmail().equals("admin@test.com")));
    }
}