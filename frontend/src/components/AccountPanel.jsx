import React, { useState } from 'react';
import { User, LogOut, LogIn, X, Loader2, Check } from 'lucide-react';
import { fetchAccount, updateDisplayName, logout } from '../api';
import { navigate } from '../router';

/** Derives up to two uppercase initials from a display name. */
function initialsOf(name) {
  const tokens = (name || '').trim().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return 'CS';
  if (tokens.length === 1) return tokens[0].slice(0, 2).toUpperCase();
  return (tokens[0][0] + tokens[tokens.length - 1][0]).toUpperCase();
}

function Row({ label, value }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '1rem', padding: '0.5rem 0', borderBottom: '1px solid #F1F5F9' }}>
      <span style={{ fontSize: '0.78rem', fontWeight: 700, color: '#64748B', textTransform: 'uppercase', letterSpacing: '0.04em' }}>{label}</span>
      <span style={{ fontSize: '0.85rem', fontWeight: 700, color: '#0F172A', textAlign: 'right', wordBreak: 'break-word' }}>{value}</span>
    </div>
  );
}

/**
 * Account identity panel.
 *
 * Shows the signed-in local account and allows the display name to be edited.
 * The account email is the identity and is read-only by design.
 */
export default function AccountPanel({ account, onClose, onAccountChange, onSignedOut }) {
  // Remount when the server-side display name changes (e.g. after a save from
  // another surface) instead of mirroring it through an effect.
  const [displayName, setDisplayName] = useState(account?.display_name || '');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  const serverDisplayName = account?.display_name || '';
  const [lastServerName, setLastServerName] = useState(serverDisplayName);
  if (serverDisplayName !== lastServerName) {
    setLastServerName(serverDisplayName);
    setDisplayName(serverDisplayName);
  }

  const dirty = displayName.trim() !== (account?.display_name || '') && displayName.trim().length > 0;

  const handleSave = async () => {
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      const updated = await updateDisplayName(displayName.trim());
      onAccountChange(updated);
      setDisplayName(updated.display_name);
      setSaved(true);
      window.setTimeout(() => setSaved(false), 2200);
    } catch (err) {
      setError(err.message || 'Could not save your display name.');
    } finally {
      setSaving(false);
    }
  };

  const handleLogout = async () => {
    try {
      await logout();
    } catch {
      // The local view still needs to reflect the signed-out state below.
    }
    if (onSignedOut) {
      onSignedOut();
      return;
    }
    try {
      onAccountChange(await fetchAccount());
    } catch {
      /* ignore */
    }
  };

  const isSignedIn = Boolean(account?.is_authenticated);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Account settings"
      onClick={onClose}
      style={{ position: 'fixed', inset: 0, background: 'rgba(15,23,42,0.45)', display: 'flex', alignItems: 'flex-start', justifyContent: 'flex-end', zIndex: 1200, padding: '4.5rem 1.25rem 0' }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="animate-fade-in"
        style={{ background: '#fff', width: 'min(400px, 100%)', borderRadius: '16px', boxShadow: '0 20px 45px rgba(15,23,42,0.25)', padding: '1.35rem' }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1.1rem' }}>
          <h2 style={{ fontSize: '1.05rem', fontWeight: 800, color: '#0F172A' }}>Account</h2>
          <button className="icon-btn" onClick={onClose} aria-label="Close account settings">
            <X size={18} />
          </button>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem', marginBottom: '1.1rem' }}>
          <div style={{ width: '52px', height: '52px', borderRadius: '14px', background: '#4F75FF', color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center', fontWeight: 900, fontSize: '1.05rem', flexShrink: 0 }}>
            {initialsOf(account?.display_name)}
          </div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontWeight: 800, color: '#0F172A', fontSize: '0.95rem' }}>{account?.display_name || 'Candidate'}</div>
            <div style={{ fontSize: '0.78rem', color: isSignedIn ? '#16A34A' : '#94A3B8', fontWeight: 700 }}>
              {isSignedIn ? 'Signed in · Local account' : 'Not signed in'}
            </div>
          </div>
        </div>

        <div style={{ marginBottom: '0.9rem' }}>
          <Row label="Identity" value={account?.email || 'Not connected'} />
          <Row label="Provider" value={account?.provider || 'local'} />
          {account?.auth_required && (
            <Row label="Auth enforced" value="AUTH_REQUIRED is on" />
          )}
        </div>

        <label htmlFor="display-name" style={{ display: 'block', fontSize: '0.78rem', fontWeight: 700, color: '#334155', marginBottom: '0.35rem' }}>
          Display name
        </label>
        <input
          id="display-name"
          type="text"
          value={displayName}
          maxLength={120}
          onChange={(e) => setDisplayName(e.target.value)}
          placeholder="Your name"
          style={{ width: '100%', boxSizing: 'border-box', padding: '0.6rem 0.7rem', border: '1px solid #CBD5E1', borderRadius: '10px', fontSize: '0.88rem', fontWeight: 600, color: '#0F172A' }}
        />
        <p style={{ fontSize: '0.72rem', color: '#94A3B8', margin: '0.35rem 0 0.75rem', lineHeight: 1.4 }}>
          Your account email is your identity and cannot be changed here. Only the
          display name is editable.
        </p>

        {error && <p style={{ fontSize: '0.78rem', color: '#DC2626', fontWeight: 700, margin: '0 0 0.6rem' }}>{error}</p>}

        <div style={{ display: 'flex', gap: '0.55rem' }}>
          <button
            className="btn-primary"
            onClick={handleSave}
            disabled={!dirty || saving}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem', flex: 1, justifyContent: 'center' }}
          >
            {saving ? <Loader2 size={15} className="spin" /> : saved ? <Check size={15} /> : <User size={15} />}
            {saving ? 'Saving...' : saved ? 'Saved' : 'Save name'}
          </button>

          {isSignedIn ? (
            <button className="btn-secondary" onClick={handleLogout} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
              <LogOut size={15} />
              Sign out
            </button>
          ) : (
            <button
              className="btn-secondary"
              onClick={() => {
                onClose();
                navigate('/login');
              }}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}
            >
              <LogIn size={15} />
              Sign in
            </button>
          )}
        </div>
      </div>
    </div>
  );
}