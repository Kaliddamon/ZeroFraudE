package com.frauddetection.security;

import java.util.UUID;

/**
 * Holds the current authenticated user's state resolved from the database.
 * Stored in Authentication.getDetails() so it does not replace the UUID principal
 * that controllers and SecurityAuditorAware depend on.
 */
public record AuthenticatedUserContext(
        UUID userId,
        String email,
        String role,
        boolean mustChangePassword,
        long authVersion
) {
}