package com.frauddetection.security;

import com.frauddetection.domain.User;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.JwtException;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Date;
import java.util.UUID;

/**
 * JWT token generation and validation.
 * Per TDD §16: HS256 signing, 24h expiration, stateless.
 *
 * Secret format (explicit prefix):
 *   base64:<base64>  -> decoded bytes must be >= 32
 *   hex:<hex>        -> decoded bytes must be >= 32 (>= 64 hex chars)
 *   utf8:<text>      -> UTF-8 bytes must be >= 32
 *   (no prefix)      -> treated as utf8: (backward compatible)
 */
@Service
public class JwtService {

    private final SecretKey signingKey;
    private final long expirationMs;

    public JwtService(@Value("${jwt.secret}") String secret,
                       @Value("${jwt.expiration-ms}") long expirationMs) {
        byte[] keyBytes = decodeSecret(secret);
        if (keyBytes.length < 32) {
            throw new IllegalStateException(
                    "JWT secret material must be at least 32 bytes (256 bits). " +
                    "Use format base64:, hex: or utf8: with sufficient length.");
        }
        this.signingKey = Keys.hmacShaKeyFor(keyBytes);
        this.expirationMs = expirationMs;
    }

    private static byte[] decodeSecret(String secret) {
        if (secret == null || secret.isBlank()) {
            throw new IllegalStateException("JWT secret must not be blank");
        }
        if (secret.startsWith("base64:")) {
            return Base64.getDecoder().decode(secret.substring("base64:".length()));
        }
        if (secret.startsWith("hex:")) {
            String hex = secret.substring("hex:".length());
            if (hex.length() % 2 != 0) {
                throw new IllegalStateException("Invalid hex JWT secret");
            }
            byte[] out = new byte[hex.length() / 2];
            for (int i = 0; i < out.length; i++) {
                out[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
            }
            return out;
        }
        String value = secret.startsWith("utf8:") ? secret.substring("utf8:".length()) : secret;
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public String generateToken(User user) {
        Date now = new Date();
        Date expiry = new Date(now.getTime() + expirationMs);

        return Jwts.builder()
                .subject(user.getId().toString())
                .claim("email", user.getEmail())
                .claim("role", user.getRole().name())
                .claim("must_change_password", Boolean.TRUE.equals(user.getMustChangePassword()))
                .claim("auth_version", user.getAuthVersion() != null ? user.getAuthVersion() : 0L)
                .issuedAt(now)
                .expiration(expiry)
                .signWith(signingKey)
                .compact();
    }

    public UUID extractUserId(String token) {
        return UUID.fromString(extractClaims(token).getSubject());
    }

    public String extractEmail(String token) {
        return extractClaims(token).get("email", String.class);
    }

    public String extractRole(String token) {
        return extractClaims(token).get("role", String.class);
    }

    public boolean extractMustChangePassword(String token) {
        Boolean v = extractClaims(token).get("must_change_password", Boolean.class);
        return v != null && v;
    }

    public long extractAuthVersion(String token) {
        Number v = extractClaims(token).get("auth_version", Number.class);
        return v != null ? v.longValue() : 0L;
    }

    public boolean isTokenValid(String token) {
        try {
            Claims claims = extractClaims(token);
            return claims.getExpiration().after(new Date());
        } catch (JwtException | IllegalArgumentException e) {
            return false;
        }
    }

    public long getExpirationMs() {
        return expirationMs;
    }

    private Claims extractClaims(String token) {
        return Jwts.parser()
                .verifyWith(signingKey)
                .build()
                .parseSignedClaims(token)
                .getPayload();
    }
}