package com.frauddetection.domain;

import com.frauddetection.domain.enums.Role;
import jakarta.persistence.*;
import lombok.*;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

import java.time.Instant;
import java.util.UUID;

/**
 * Represents an analyst or administrator who accesses the fraud detection system.
 * NOT an e-commerce customer — the e-commerce user is identified by externalUserId in Transaction.
 */
@Entity
@Table(name = "users")
@EntityListeners(AuditingEntityListener.class)
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class User {

    @Id
    @Column(nullable = false, updatable = false)
    private UUID id;

    @Column(nullable = false, unique = true, length = 255)
    private String email;

    @Column(name = "password_hash", nullable = false, length = 255)
    private String passwordHash;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private Role role;

    @Column(nullable = false)
    @Builder.Default
    private Boolean active = true;

    @Column(name = "must_change_password", nullable = false)
    @Builder.Default
    private Boolean mustChangePassword = false;

    @Column(name = "password_updated_at")
    private Instant passwordUpdatedAt;

    @Column(name = "bootstrap_default", nullable = false)
    @Builder.Default
    private Boolean bootstrapDefault = false;

    @Column(name = "auth_version", nullable = false)
    @Builder.Default
    private Long authVersion = 0L;

    @CreatedDate
    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @PrePersist
    public void prePersist() {
        if (id == null) {
            id = UUID.randomUUID();
        }
        if (mustChangePassword == null) {
            mustChangePassword = false;
        }
        if (bootstrapDefault == null) {
            bootstrapDefault = false;
        }
        if (authVersion == null) {
            authVersion = 0L;
        }
        if (active == null) {
            active = true;
        }
    }
}