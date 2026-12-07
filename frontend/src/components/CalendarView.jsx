import React, { useEffect, useState } from 'react';
import API_BASE from '../api';
import { Calendar, CheckCircle2, XCircle, Clock } from 'lucide-react';

/**
 * Human-in-the-loop calendar panel (D8).
 *
 * Nothing is ever written to a real calendar here automatically: proposals are
 * staged as PENDING by the backend and only sent to the calendar provider when a
 * human clicks "Approve & Add".
 */
export default function CalendarView({ proposals, loading, error, onDecide, onRefresh }) {
  const [connection, setConnection] = useState(null);
  const [outcome] = useState(() => new URLSearchParams(window.location.search).get('calendar'));
  useEffect(() => {
    fetch(`${API_BASE}/calendar/connection`)
      .then((response) => response.ok ? response.json() : null)
      .then(setConnection)
      .catch(() => {});
  }, []);
  const connect = connection?.enabled && (
    <div className="empty-panel">
      {connection.connected ? <p>Google Calendar connected.</p> : null}
      {outcome && outcome !== 'connected' ? <p>Calendar authorization did not complete. Try connecting again.</p> : null}
      <a className="btn-orange-action" href={`${API_BASE}/gmail/calendar/authorize`}>
        {connection.connected ? 'Reconnect Google Calendar' : 'Connect Google Calendar'}
      </a>
    </div>
  );
  if (loading) {
    return <div className="empty-panel">Loading calendar proposals...</div>;
  }

  if (error) {
    return <div className="empty-panel" style={{ color: '#DC2626' }}>{error}</div>;
  }

  if (!proposals.length) {
    return (
      <>
      {connect}
      <div className="empty-panel">
        <Calendar size={32} />
        <div style={{ fontWeight: 800, marginTop: '0.75rem' }}>No calendar proposals</div>
        <p style={{ fontSize: '0.85rem', marginTop: '0.35rem' }}>
          Open an application and choose &quot;Propose calendar event&quot; to stage one.
        </p>
      </div>
      </>
    );
  }

  return (
    <>
    {connect}
    <div className="table-card-wrapper animate-fade-in">
      <table className="custom-table">
        <thead>
          <tr className="table-header-row">
            <th>Event</th>
            <th>Type</th>
            <th>Starts</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {proposals.map((proposal) => (
            <tr key={proposal.id} className="table-body-row">
              <td>
                <div style={{ fontWeight: 700 }}>{proposal.title}</div>
                {proposal.description && (
                  <div style={{ fontSize: '0.8rem', color: '#64748B', marginTop: '2px' }}>
                    {proposal.description}
                  </div>
                )}
              </td>
              <td>{proposal.event_type}</td>
              <td>{new Date(proposal.start_at).toLocaleString()}</td>
              <td>
                <span className={`status-pill ${proposal.status === 'CREATED' ? 'offer' : 'review'}`}>
                  <Clock size={12} style={{ marginRight: '0.3rem' }} />
                  {proposal.status}
                </span>
                {proposal.provider_event_id && (
                  <div style={{ fontSize: '0.75rem', color: '#94A3B8', marginTop: '3px' }}>
                    {proposal.provider} event {proposal.provider_event_id}
                  </div>
                )}
              </td>
              <td>
                {proposal.status === 'PENDING' ? (
                  <div style={{ display: 'flex', gap: '0.5rem' }}>
                    <button
                      className="btn-orange-action"
                      onClick={() => onDecide(proposal.id, 'approve')}
                    >
                      <CheckCircle2 size={15} />
                      <span>Approve &amp; Add</span>
                    </button>
                    <button
                      className="btn-ghost-action"
                      onClick={() => onDecide(proposal.id, 'reject')}
                    >
                      <XCircle size={15} />
                      <span>Reject</span>
                    </button>
                  </div>
                ) : (
                  <span style={{ fontSize: '0.8rem', color: '#94A3B8' }}>
                    {proposal.status === 'FAILED' ? (proposal.note || 'Provider error') : 'No action needed'}
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p style={{ fontSize: '0.78rem', color: '#94A3B8', padding: '0.75rem 1rem' }}>
        Proposals are staged as <strong>PENDING</strong>. An external calendar write happens only after
        an explicit approval.
        <button className="link-btn" onClick={onRefresh}>Refresh</button>
      </p>
    </div>
    </>
  );
}
