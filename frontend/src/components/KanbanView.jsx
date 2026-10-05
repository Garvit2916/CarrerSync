import React from 'react';
import { Sparkles, FileText, Calendar, Building2, AlertCircle } from 'lucide-react';

export default function KanbanView({
  applications,
  scores,
  onSelectAppForRAG,
  onSelectAppForAIDraft,
  onProposeEvent,
}) {
  // Every lifecycle state gets a column so no application silently disappears.
  const columns = [
    { key: 'DISCOVERED', title: 'Leads', color: '#64748B' },
    { key: 'APPLIED', title: 'Applied', color: '#3B82F6' },
    { key: 'ASSESSMENT', title: 'Assessment', color: '#F59E0B' },
    { key: 'INTERVIEW', title: 'Interview', color: '#10B981' },
    { key: 'OFFER_SELECTED', title: 'Offer', color: '#8B5CF6' },
    { key: 'CLOSED', title: 'Closed', color: '#EF4444', states: ['REJECTED', 'WITHDRAWN', 'EXPIRED'] },
  ];

  const scoreTone = (score) => {
    if (score === null || score === undefined) return { bg: '#F8FAFC', fg: '#94A3B8', label: '—' };
    if (score >= 80) return { bg: '#F0FDF4', fg: '#16A34A' };
    if (score >= 60) return { bg: '#FFFBEB', fg: '#D97706' };
    return { bg: '#FEF2F2', fg: '#DC2626' };
  };

  const statesFor = (col) => col.states || [col.key];

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(6, minmax(210px, 1fr))', gap: '1rem', overflowX: 'auto' }}>
      {columns.map((col) => {
        const colApps = applications.filter((a) => statesFor(col).includes(a.current_state));
        return (
          <div
            key={col.key}
            style={{
              background: '#F8FAFC',
              borderRadius: '16px',
              padding: '1.1rem 0.85rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.85rem',
              border: '1px solid #E2E8F0',
              minHeight: '380px'
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: col.color }} />
                <span style={{ fontWeight: 800, fontSize: '0.9rem', color: '#0F172A' }}>{col.title}</span>
              </div>
              <span style={{ background: '#E2E8F0', color: '#475569', borderRadius: '9999px', padding: '0.15rem 0.55rem', fontSize: '0.76rem', fontWeight: 700 }}>
                {colApps.length}
              </span>
            </div>

            {colApps.length === 0 && (
              <div style={{ fontSize: '0.78rem', color: '#CBD5E1', textAlign: 'center', padding: '1.5rem 0' }}>
                Empty
              </div>
            )}

            {colApps.map((app) => {
              const tone = scoreTone(scores[app.id]);
              return (
                <div
                  key={app.id}
                  style={{
                    background: 'white',
                    borderRadius: '12px',
                    padding: '0.9rem',
                    boxShadow: '0 2px 8px rgba(148, 163, 184, 0.08)',
                    border: '1px solid #F1F5F9',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.65rem'
                  }}
                >
                  <div style={{ fontWeight: 800, fontSize: '0.9rem', color: '#0F172A' }}>
                    {app.job_title}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', color: '#64748B', fontSize: '0.8rem' }}>
                    <Building2 size={14} />
                    <span>{app.company_name}</span>
                  </div>

                  {app.review_status === 'NEEDS_REVIEW' && (
                    <span className="status-pill rejected" style={{ alignSelf: 'flex-start' }}>
                      <AlertCircle size={12} style={{ marginRight: '0.25rem' }} />
                      Needs review
                    </span>
                  )}

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '0.15rem' }}>
                    <span
                      onClick={() => onSelectAppForRAG(app)}
                      title="View job-fit breakdown"
                      style={{ fontSize: '0.74rem', background: tone.bg, color: tone.fg, padding: '0.25rem 0.5rem', borderRadius: '9999px', fontWeight: 700, cursor: 'pointer' }}
                    >
                      {tone.label === '—' ? 'No score' : tone.label}
                    </span>
                    <div style={{ display: 'flex', gap: '0.3rem' }}>
                      <button
                        onClick={() => onSelectAppForRAG(app)}
                        style={{ border: 'none', background: '#F1F5F9', borderRadius: '6px', padding: '0.32rem', cursor: 'pointer', color: '#475569' }}
                        title="RAG Compatibility"
                      >
                        <FileText size={14} />
                      </button>
                      <button
                        onClick={() => onSelectAppForAIDraft(app)}
                        style={{ border: 'none', background: '#EFF6FF', borderRadius: '6px', padding: '0.32rem', cursor: 'pointer', color: '#2563EB' }}
                        title="AI Email Draft"
                      >
                        <Sparkles size={14} />
                      </button>
                      <button
                        onClick={() => onProposeEvent(app)}
                        style={{ border: 'none', background: '#F5F3FF', borderRadius: '6px', padding: '0.32rem', cursor: 'pointer', color: '#7C3AED' }}
                        title="Propose calendar event"
                      >
                        <Calendar size={14} />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        );
      })}
    </div>
  );
}
