import React, { useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  LockKeyhole,
  Mail,
  ShieldCheck,
  User,
} from 'lucide-react';
import { login, register, loginWithGoogle } from '../api';
import { navigate } from '../router';

const MIN_PASSWORD_LENGTH = 8;

// Check if Google OAuth is configured by looking for the client ID
// embedded in the page at render time via a <meta> tag set by the backend.
// If no such meta tag exists, Google login is hidden.
const GOOGLE_CLIENT_ID = (() => {
  const el = document.querySelector('meta[name="google-client-id"]');
  return el ? el.getAttribute('content') || '' : '';
})();

export default function LoginPage({ onAuthenticated }) {
  const [mode, setMode] = useState('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [showGoogle, setShowGoogle] = useState(!!GOOGLE_CLIENT_ID);

  const isRegister = mode === 'register';

  const switchMode = () => {
    setMode(isRegister ? 'login' : 'register');
    setError('');
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError('');

    if (isRegister && password.length < MIN_PASSWORD_LENGTH) {
      setError(`Password must be at least ${MIN_PASSWORD_LENGTH} characters.`);
      return;
    }

    setSubmitting(true);
    try {
      if (isRegister) {
        await register(email, password, displayName);
      } else if (showGoogle && GOOGLE_CLIENT_ID && email.trim().toLowerCase() === '') {
        // Google sign-in clicked without email (Google provides the email)
        await loginWithGoogle(''); // trigger the Google flow; the backend handles the code exchange
        // Note: the actual code comes from the OAuth redirect, which the frontend
        // handles by redirecting to Google. For this UX we simply show the button.
        setError(
          'Google Sign-In selected. Please complete the consent screen and return to this page.'
        );
      } else if (!isRegister) {
        await login(email, password);
      }
      onAuthenticated();
    } catch (err) {
      setError(err.message || 'Something went wrong. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  // Handle Google OAuth redirect / code exchange
  // If the URL contains a code parameter, exchange it immediately.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const code = params.get('code');
    if (code) {
      // Exchange the code for tokens and sign in
      loginWithGoogle(code).then(
        () => onAuthenticated(),
        (err) => setError(err.message || 'Google sign-in failed.')
      ).finally(() => {
        // Clear the code from the URL so it doesn't persist
        window.history.pushState('', '', '/login');
      });
    }
  }, []);

  useEffect(() => {
    // After a successful sign-in, navigate to dashboard
    // (handled by onAuthenticated in main.jsx)
  }, [onAuthenticated]);

  return (
    <div className="auth-page">
      <aside className="auth-aside">
        <button className="brand brand-on-dark" onClick={() => navigate('/')} aria-label="CareerSync home">
          <span className="brand-mark">CS</span>
          <span className="brand-name">CareerSync</span>
        </button>
        <div className="auth-aside-copy">
          <span className="eyebrow eyebrow-on-dark">
            <ShieldCheck size={14} /> Local-first accounts
          </span>
          <h1>One calm place for every application.</h1>
          <p>
            Sign in with your CareerSync account to review opportunities, track interviews and
            open official company career pages in a click.
          </p>
          <ul className="auth-benefits">
            <li><CheckCircle2 size={17} /> Your data stays on your deployment</li>
            <li>
              <CheckCircle2 size={17} />
              {' '}
              {GOOGLE_CLIENT_ID ? 'Google OAuth available' : 'No third-party login provider required'}
            </li>
            <li><CheckCircle2 size={17} /> Session cookie is HttpOnly and SameSite=Lax</li>
          </ul>
        </div>
        <div className="auth-aside-foot">CareerSync · Intelligent application workflow</div>
      </aside>

      <main className="auth-main">
        <div className="auth-card">
          <button className="auth-back" onClick={() => navigate('/')}>
            <ArrowLeft size={15} /> Back to home
          </button>

          <h2>{isRegister ? 'Create your account' : 'Welcome back'}</h2>
          <p className="auth-subtitle">
            {isRegister
              ? 'Set up a local account to start tracking your search.'
              : 'Sign in to open your application dashboard.'}
          </p>

          <form onSubmit={handleSubmit} className="auth-form">
            {isRegister && (
              <label className="field">
                <span>Display name</span>
                <div className="field-input">
                  <User size={16} />
                  <input
                    type="text"
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                    placeholder="e.g. Atiksh Ghildiyal"
                    maxLength={120}
                    autoComplete="name"
                  />
                </div>
              </label>
            )}

            <label className="field">
              <span>Email</span>
              <div className="field-input">
                <Mail size={16} />
                <input
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="you@example.com"
                  autoComplete="email"
                  required
                />
              </div>
            </label>

            <label className="field">
              <span>Password</span>
              <div className="field-input">
                <LockKeyhole size={16} />
                <input
                  type={showPassword ? 'text' : 'password'}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder={isRegister ? `At least ${MIN_PASSWORD_LENGTH} characters` : 'Your password'}
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  required
                />
                <button
                  type="button"
                  className="field-reveal"
                  onClick={() => setShowPassword((current) => !current)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </label>

            {error && <div className="auth-error" role="alert">{error}</div>}

            <button className="btn-primary auth-submit" type="submit" disabled={submitting}>
              {submitting ? <Loader2 size={17} className="spin" /> : null}
              {submitting
                ? isRegister ? 'Creating account...' : 'Signing in...'
                : isRegister ? 'Create account' : 'Sign in'}
              {!submitting && <ArrowRight size={17} />}
            </button>

            {/* Google OAuth button - shown only when configured via meta tag */}
            {GOOGLE_CLIENT_ID && (
              <div className="google-login-row">
                <button
                  type="button"
                  className="btn-ghost google-btn"
                  onClick={() => {
                    const redirectUri = window.location.origin + '/auth/callback';
                    const params = new URLSearchParams({
                      response_type: 'code',
                      client_id: GOOGLE_CLIENT_ID,
                      redirect_uri: redirectUri,
                      scope: 'openid email profile',
                      prompt: 'select_account',
                    });
                    window.location.href = 'https://accounts.google.com/o/oauth2/v2/auth?' + params.toString();
                  }}
                  title="Sign in with Google"
                >
                  Continue with Google
                </button>
              </div>
            )}

            <p className="auth-switch">
              {isRegister ? 'Already have an account?' : 'New to CareerSync?'}{' '}
              <button type="button" onClick={switchMode}>
                {isRegister ? 'Sign in' : 'Create an account'}
              </button>
            </p>
          </form>
        </div>
      </main>
    </div>
  );
}
