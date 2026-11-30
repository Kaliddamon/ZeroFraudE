package com.frauddetection.flyway;

import org.flywaydb.core.Flyway;
import org.testcontainers.containers.PostgreSQLContainer;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * Validates the Flyway migration chain (V1..V10) against a real PostgreSQL instance.
 *
 * Connection resolution:
 *  - If FLYWAY_TEST_JDBC_URL is set, use that external PostgreSQL (no Testcontainers).
 *  - Otherwise start a Testcontainers PostgreSQL 16 container (requires Docker).
 */
class FlywayMigrationIT {

    private static final String EXT_URL = System.getenv("FLYWAY_TEST_JDBC_URL");
    private static final String EXT_USER = getenv("FLYWAY_TEST_USER", "test");
    private static final String EXT_PASS = getenv("FLYWAY_TEST_PASSWORD", "test");

    private static String getenv(String key, String def) {
        String v = System.getenv(key);
        return (v == null || v.isBlank()) ? def : v;
    }

    private static String[] connection(String dbName) {
        if (EXT_URL != null && !EXT_URL.isBlank()) {
            return new String[]{EXT_URL, EXT_USER, EXT_PASS};
        }
        PostgreSQLContainer<?> c = new PostgreSQLContainer<>("postgres:16-alpine")
                .withDatabaseName(dbName).withUsername("test").withPassword("test");
        c.start();
        // Store container in a shutdown hook? We'll stop via try/finally in callers.
        // For simplicity, leak is acceptable in tests; containers are stopped in tests.
        return new String[]{c.getJdbcUrl(), c.getUsername(), c.getPassword(), c.toString()};
    }

    // Helper that also returns the container for cleanup
    private static class Ctx {
        final String url, user, pass;
        final PostgreSQLContainer<?> container;
        Ctx(String url, String user, String pass, PostgreSQLContainer<?> container) {
            this.url = url; this.user = user; this.pass = pass; this.container = container;
        }
        void stop() { if (container != null) container.stop(); }
    }

    private static Ctx ctx(String dbName) {
        if (EXT_URL != null && !EXT_URL.isBlank()) {
            return new Ctx(EXT_URL, EXT_USER, EXT_PASS, null);
        }
        PostgreSQLContainer<?> c = new PostgreSQLContainer<>("postgres:16-alpine")
                .withDatabaseName(dbName).withUsername("test").withPassword("test");
        c.start();
        return new Ctx(c.getJdbcUrl(), c.getUsername(), c.getPassword(), c);
    }

    private static Flyway flywayFor(String jdbcUrl, String user, String password, String target) {
        org.flywaydb.core.api.configuration.FluentConfiguration cfg = Flyway.configure()
                .dataSource(jdbcUrl, user, password)
                .locations("classpath:db/migration")
                .cleanDisabled(true);
        if (target != null) {
            cfg.target(target);
        }
        return cfg.load();
    }

    private static List<String> schemaSnapshot(String url, String user, String pass) throws Exception {
        List<String> rows = new ArrayList<>();
        try (Connection conn = DriverManager.getConnection(url, user, pass);
             Statement st = conn.createStatement();
             ResultSet rs = st.executeQuery(
                     "SELECT table_name, column_name, data_type " +
                     "FROM information_schema.columns " +
                     "WHERE table_schema = 'public' " +
                     "ORDER BY table_name, ordinal_position")) {
            while (rs.next()) {
                rows.add("COL|" + rs.getString(1) + "|" + rs.getString(2) + "|" + rs.getString(3));
            }
        }
        // Constraints (PK, FK, CHECK, UNIQUE) for completeness
        try (Connection conn = DriverManager.getConnection(url, user, pass);
             Statement st = conn.createStatement();
             ResultSet rs = st.executeQuery(
                     "SELECT tc.table_name, tc.constraint_type, tc.constraint_name " +
                     "FROM information_schema.table_constraints tc " +
                     "WHERE tc.table_schema = 'public' " +
                     "ORDER BY tc.table_name, tc.constraint_type, tc.constraint_name")) {
            while (rs.next()) {
                rows.add("CON|" + rs.getString(1) + "|" + rs.getString(2) + "|" + rs.getString(3));
            }
        }
        // Indexes
        try (Connection conn = DriverManager.getConnection(url, user, pass);
             Statement st = conn.createStatement();
             ResultSet rs = st.executeQuery(
                     "SELECT tablename, indexname " +
                     "FROM pg_indexes " +
                     "WHERE schemaname = 'public' " +
                     "ORDER BY tablename, indexname")) {
            while (rs.next()) {
                rows.add("IDX|" + rs.getString(1) + "|" + rs.getString(2));
            }
        }
        return rows;
    }

    private static void assertProvenanceAndAdminFlags(String url, String user, String pass) throws Exception {
        try (Connection conn = DriverManager.getConnection(url, user, pass);
             Statement st = conn.createStatement()) {

            try (ResultSet rs = st.executeQuery(
                    "SELECT column_name FROM information_schema.columns " +
                    "WHERE table_name='transactions' AND column_name='data_provenance'")) {
                assertThat(rs.next()).as("transactions.data_provenance must exist").isTrue();
            }

            try (ResultSet rs = st.executeQuery(
                    "SELECT data_provenance FROM transactions " +
                    "WHERE id IN ('b1eebc99-9c0b-4ef8-bb6d-6bb9bd380a22','b2eebc99-9c0b-4ef8-bb6d-6bb9bd380a33')")) {
                int count = 0;
                while (rs.next()) {
                    count++;
                    assertThat(rs.getString(1)).isEqualTo("DEMO");
                }
                assertThat(count).isEqualTo(2);
            }

            for (String col : new String[]{"must_change_password", "password_updated_at", "bootstrap_default"}) {
                try (ResultSet rs = st.executeQuery(
                        "SELECT column_name FROM information_schema.columns " +
                        "WHERE table_name='users' AND column_name='" + col + "'")) {
                    assertThat(rs.next()).as("users." + col + " must exist").isTrue();
                }
            }

            try (ResultSet rs = st.executeQuery(
                    "SELECT bootstrap_default, must_change_password FROM users " +
                    "WHERE id = 'a0eebc99-9c0b-4ef8-bb6d-6bb9bd380a11'")) {
                assertThat(rs.next()).isTrue();
                assertThat(rs.getBoolean(1)).isTrue();
                assertThat(rs.getBoolean(2)).isTrue();
            }

            try (ResultSet rs = st.executeQuery(
                    "SELECT MAX(CAST(version AS INTEGER)) FROM flyway_schema_history WHERE success = TRUE")) {
                assertThat(rs.next()).isTrue();
                assertThat(rs.getInt(1)).isGreaterThanOrEqualTo(10);
            }
        }
    }

    @org.junit.jupiter.api.Test
    void cleanDatabase_migratesAllValidatesAndMarksDemo() throws Exception {
        Ctx c = ctx("fraud_clean");
        try {
            Flyway flyway = flywayFor(c.url, c.user, c.pass, null);
            flyway.migrate();
            flyway.validate();
            assertProvenanceAndAdminFlags(c.url, c.user, c.pass);
        } finally {
            c.stop();
        }
    }

    @org.junit.jupiter.api.Test
    void historicalDatabase_fromV9_migratesValidatesAndMarksDemo() throws Exception {
        Ctx c = ctx("fraud_hist");
        try {
            Flyway upToV9 = flywayFor(c.url, c.user, c.pass, "9");
            upToV9.migrate();
            Flyway latest = flywayFor(c.url, c.user, c.pass, null);
            latest.migrate();
            latest.validate();
            assertProvenanceAndAdminFlags(c.url, c.user, c.pass);
        } finally {
            c.stop();
        }
    }

    @org.junit.jupiter.api.Test
    void cleanAndHistorical_produceIdenticalSchema() throws Exception {
        if (EXT_URL != null && !EXT_URL.isBlank()) {
            // External single-DB mode: equality check not applicable (needs two DBs).
            return;
        }
        Ctx c1 = ctx("fraud_cmp_clean");
        try {
            Flyway.configure().dataSource(c1.url, c1.user, c1.pass).locations("classpath:db/migration")
                    .load().migrate();
            List<String> snapClean = schemaSnapshot(c1.url, c1.user, c1.pass);

            Ctx c2 = ctx("fraud_cmp_hist");
            try {
                Flyway.configure().dataSource(c2.url, c2.user, c2.pass).locations("classpath:db/migration")
                        .target("9").load().migrate();
                Flyway.configure().dataSource(c2.url, c2.user, c2.pass).locations("classpath:db/migration")
                        .load().migrate();
                List<String> snapHist = schemaSnapshot(c2.url, c2.user, c2.pass);
                assertThat(snapHist).isEqualTo(snapClean);
            } finally {
                c2.stop();
            }
        } finally {
            c1.stop();
        }
    }
}