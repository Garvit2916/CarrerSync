import React from 'react';
import { Sparkles, ChevronRight, CheckCircle2, Calendar, ExternalLink } from 'lucide-react';

export default function TableView({
  applications,
  scores,
  onSelectAppForRAG,
  onSelectAppForAIDraft,
  onProposeEvent,
}) {
  const matchTone = (score) => {
    if (score === null || score === undefined) return { bg: '#F8FAFC', fg: '#94A3B8', label: '—' };
    if (score >= 80) return { bg: '#F0FDF4', fg: '#16A34A', label: `${score}% Match` };
    if (score >= 60) return { bg: '#FFFBEB', fg: '#D97706', label: `${score}% Match` };
    return { bg: '#FEF2F2', fg: '#DC2626', label: `${score}% Match` };
  };
  const getStatusBadge = (state) => {
    switch (state) {
      case 'APPLIED':
        return <span className="status-pill applied">Applied</span>;
      case 'ASSESSMENT':
        return <span className="status-pill assessment">Assessment</span>;
      case 'INTERVIEW':
        return <span className="status-pill interview">Interview</span>;
              case 'OFFER_SELECTED':
                return <span className="status-pill offer">Offer</span>;
              case 'REJECTED':
              case 'WITHDRAWN':
              case 'EXPIRED':
                return <span className="status-pill rejected">{state === 'REJECTED' ? 'Rejected' : state}</span>;
      default:
        return <span className="status-pill review">{state}</span>;
    }
  };

  return (
    <div className="table-card-wrapper animate-fade-in">
      <table className="custom-table">
        <thead>
          <tr className="table-header-row">
            <th>Req ID</th>
            <th>Role & Company</th>
            <th>RAG Match</th>
            <th>Platform / Date</th>
            <th>Status Order</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {applications.length === 0 ? (
            <tr>
              <td colSpan={6} style={{ textAlign: 'center', padding: '3rem', color: '#94A3B8' }}>
                No active applications found. Click "+ Add Application" to create one.
              </td>
            </tr>
          ) : (
            applications.map((app) => {
              const tone = matchTone(scores[app.id]);
              return (
              <tr key={app.id} className="table-body-row">
                {/* Req ID — API field is application_ref_id */}
                <td>{app.application_ref_id || app.id.substring(0, 8)}</td>

                {/* Role & Company */}
                <td>
                  <div style={{ fontWeight: 700, color: '#0F172A', fontSize: '0.95rem' }}>
                    {app.job_title}
                  </div>
                  <div style={{ fontSize: '0.82rem', color: '#64748B', marginTop: '2px' }}>
                    {app.company_name}
                  </div>
                </td>

                {/* Real RAG score from /api/applications/{id}/compatibility */}
                <td>
                  <div
                    onClick={() => onSelectAppForRAG(app)}
                    title="View job-fit breakdown"
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.4rem',
                      background: tone.bg,
                      color: tone.fg,
                      padding: '0.35rem 0.75rem',
                      borderRadius: '9999px',
                      fontSize: '0.82rem',
                      fontWeight: 700,
                      cursor: 'pointer'
                    }}
                  >
                    <CheckCircle2 size={14} />
                    <span>{tone.label}</span>
                  </div>
                </td>

                {/* Platform / Date */}
                <td>
                  <div style={{ fontSize: '0.88rem', fontWeight: 600, color: '#334155' }}>
                    {app.platform || 'Gmail Ingest'}
                  </div>
                  <div style={{ fontSize: '0.8rem', color: '#94A3B8' }}>
                    {app.created_at ? new Date(app.created_at).toLocaleDateString() : '—'}
                  </div>
                </td>

                {/* Status Order Badge */}
                <td>{getStatusBadge(app.current_state)}</td>

                {/* Orange Action Pill Button (Exact Reference Match: "Lacak Order >") */}
                <td>
                  <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
                    <button 
                      className="btn-orange-action"
                      onClick={() => onSelectAppForRAG(app)}
                    >
                      <span>RAG Match</span>
                      <ChevronRight size={15} />
                    </button>

                    <button 
                      onClick={() => onSelectAppForAIDraft(app)}
                      style={{
                        background: '#F1F5F9',
                        border: 'none',
                        borderRadius: '9999px',
                        padding: '0.55rem 0.85rem',
                        fontSize: '0.82rem',
                        fontWeight: 700,
                        color: '#3856E3',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.35rem'
                      }}
                    >
                      <Sparkles size={14} />
                      <span>AI Reply</span>
                    </button>

                    {app.apply_url && (
                      <a
                        href={app.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={
                          app.apply_source === 'official-careers'
                            ? `Official ${app.company_name} careers page`
                            : 'Search for the official careers page'
                        }
                        style={{
                          background: '#ECFDF5',
                          border: 'none',
                          borderRadius: '9999px',
                          padding: '0.55rem 0.85rem',
                          fontSize: '0.82rem',
                          fontWeight: 700,
                          color: '#047857',
                          textDecoration: 'none',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '0.35rem'
                        }}
                      >
                        <ExternalLink size={14} />
                        <span>Apply</span>
                      </a>
                    )}

                    <button
                      onClick={() => onProposeEvent(app)}
                      title="Stage a calendar event for human approval"
                      style={{
                        background: '#F5F3FF',
                        border: 'none',
                        borderRadius: '9999px',
                        padding: '0.55rem 0.85rem',
                        fontSize: '0.82rem',
                        fontWeight: 700,
                        color: '#7C3AED',
                        cursor: 'pointer',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '0.35rem'
                      }}
                    >
                      <Calendar size={14} />
                      <span>Calendar</span>
                    </button>
                  </div>
                </td>
              </tr>
              );
            })
          )}
        </tbody>
      </table>
    </div>
  );
}
