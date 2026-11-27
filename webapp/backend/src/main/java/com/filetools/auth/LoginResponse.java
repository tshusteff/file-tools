package com.filetools.auth;

public record LoginResponse(String token, String email, String message) {

    static LoginResponse success(String email, String token) {
        return new LoginResponse(token, email, null);
    }

    static LoginResponse failure(String message) {
        return new LoginResponse(null, null, message);
    }
}
