import React from 'react';
import { User, Briefcase, AlertCircle, Calendar, FileText, Award } from 'lucide-react';

function Stat({ icon: Icon, label, value, tone }) {
  const colors = {
    blue: ['#EFF6FF', '#2563EB'],
    amber: ['#FFF7ED', '#EA580C'],
    green: ['#F0FDF4', '#16A34A'],
    violet: ['#F5F3FF', '#7C3AED'],
    slate: ['#F8FAFC', '#475569'],
  };
  const [bg, fg] = colors[tone] || colors.slate;
  return (
    <div style={{ background: bg, borderRadius: '14px', padding: '1.1rem', display: 'flex', gap: '0.85rem', alignItems: 'center' }}>
      <div style={{ width: '40px', height: '40px', borderRadius: '10px', background: fg, color: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0 }}>
        <Icon size={19} />
      </div>
      <div>
        <div style={{ fontSize: '1.35rem', fontWeight: 900, color: '#0F172A', lineHeight: 1.1 }}>{value}</div>
        <div style={{ fontSize: '0.78rem', color: '#64748B', fontWeight: 600 }}>{label}</div>
      </div>
    </div>
  );
}

/**
 * Candidate profile / pipeline summary.
 *
 * The sidebar previously rendered this item with no click handler, so it did nothing.
 */
export default function ProfileView({ applications, reviewsCount, opportunities, proposals, resumeInfo }) {
  const byState = applications.reduce((acc, app) => {
    acc[app.current_state] = (acc[app.current_state] || 0) + 1;
    return acc;
  }, {});

  const needsReview = applications.filter((a) => a.review_status === 'NEEDS_REVIEW').length;
  const pendingProposals = proposals.filter((p) => p.status === 'PENDING').length;

  return (
    <div className="table-card-wrapper animate-fade-in" style={{ padding: '1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem', marginBottom: '1.25rem' }}>
        <div style={{ width: '48px', height: '48px', borderRadius: '14px', background: '#4F75FF', color: 'white', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <User size={24} />
        </div>
        <div>
          <h2 style={{ fontSize: '1.1rem', fontWeight: 800, color: '#0F172A' }}>Candidate Profile</h2>
          <p style={{ fontSize: '0.85rem', color: '#64748B' }}>Local-first ATS pipeline summary</p>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: '0.9rem' }}>
        <Stat icon={Briefcase} label="Active applications" value={applications.length} tone="blue" />
        <Stat icon={AlertCircle} label="Awaiting your review" value={needsReview || reviewsCount} tone="amber" />
        <Stat icon={Calendar} label="Pending calendar approvals" value={pendingProposals} tone="violet" />
        <Stat icon={Award} label="Discovered leads" value={opportunities.length} tone="green" />
        <Stat
          icon={FileText}
          label="Resume skills indexed"
          value={resumeInfo ? resumeInfo.extracted_skills.length : 0}
          tone="slate"
        />
      </div>

      <h3 style={{ fontSize: '0.95rem', fontWeight: 800, color: '#0F172A', margin: '1.5rem 0 0.6rem' }}>
        Pipeline breakdown
      </h3>
      {Object.keys(byState).length === 0 ? (
        <p style={{ fontSize: '0.85rem', color: '#94A3B8' }}>No applications yet.</p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
          {Object.entries(byState)
            .sort((a, b) => b[1] - a[1])
            .map(([state, count]) => (
              <div key={state} style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <span style={{ width: '150px', fontSize: '0.82rem', fontWeight: 700, color: '#334155' }}>{state}</span>
                <div style={{ flex: 1, background: '#F1F5F9', borderRadius: '9999px', height: '10px', overflow: 'hidden' }}>
                  <div style={{ width: `${(count / applications.length) * 100}%`, height: '100%', background: '#4F75FF' }} />
                </div>
                <span style={{ width: '26px', textAlign: 'right', fontSize: '0.82rem', fontWeight: 800, color: '#0F172A' }}>{count}</span>
              </div>
            ))}
        </div>
      )}
    </div>
  );
}
