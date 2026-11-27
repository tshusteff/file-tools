import React, { createContext, useContext, useEffect, useState } from 'react';
import { googleLogout } from '@react-oauth/google';

const SESSION_KEY = 'filetools.session';

export type Session = {
  token: string;
  email: string;
  name?: string;
};

type LoginResponse = {
  token: string | null;
  email: string | null;
  name?: string | null;
  message: string | null;
};

interface AuthContextType {
  session: Session | null;
  isLoading: boolean;
  loginWithCredentials: (email: string, password: string) => Promise<void>;
  loginWithGoogleToken: (googleCredential: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

function readSession(): Session | null {
  const raw = sessionStorage.getItem(SESSION_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Session;
    if (typeof parsed.token === 'string' && typeof parsed.email === 'string') {
      return parsed;
    }
  } catch {
    sessionStorage.removeItem(SESSION_KEY);
  }
  return null;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => readSession());
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    const verifyExistingSession = async () => {
      if (!session?.token) {
        setIsLoading(false);
        return;
      }

      try {
        const res = await fetch('http://localhost:8080/api/me', {
          headers: { Authorization: `Bearer ${session.token}` },
        });

        if (!res.ok) {
          sessionStorage.removeItem(SESSION_KEY);
          setSession(null);
        }
      } catch {
        // Keep session if offline, or clear if desired
      } finally {
        setIsLoading(false);
      }
    };

    verifyExistingSession();
  }, []);

  const saveSession = (next: Session) => {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(next));
    setSession(next);
  };

  const loginWithCredentials = async (email: string, password: string) => {
    const response = await fetch('http://localhost:8080/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });

    const body = (await response.json()) as LoginResponse;
    if (!response.ok || !body.token || !body.email) {
      throw new Error(body.message ?? 'Sign-in failed.');
    }

    saveSession({ token: body.token, email: body.email });
  };

  const loginWithGoogleToken = async (googleCredential: string) => {
    const response = await fetch('http://localhost:8080/api/auth/google', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: googleCredential }),
    });

    if (!response.ok) {
      throw new Error('Google sign-in failed.');
    }

    const body = (await response.json()) as LoginResponse;
    if (!body.token || !body.email) {
      throw new Error('Invalid response from server.');
    }

    saveSession({
      token: body.token,
      email: body.email,
      name: body.name ?? undefined,
    });
  };

  const logout = () => {
    googleLogout();
    sessionStorage.removeItem(SESSION_KEY);
    setSession(null);
  };

  return (
    <AuthContext.Provider
      value={{ session, isLoading, loginWithCredentials, loginWithGoogleToken, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
