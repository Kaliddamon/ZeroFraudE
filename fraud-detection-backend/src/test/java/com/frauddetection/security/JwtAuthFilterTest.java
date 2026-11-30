package com.frauddetection.security;

import com.frauddetection.domain.User;
import com.frauddetection.domain.enums.Role;
import com.frauddetection.repository.UserRepository;
import jakarta.servlet.FilterChain;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.core.context.SecurityContextHolder;

import java.util.Optional;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class JwtAuthFilterTest {

    private JwtService jwtService;
    private UserRepository userRepository;
    private JwtAuthFilter filter;

    @BeforeEach
    void setUp() {
        jwtService = mock(JwtService.class);
        userRepository = mock(UserRepository.class);
        filter = new JwtAuthFilter(jwtService, userRepository);
        SecurityContextHolder.clearContext();
    }

    @Test
    void setsSecurityContextWhenTokenValidAndUserActive() throws Exception {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).authVersion(0L).mustChangePassword(false).build();

        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getHeader("Authorization")).thenReturn("Bearer token123");
        when(jwtService.isTokenValid("token123")).thenReturn(true);
        when(jwtService.extractUserId("token123")).thenReturn(userId);
        when(jwtService.extractAuthVersion("token123")).thenReturn(0L);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));

        filter.doFilter(req, res, chain);

        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNotNull();
        assertThat(SecurityContextHolder.getContext().getAuthentication().getPrincipal()).isEqualTo(userId);
        verify(chain).doFilter(req, res);
    }

    @Test
    void doesNotSetContextWhenTokenInvalid() throws Exception {
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getHeader("Authorization")).thenReturn("Bearer bad");
        when(jwtService.isTokenValid("bad")).thenReturn(false);

        filter.doFilter(req, res, chain);

        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
        verify(chain).doFilter(req, res);
    }

    @Test
    void doesNotSetContextWhenUserInactive() throws Exception {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(false).authVersion(0L).build();

        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getHeader("Authorization")).thenReturn("Bearer token123");
        when(jwtService.isTokenValid("token123")).thenReturn(true);
        when(jwtService.extractUserId("token123")).thenReturn(userId);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));

        filter.doFilter(req, res, chain);

        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
    }

    @Test
    void doesNotSetContextWhenAuthVersionMismatch() throws Exception {
        UUID userId = UUID.randomUUID();
        User user = User.builder().id(userId).email("a@b.com").role(Role.ADMIN)
                .active(true).authVersion(2L).build();

        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getHeader("Authorization")).thenReturn("Bearer token123");
        when(jwtService.isTokenValid("token123")).thenReturn(true);
        when(jwtService.extractUserId("token123")).thenReturn(userId);
        when(jwtService.extractAuthVersion("token123")).thenReturn(1L);
        when(userRepository.findById(userId)).thenReturn(Optional.of(user));

        filter.doFilter(req, res, chain);

        assertThat(SecurityContextHolder.getContext().getAuthentication()).isNull();
    }

    @Test
    void returns503WhenDatabaseUnavailable() throws Exception {
        UUID userId = UUID.randomUUID();
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getHeader("Authorization")).thenReturn("Bearer token123");
        when(jwtService.isTokenValid("token123")).thenReturn(true);
        when(jwtService.extractUserId("token123")).thenReturn(userId);
        when(userRepository.findById(userId)).thenThrow(new RuntimeException("DB down"));

        filter.doFilter(req, res, chain);

        org.mockito.Mockito.verify(res).setStatus(503);
    }
}