package com.frauddetection.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.frauddetection.dto.response.ErrorResponse;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.time.Instant;
import java.util.Set;

/**
 * Blocks all requests except login and password change when the authenticated
 * user has mustChangePassword=true. Uses the DB-resolved state from JwtAuthFilter.
 */
public class MustChangePasswordFilter extends OncePerRequestFilter {

    private static final Set<String> ALLOWED_PATHS = Set.of(
            "/api/v1/auth/login",
            "/api/v1/auth/password"
    );

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                     HttpServletResponse response,
                                     FilterChain filterChain) throws ServletException, IOException {

        if ("OPTIONS".equalsIgnoreCase(request.getMethod())) {
            filterChain.doFilter(request, response);
            return;
        }

        String path = request.getRequestURI();
        if (ALLOWED_PATHS.contains(path)) {
            filterChain.doFilter(request, response);
            return;
        }

        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated()) {
            filterChain.doFilter(request, response);
            return;
        }

        Object ctx = request.getAttribute("authenticatedUserContext");
        boolean mustChange = false;
        if (ctx instanceof AuthenticatedUserContext auc) {
            mustChange = auc.mustChangePassword();
        }

        if (!mustChange) {
            filterChain.doFilter(request, response);
            return;
        }

        throw new org.springframework.security.access.AccessDeniedException("PASSWORD_CHANGE_REQUIRED");
    }
}