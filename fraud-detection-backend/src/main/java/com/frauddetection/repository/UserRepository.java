package com.frauddetection.repository;

import com.frauddetection.domain.User;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
public interface UserRepository extends JpaRepository<User, UUID> {

    Optional<User> findByEmail(String email);

    boolean existsByEmail(String email);

    @org.springframework.data.jpa.repository.Modifying(clearAutomatically = true, flushAutomatically = true)
    @org.springframework.data.jpa.repository.Query(
            "UPDATE User u SET u.passwordHash = :hash, u.mustChangePassword = false, " +
            "u.passwordUpdatedAt = :now, u.authVersion = u.authVersion + 1 " +
            "WHERE u.id = :id AND u.passwordHash = :currentHash AND u.authVersion = :expectedVersion")
    int updatePasswordAndIncrementVersion(
            @org.springframework.data.repository.query.Param("id") UUID id,
            @org.springframework.data.repository.query.Param("hash") String hash,
            @org.springframework.data.repository.query.Param("now") java.time.Instant now,
            @org.springframework.data.repository.query.Param("currentHash") String currentHash,
            @org.springframework.data.repository.query.Param("expectedVersion") long expectedVersion);

    @org.springframework.data.jpa.repository.Modifying(clearAutomatically = true, flushAutomatically = true)
    @org.springframework.data.jpa.repository.Query(
            "UPDATE User u SET u.mustChangePassword = :mustChange, u.authVersion = u.authVersion + 1 " +
            "WHERE u.id = :id")
    int setMustChangePasswordAndIncrementVersion(
            @org.springframework.data.repository.query.Param("id") UUID id,
            @org.springframework.data.repository.query.Param("mustChange") boolean mustChange);
}
