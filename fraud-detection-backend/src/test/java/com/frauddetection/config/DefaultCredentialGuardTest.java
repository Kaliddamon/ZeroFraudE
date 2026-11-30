package com.frauddetection.config;

import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.Role;
import com.frauddetection.repository.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.core.env.Environment;
import org.springframework.core.env.Profiles;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class DefaultCredentialGuardTest {

    private static final String DEFAULT_HASH = "$2b$12$H/hFnDw7/Y9WZpitUuVqRu8pfX05yU/7NI8UI8Ew60Jgy805xb7mi";

    @Test
    void failsWhenDefaultHashPresent() {
        UserRepository repo = mock(UserRepository.class);
        Environment env = mock(Environment.class);
        when(env.acceptsProfiles(Profiles.of("prod"))).thenReturn(true);
        User u = User.builder().id(java.util.UUID.randomUUID()).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash(DEFAULT_HASH).build();
        when(repo.findAll()).thenReturn(List.of(u));

        DefaultCredentialGuard guard = new DefaultCredentialGuard(repo, env);
        // inject jwt secret via reflection
        setField(guard, "jwtSecret", "base64:" + java.util.Base64.getEncoder().encodeToString(new byte[32]));
        setField(guard, "dbPassword", "secret");
        setField(guard, "corsOrigins", "https://example.com");

        assertThatThrownBy(() -> guard.run(null))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("default V6 credential");
    }

    @Test
    void failsWhenBootstrapDefaultTrue() {
        UserRepository repo = mock(UserRepository.class);
        Environment env = mock(Environment.class);
        when(env.acceptsProfiles(Profiles.of("prod"))).thenReturn(true);
        User u = User.builder().id(java.util.UUID.randomUUID()).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("other-hash").bootstrapDefault(true).build();
        when(repo.findAll()).thenReturn(List.of(u));

        DefaultCredentialGuard guard = new DefaultCredentialGuard(repo, env);
        setField(guard, "jwtSecret", "base64:" + java.util.Base64.getEncoder().encodeToString(new byte[32]));
        setField(guard, "dbPassword", "secret");
        setField(guard, "corsOrigins", "https://example.com");

        assertThatThrownBy(() -> guard.run(null))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("bootstrap_default");
    }

    @Test
    void failsWhenJwtSecretTooShort() {
        UserRepository repo = mock(UserRepository.class);
        Environment env = mock(Environment.class);
        when(env.acceptsProfiles(Profiles.of("prod"))).thenReturn(true);
        when(repo.findAll()).thenReturn(List.of());

        DefaultCredentialGuard guard = new DefaultCredentialGuard(repo, env);
        setField(guard, "jwtSecret", "short");
        setField(guard, "dbPassword", "secret");
        setField(guard, "corsOrigins", "https://example.com");

        assertThatThrownBy(() -> guard.run(null))
                .isInstanceOf(IllegalStateException.class)
                .hasMessageContaining("JWT secret");
    }

    @Test
    void passesWhenAllSafe() {
        UserRepository repo = mock(UserRepository.class);
        Environment env = mock(Environment.class);
        when(env.acceptsProfiles(Profiles.of("prod"))).thenReturn(true);
        User u = User.builder().id(java.util.UUID.randomUUID()).email("a@b.com").role(Role.ADMIN)
                .active(true).passwordHash("safe-hash").bootstrapDefault(false).build();
        when(repo.findAll()).thenReturn(List.of(u));

        DefaultCredentialGuard guard = new DefaultCredentialGuard(repo, env);
        setField(guard, "jwtSecret", "base64:" + java.util.Base64.getEncoder().encodeToString(new byte[32]));
        setField(guard, "dbPassword", "secret");
        setField(guard, "corsOrigins", "https://example.com");

        guard.run(null); // should not throw
    }

    private static void setField(Object target, String name, Object value) {
        try {
            java.lang.reflect.Field f = target.getClass().getDeclaredField(name);
            f.setAccessible(true);
            f.set(target, value);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }
}