package com.frauddetection.security;

import jakarta.servlet.FilterChain;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class MustChangePasswordFilterTest {

    private MustChangePasswordFilter filter;

    @BeforeEach
    void setUp() {
        filter = new MustChangePasswordFilter();
        SecurityContextHolder.clearContext();
    }

    @Test
    void allowsOptionsRequests() throws Exception {
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getMethod()).thenReturn("OPTIONS");
        when(req.getRequestURI()).thenReturn("/api/v1/transactions");

        filter.doFilter(req, res, chain);
        verify(chain).doFilter(req, res);
    }

    @Test
    void allowsAllowedPaths() throws Exception {
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getMethod()).thenReturn("GET");
        when(req.getRequestURI()).thenReturn("/api/v1/auth/login");

        filter.doFilter(req, res, chain);
        verify(chain).doFilter(req, res);
    }

    @Test
    void allowsWhenNoMustChange() throws Exception {
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getMethod()).thenReturn("GET");
        when(req.getRequestURI()).thenReturn("/api/v1/transactions");
        when(req.getAttribute("authenticatedUserContext")).thenReturn(
                new AuthenticatedUserContext(java.util.UUID.randomUUID(), "a@b.com", "ADMIN", false, 0L));

        Authentication auth = mock(Authentication.class);
        when(auth.isAuthenticated()).thenReturn(true);
        SecurityContextHolder.getContext().setAuthentication(auth);

        filter.doFilter(req, res, chain);
        verify(chain).doFilter(req, res);
    }

    @Test
    void blocksWhenMustChange() throws Exception {
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getMethod()).thenReturn("GET");
        when(req.getRequestURI()).thenReturn("/api/v1/transactions");
        when(req.getAttribute("authenticatedUserContext")).thenReturn(
                new AuthenticatedUserContext(java.util.UUID.randomUUID(), "a@b.com", "ADMIN", true, 0L));

        Authentication auth = mock(Authentication.class);
        when(auth.isAuthenticated()).thenReturn(true);
        SecurityContextHolder.getContext().setAuthentication(auth);

        org.junit.jupiter.api.Assertions.assertThrows(AccessDeniedException.class, () ->
                filter.doFilter(req, res, chain));

    }

    @Test
    void blocksNonAllowlistedPath() throws Exception {
        HttpServletRequest req = mock(HttpServletRequest.class);
        HttpServletResponse res = mock(HttpServletResponse.class);
        FilterChain chain = mock(FilterChain.class);
        when(req.getMethod()).thenReturn("GET");
        when(req.getRequestURI()).thenReturn("/api/v1/users/123/behavior");
        when(req.getAttribute("authenticatedUserContext")).thenReturn(
                new AuthenticatedUserContext(java.util.UUID.randomUUID(), "a@b.com", "ADMIN", true, 0L));

        Authentication auth = mock(Authentication.class);
        when(auth.isAuthenticated()).thenReturn(true);
        SecurityContextHolder.getContext().setAuthentication(auth);

        org.junit.jupiter.api.Assertions.assertThrows(AccessDeniedException.class, () ->
                filter.doFilter(req, res, chain));
    }
}