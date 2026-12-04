import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App.jsx';
import LandingPage from './pages/LandingPage.jsx';
import LoginPage from './pages/LoginPage.jsx';
import { navigate, usePathname } from './router';
import { fetchStatus } from './api';

const DASHBOARD_PATHS = ['/dashboard', '/app'];
const KNOWN_PATHS = ['/', '/login', ...DASHBOARD_PATHS];

/** Branded full-screen loader shown while the session is being resolved. */
function Splash() {
  return (
    <div className="app-splash">
      <span className="brand-mark">CS</span>
      <p>Preparing your workspace...</p>
    </div>
  );
}

/**
 * Top-level route switch.
 *
 * `/` is the public landing page, `/login` is the local-account sign-in page and
 * the dashboard paths are gated behind a live server-side session.
 */
function Root() {
  const pathname = usePathname();
  const [auth, setAuth] = useState({ status: 'checking', authenticated: false });

  // The session is re-checked whenever the route changes. This is a lifecycle
  // synchronisation with the server, not derived render state.
  /* eslint-disable react/set-state-in-effect */
  useEffect(() => {
    let active = true;
    setAuth((current) => ({ ...current, status: 'checking' }));
    fetchStatus()
      .then((status) => {
        if (active) {
          setAuth({ status: 'ready', authenticated: Boolean(status.is_authenticated) });
        }
      })
      .catch(() => {
        if (active) setAuth({ status: 'ready', authenticated: false });
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  useEffect(() => {
    if (!KNOWN_PATHS.includes(pathname)) {
      navigate('/', { replace: true });
    }
  }, [pathname]);

  useEffect(() => {
    if (auth.status !== 'ready') return;
    const isDashboard = DASHBOARD_PATHS.includes(pathname);
    if (isDashboard && !auth.authenticated) {
      navigate('/login', { replace: true });
    }
    if (pathname === '/login' && auth.authenticated) {
      navigate('/dashboard', { replace: true });
    }
  }, [auth, pathname]);
  /* eslint-enable react/set-state-in-effect */

  if (pathname === '/login') {
    if (auth.status !== 'ready') return <Splash />;
    if (auth.authenticated) return <Splash />;
    return (
      <LoginPage
        onAuthenticated={() => {
          setAuth({ status: 'ready', authenticated: true });
          navigate('/dashboard');
        }}
      />
    );
  }

  if (DASHBOARD_PATHS.includes(pathname)) {
    if (auth.status !== 'ready' || !auth.authenticated) return <Splash />;
    return (
      <App
        onSignedOut={() => {
          setAuth({ status: 'ready', authenticated: false });
          navigate('/login', { replace: true });
        }}
      />
    );
  }

  return <LandingPage isAuthenticated={auth.authenticated} />;
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <Root />
  </StrictMode>,
);
