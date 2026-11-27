import { useState, type FormEvent } from 'react';
import { GoogleLoginButton } from './GoogleLoginButton';
import { useAuth } from './context/AuthContext';

export function LoginPage() {
  const { session, loginWithCredentials, logout } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await loginWithCredentials(email, password);
      setPassword('');
    } catch (err) {
      if (err instanceof TypeError) {
        setError('The server did not respond. Start the Java API and try again.');
      } else {
        setError(err instanceof Error ? err.message : 'Sign-in failed.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  function signOut() {
    logout();
    setError(null);
  }

  return (
    <main className="shell">
      <section className="story">
        <p className="mark">File Tools</p>
        <h1>A quiet place for the documents you already have.</h1>
        <p className="lede">
          Sign in to review parsed pages, tables, and extracts. This first
          screen only checks the demo account.
        </p>
      </section>

      <section className="panel">
        {session ? (
          <div className="card">
            <p className="eyebrow">Signed in</p>
            <h2>Welcome back</h2>
            <p className="lede">
              You are signed in as <strong>{session.email}</strong>.
            </p>
            <button type="button" className="primary" onClick={signOut}>
              Sign out
            </button>
          </div>
        ) : (
          <form className="card" onSubmit={onSubmit} noValidate>
            <p className="eyebrow">Sign in</p>
            <h2>Use your account</h2>

            <label htmlFor="email">Email</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
              aria-invalid={error ? true : undefined}
            />

            <div className="label-row">
              <label htmlFor="password">Password</label>
              <button
                type="button"
                className="text-button"
                onClick={() => setShowPassword((value) => !value)}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>
            <input
              id="password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              aria-invalid={error ? true : undefined}
            />

            {error ? (
              <p className="error" role="alert">
                {error}
              </p>
            ) : null}

            <button
              type="submit"
              className="primary"
              disabled={submitting || email.trim() === '' || password === ''}
            >
              {submitting ? 'Signing in…' : 'Sign in'}
            </button>

            <div className="auth-divider" role="separator">
              <span>or</span>
            </div>

            <GoogleLoginButton onError={(msg) => setError(msg)} />

            <p className="hint">
              Demo account: <span>demo@filetools.local</span> / <span>changeme</span>
            </p>
          </form>
        )}
      </section>
    </main>
  );
}
