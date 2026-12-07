// Single source of truth for the CareerSync API base URL.
//
// Resolution order:
//   1. VITE_API_BASE  - explicit override (e.g. http://127.0.0.1:8099).
//                       Set it to an empty string to force same-origin relative calls.
//   2. Development    - same-origin relative calls; Vite proxies API paths to the
//                       FastAPI server on :8000 (see vite.config.js). This keeps the
//                       session cookie first-party during local development.
//   3. Production     - window.location.origin, so the build served by FastAPI
//                       calls its own host on whatever port it was started with.
const API_BASE =
  import.meta.env.VITE_API_BASE ??
  (import.meta.env.DEV ? '' : window.location.origin);

export default API_BASE;

/** Builds a URL for an API path while preserving an explicit absolute base. */
function apiUrl(path) {
  return `${API_BASE}${path}`;
}

/** Reads the JSON error detail from a failed response without masking the status. */
async function errorMessage(response, fallback) {
  try {
    const body = await response.json();
    if (body && typeof body.detail === 'string') return body.detail;
  } catch {
    // Non-JSON error body; fall through to the status-based message.
  }
  return `${fallback} with status ${response.status}`;
}

/** Paths that require a signed-in local account. */
export const PROTECTED_PREFIXES = [
  '/applications',
  '/reviews',
  '/opportunities',
  '/calendar',
  '/api',
];

/** Returns true when a path should be gated behind the sign-in page. */
export function isProtectedPath(pathname) {
  return PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );
}

/** Fetches the current account identity. */
export async function fetchAccount() {
  const response = await fetch(apiUrl('/auth/me'), { credentials: 'include' });
  if (!response.ok) {
    throw new Error(`Identity request failed with status ${response.status}`);
  }
  return response.json();
}

/** Fetches the lightweight session status used for route gating. */
export async function fetchStatus() {
  const response = await fetch(apiUrl('/auth/status'), { credentials: 'include' });
  if (!response.ok) {
    throw new Error(`Status request failed with status ${response.status}`);
  }
  return response.json();
}

/** Signs in with a local email + password account. */
export async function login(email, password) {
  const response = await fetch(apiUrl('/auth/login'), {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Sign in failed'));
  }
  return response.json();
}

/** Signs in with Google OAuth2.0 code. */
export async function loginWithGoogle(googleCode) {
  const response = await fetch(apiUrl('/auth/login'), {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ google_code: googleCode }),
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Google sign in failed'));
  }
  return response.json();
}

/** Creates a local account and starts a session. */
export async function register(email, password, displayName) {
  const response = await fetch(apiUrl('/auth/register'), {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password, display_name: displayName || null }),
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Account creation failed'));
  }
  return response.json();
}

/** Updates the editable display name. Identity (email) is intentionally read-only. */
export async function updateDisplayName(displayName) {
  const response = await fetch(apiUrl('/auth/me'), {
    method: 'PATCH',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ display_name: displayName }),
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Display name update failed'));
  }
  return response.json();
}

/** Terminates the current session and clears the session cookie. */
export async function logout() {
  const response = await fetch(apiUrl('/auth/logout'), {
    method: 'POST',
    credentials: 'include',
  });
  if (!response.ok) {
    throw new Error(`Logout failed with status ${response.status}`);
  }
  return response.json();
}

/** Returns the Gmail connection status for the signed-in account. */
export async function fetchGmailStatus() {
  const response = await fetch(apiUrl('/gmail/status'), { credentials: 'include' });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Gmail status request failed'));
  }
  return response.json();
}

/** Returns the Google consent URL plus the CSRF state for the Gmail connect flow. */
export async function fetchGmailAuthorizeUrl() {
  const response = await fetch(apiUrl('/gmail/authorize'), { credentials: 'include' });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Gmail authorization failed'));
  }
  return response.json();
}

/** Fetches career mail from Gmail and derives application states. */
export async function syncGmail(maxResults = 25) {
  const response = await fetch(
    apiUrl(`/gmail/sync?max_results=${encodeURIComponent(maxResults)}`),
    { method: 'POST', credentials: 'include' }
  );
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Gmail sync failed'));
  }
  return response.json();
}

/** Runs the curated demo mail through the same sync engine (no mailbox needed). */
export async function syncGmailDemo() {
  const response = await fetch(apiUrl('/gmail/demo-sync'), {
    method: 'POST',
    credentials: 'include',
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Demo sync failed'));
  }
  return response.json();
}

/** Deletes the stored Gmail token for the signed-in account. */
export async function disconnectGmail() {
  const response = await fetch(apiUrl('/gmail/disconnect'), {
    method: 'POST',
    credentials: 'include',
  });
  if (!response.ok) {
    throw new Error(await errorMessage(response, 'Gmail disconnect failed'));
  }
  return response.json();
}

/** Resolves the official career-page apply link for a company. */
export async function fetchApplyLink(companyName) {
  const response = await fetch(
    apiUrl(`/api/apply-links/${encodeURIComponent(companyName)}`),
    { credentials: 'include' }
  );
  if (!response.ok) {
    throw new Error(`Apply link request failed with status ${response.status}`);
  }
  return response.json();
}
