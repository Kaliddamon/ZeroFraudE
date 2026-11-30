package com.frauddetection.config;

import org.springframework.context.ApplicationContextInitializer;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.Environment;

import java.util.Set;

/**
 * Validates profile compatibility before the application context is fully created,
 * ensuring Flyway does not run on an incompatible profile combination.
 */
public class ProfileCompatibilityInitializer implements ApplicationContextInitializer<ConfigurableApplicationContext> {

    @Override
    public void initialize(ConfigurableApplicationContext applicationContext) {
        Environment env = applicationContext.getEnvironment();
        Set<String> profiles = Set.of(env.getActiveProfiles());

        if (profiles.contains("dev") && profiles.contains("prod")) {
            throw new IllegalStateException("Incompatible profiles: dev and prod cannot be active simultaneously");
        }
        if (profiles.contains("test") && profiles.contains("prod")) {
            throw new IllegalStateException("Incompatible profiles: test and prod cannot be active simultaneously");
        }
        if (profiles.contains("dev") && profiles.contains("test")) {
            throw new IllegalStateException("Incompatible profiles: dev and test cannot be active simultaneously");
        }
    }
}