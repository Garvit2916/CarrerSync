import React from 'react';

/**
 * Catches render/runtime errors in the React tree and shows a readable report
 * instead of an empty white page. Errors are also logged to the console so the
 * underlying cause stays debuggable.
 */
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // eslint-disable-next-line no-console
    console.error('CareerSync UI crashed:', error, info);
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div
        role="alert"
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '0.75rem',
          padding: '2rem',
          textAlign: 'center',
          background: '#0F172A',
          color: '#E2E8F0',
          fontFamily: 'Inter, system-ui, sans-serif',
        }}
      >
        <span
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            width: 44,
            height: 44,
            borderRadius: 12,
            background: '#1E293B',
            color: '#38BDF8',
            fontWeight: 800,
            letterSpacing: '0.02em',
          }}
        >
          CS
        </span>
        <h1 style={{ margin: 0, fontSize: '1.35rem' }}>Something went wrong</h1>
        <p style={{ margin: 0, color: '#94A3B8', maxWidth: 460 }}>
          The interface hit an unexpected error. Reload the page to try again — if it keeps
          happening, open the browser console and share the error.
        </p>
        <pre
          style={{
            margin: 0,
            maxWidth: 640,
            maxHeight: 180,
            overflow: 'auto',
            padding: '0.6rem 0.8rem',
            borderRadius: 8,
            background: '#1E293B',
            color: '#FCA5A5',
            fontSize: '0.78rem',
            textAlign: 'left',
            whiteSpace: 'pre-wrap',
          }}
        >
          {String((error && error.message) || error)}
        </pre>
        <button
          type="button"
          onClick={() => window.location.reload()}
          style={{
            marginTop: '0.4rem',
            padding: '0.6rem 1.2rem',
            borderRadius: 8,
            border: 'none',
            background: '#38BDF8',
            color: '#0F172A',
            fontWeight: 700,
            cursor: 'pointer',
          }}
        >
          Reload
        </button>
      </div>
    );
  }
}
