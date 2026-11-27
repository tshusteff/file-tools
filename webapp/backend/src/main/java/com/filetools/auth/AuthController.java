package com.filetools.auth;

import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import com.google.api.client.googleapis.auth.oauth2.GoogleIdToken;
import com.google.api.client.googleapis.auth.oauth2.GoogleIdTokenVerifier;
import com.google.api.client.http.javanet.NetHttpTransport;
import com.google.api.client.json.gson.GsonFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Collections;
import java.util.Map;


@RestController
@RequestMapping("/api/auth")
public class AuthController {

    static final String DEMO_EMAIL = "demo@filetools.local";
    static final String DEMO_PASSWORD = "changeme";
    private final GoogleIdTokenVerifier verifier;
    private final JwtService jwtService;

    public AuthController(@Value("${google.client-id}") String clientId,
                            JwtService jwtService) {
        this.verifier = new GoogleIdTokenVerifier.Builder(
                new NetHttpTransport(), GsonFactory.getDefaultInstance())
            .setAudience(Collections.singletonList(clientId))
            .build();
        this.jwtService = jwtService;
    }

    @PostMapping("/login")
    public ResponseEntity<LoginResponse> login(@Valid @RequestBody LoginRequest request) {
        String email = request.email().trim().toLowerCase(Locale.ROOT);
        boolean emailMatches = secureEquals(DEMO_EMAIL, email);
        boolean passwordMatches = secureEquals(DEMO_PASSWORD, request.password());
        if (!emailMatches || !passwordMatches) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                    .body(LoginResponse.failure("Email or password is incorrect."));
        }
        String token = jwtService.generateToken(email, "Demo User");
        return ResponseEntity.ok(LoginResponse.success(email, token));
    }

    private static boolean secureEquals(String expected, String actual) {
        return MessageDigest.isEqual(sha256(expected), sha256(actual == null ? "" : actual));
    }

    private static byte[] sha256(String value) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    @PostMapping("/google")
    public ResponseEntity<?> authenticateWithGoogle(@RequestBody Map<String, String> body) {
        try {
            String rawToken = body.get("token");
            if (rawToken == null || rawToken.isBlank()) {
                return ResponseEntity.badRequest().body("Missing token");
            }

            GoogleIdToken idToken = verifier.verify(rawToken);
            if (idToken == null) {
                return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body("Invalid Google token");
            }

            GoogleIdToken.Payload payload = idToken.getPayload();
            String email = payload.getEmail();
            String name = (String) payload.get("name");
            String googleUserId = payload.getSubject();

            // TODO: 1. Look up or create the user in your database using email / googleUserId
            // TODO: 2. Generate your own JWT or session for this user
            String appJwt = jwtService.generateToken(email, name);

            return ResponseEntity.ok(Map.of(
                "token", appJwt,
                "email", email,
                "name", name
            ));
        } catch (Exception e) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body("Token verification failed");
        }
    }
}
