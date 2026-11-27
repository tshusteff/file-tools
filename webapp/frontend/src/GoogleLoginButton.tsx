import { useEffect, useRef, useState } from 'react';
import { GoogleLogin, type CredentialResponse } from '@react-oauth/google';
import { useAuth } from './context/AuthContext';

interface GoogleLoginButtonProps {
  onError?: (message: string) => void;
}

export function GoogleLoginButton({ onError }: GoogleLoginButtonProps) {
  const { loginWithGoogleToken } = useAuth();
  const containerRef = useRef<HTMLDivElement>(null);
  const [buttonWidth, setButtonWidth] = useState<number>(320);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const updateWidth = () => {
      // Google Identity Services supports widths up to 400px
      const measured = Math.min(Math.floor(el.getBoundingClientRect().width), 400);
      if (measured > 0) {
        setButtonWidth(measured);
      }
    };

    updateWidth();
    const observer = new ResizeObserver(updateWidth);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const handleSuccess = async (credentialResponse: CredentialResponse) => {
    if (!credentialResponse.credential) return;
    try {
      await loginWithGoogleToken(credentialResponse.credential);
    } catch (err) {
      onError?.(err instanceof Error ? err.message : 'Google sign-in failed.');
    }
  };

  return (
    <div ref={containerRef} className="google-btn-wrapper">
      <GoogleLogin
        onSuccess={handleSuccess}
        onError={() => onError?.('Google login popup failed.')}
        size="large"
        theme="outline"
        shape="pill"
        text="signin_with"
        width={String(buttonWidth)}
      />
    </div>
  );
}
