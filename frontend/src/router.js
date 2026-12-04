import { useEffect, useState } from 'react';

/**
 * Minimal dependency-free client router.
 *
 * The app only needs three top-level destinations (landing, sign-in, dashboard),
 * so a full router dependency would be unnecessary weight. Navigation uses the
 * History API and broadcasts a popstate event so mounted views re-render.
 */
export function navigate(path, { replace = false } = {}) {
  if (window.location.pathname === path) return;
  if (replace) {
    window.history.replaceState({}, '', path);
  } else {
    window.history.pushState({}, '', path);
  }
  window.dispatchEvent(new PopStateEvent('popstate'));
}

/** Subscribes the caller to pathname changes (pushState, back/forward). */
export function usePathname() {
  const [pathname, setPathname] = useState(window.location.pathname);

  useEffect(() => {
    const onChange = () => setPathname(window.location.pathname);
    window.addEventListener('popstate', onChange);
    return () => window.removeEventListener('popstate', onChange);
  }, []);

  return pathname;
}
