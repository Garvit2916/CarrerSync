import React, { useCallback, useEffect, useState } from 'react';
import { Mail, RefreshCw, Plug, PlugZap, Sparkles, ShieldCheck, AlertTriangle } from 'lucide-react';
import {
  disconnectGmail,
  fetchGmailAuthorizeUrl,
  fetchGmailStatus,
  syncGmail,
  syncGmailDemo,
} from '../api';

/** Human-readable explanation for the OAuth result query parameter. */
const CALLBACK_MESSAGES = {
  connected: 'Gmail connected. Run "Sync important email" to update your pipeline.',
  invalid_state: 'The Gmail connection request expired or was already used. Please reconnect.',
  permission_missing: 'Google did not grant read-only Gmail access or return your mailbox address.',
  denied: 'Gmail access was denied. Nothing was connected.',
  missing_code: 'Google did not return an authorization code. Please try again.',
  exchange_failed: 'Google rejected the authorization code. Please reconnect.',
  storage_error: 'The Gmail token could not be saved on the server.',
  not_configured: 'Gmail OAuth is not configured on this server.',
};

function formatWhen(value) {
  if (!value) return 'Never';
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

/**
 * Gmail connection + sync panel.
 *
 * Drives GET /gmail/status, GET /gmail/authorize, POST /gmail/sync and
 * POST /gmail/demo-sync. Live sync requires OAuth client credentials in the
 * server environment; the demo sync works offline for review.
 */
export default function GmailSyncView({ onSynced, onNotify }) {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    try {
      setStatus(await fetchGmailStatus());
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  // Synchronises React with the remote connection status on mount. The leading
  // setLoading call is the intended request-in-flight flag; data setStates run
  // after the await, which the rule cannot see.
  /* eslint-disable react/set-state-in-effect */
  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);
  /* eslint-enable react/set-state-in-effect */

  // Surface the OAuth redirect result (?gmail=...) once, then clean the URL so a
  // refresh does not show a stale banner.
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const outcome = params.get('gmail');
    if (!outcome) return;
    const message = CALLBACK_MESSAGES[outcome] || `Gmail connection finished: ${outcome}`;
    if (onNotify) onNotify(message);
    params.delete('gmail');
    const query = params.toString();
    window.history.replaceState(
      {},
      '',
      `${window.location.pathname}${query ? `?${query}` : ''}`
    );
  }, [onNotify]);

  const connect = async () => {
    setBusy('connect');
    setError('');
    try {
      const { authorize_url: authorizeUrl } = await fetchGmailAuthorizeUrl();
      window.location.assign(authorizeUrl);
    } catch (err) {
      setError(err.message);
      setBusy('');
    }
  };

  const runSync = async (mode) => {
    setBusy(mode);
    setError('');
    setResult(null);
    try {
      const summary = mode === 'demo' ? await syncGmailDemo() : await syncGmail(25);
      setResult(summary);
      await loadStatus();
      if (onSynced) await onSynced(summary);
      if (onNotify) {
        onNotify(
          mode === 'demo'
            ? `Demo sync processed ${summary.emails_scanned} email(s).`
            : `Gmail sync processed ${summary.emails_scanned} email(s).`
        );
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy('');
    }
  };

  const disconnect = async () => {
    setBusy('disconnect');
    setError('');
    try {
      await disconnectGmail();
      setResult(null);
      await loadStatus();
      if (onNotify) onNotify('Gmail disconnected.');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy('');
    }
  };

  const connected = Boolean(status && status.connected);
  const configured = Boolean(status && status.configured);

  return (
    <div className="table-card-wrapper animate-fade-in" style={{ padding: '1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '1rem' }}>
        <Mail size={20} />
        <div>
          <h2 style={{ fontSize: '1.05rem', fontWeight: 800, color: '#0F172A' }}>
            Gmail Email Sync
          </h2>
          <p style={{ fontSize: '0.85rem', color: '#64748B' }}>
            Connect a mailbox, fetch application/interview/offer email, and let the
            deterministic state engine update each application automatically.
          </p>
        </div>
      </div>

      {error && (
        <div className="error-banner" style={{ marginBottom: '1rem' }}>
          <AlertTriangle size={14} style={{ marginRight: '0.4rem' }} />
          {error}
        </div>
      )}

      {!configured && !loading && (
        <div className="info-banner" style={{ marginBottom: '1rem' }}>
          <strong>Server not configured.</strong> Set <code>GOOGLE_CLIENT_ID</code> and{' '}
          <code>GOOGLE_CLIENT_SECRET</code> (Google Cloud OAuth client with the Gmail
          API enabled), then restart the server. The demo sync below works without
          credentials.
        </div>
      )}

      <div className="panel-grid" style={{ marginBottom: '1.25rem' }}>
        <div className="panel-card">
          <div className="panel-card-title">
            {connected ? <PlugZap size={16} /> : <Plug size={16} />}
            <span>{connected ? 'Mailbox connected' : 'Not connected'}</span>
          </div>
          <div className="panel-card-meta">
            {loading
              ? 'Checking connection…'
              : connected
                ? status.email || status.account
                : 'Authorize Gmail read-only access to enable live sync.'}
          </div>
          {connected && (
            <div className="panel-card-meta" style={{ marginTop: '0.4rem' }}>
              Last sync: {formatWhen(status.last_sync_at)}
              {' · '}
              Refresh token: {status.has_refresh_token ? 'yes' : 'no'}
            </div>
          )}
        </div>

        <div className="panel-card">
          <div className="panel-card-title">
            <ShieldCheck size={16} />
            <span>Privacy</span>
          </div>
          <div className="panel-card-meta">
            Emails are passed through the Presidio PII redaction boundary before any
            classifier sees them. Tokens stay server-side in the git-ignored
            credentials directory.
          </div>
        </div>
      </div>

      <div className="panel-actions" style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem' }}>
        <button
          className="btn-orange-action"
          onClick={connect}
          disabled={!configured || busy === 'connect'}
        >
          <Plug size={15} />
          {connected ? 'Reconnect Gmail' : 'Connect Gmail'}
        </button>

        <button
          className="btn-ghost-action"
          onClick={() => runSync('live')}
          disabled={!connected || busy === 'live'}
        >
          <RefreshCw size={15} />
          {busy === 'live' ? 'Syncing…' : 'Sync important email'}
        </button>

        <button
          className="btn-ghost-action"
          onClick={() => runSync('demo')}
          disabled={busy === 'demo'}
        >
          <Sparkles size={15} />
          {busy === 'demo' ? 'Running demo…' : 'Run demo sync'}
        </button>

        {connected && (
          <button
            className="btn-ghost-action"
            onClick={disconnect}
            disabled={busy === 'disconnect'}
          >
            Disconnect
          </button>
        )}
      </div>

      {result && (
        <div style={{ marginTop: '1.4rem' }}>
          <div style={{ fontSize: '0.85rem', fontWeight: 800, color: '#0F172A', marginBottom: '0.6rem' }}>
            Sync summary ({result.source === 'demo' ? 'demo data' : 'Gmail'})
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.9rem' }}>
            {[
              ['Emails scanned', result.emails_scanned],
              ['Status updates', result.updated_applications],
              ['New applications', result.created_applications],
              ['Needs review', result.needs_review],
              ['Duplicates skipped', result.duplicates_skipped],
              ['Errors', result.errors],
            ].map(([label, value]) => (
              <span
                key={label}
                style={{
                  background: '#F1F5F9',
                  color: '#334155',
                  padding: '0.35rem 0.65rem',
                  borderRadius: '8px',
                  fontSize: '0.78rem',
                  fontWeight: 600,
                }}
              >
                {label}: <strong>{value ?? 0}</strong>
              </span>
            ))}
          </div>

          {Array.isArray(result.applications) && result.applications.length > 0 && (
            <div style={{ overflowX: 'auto' }}>
              <table className="custom-table">
                <thead>
                  <tr>
                    <th>Company</th>
                    <th>Role</th>
                    <th>State</th>
                  </tr>
                </thead>
                <tbody>
                  {result.applications.map((app) => (
                    <tr key={app.id}>
                      <td>{app.company_name}</td>
                      <td>{app.job_title}</td>
                      <td>
                        <span className="status-pill status-applied">
                          {(app.current_state || '').replaceAll('_', ' ')}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
