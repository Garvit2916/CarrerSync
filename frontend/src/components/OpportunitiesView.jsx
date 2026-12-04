import React from 'react';
import { Compass, Building2, Briefcase, ExternalLink } from 'lucide-react';

/**
 * Shows leads discovered by the ingestion pipeline (/opportunities).
 * Opportunities are NOT applications yet -- they are un-promoted job leads.
 */
export default function OpportunitiesView({ opportunities, loading }) {
  if (loading) {
    return <div className="empty-panel">Loading opportunities...</div>;
  }

  if (!opportunities.length) {
    return (
      <div className="empty-panel">
        <Compass size={32} />
        <div style={{ fontWeight: 800, marginTop: '0.75rem' }}>No leads discovered yet</div>
        <p style={{ fontSize: '0.85rem', marginTop: '0.35rem' }}>
          Run <code>python main.py --limit 5</code> to ingest career emails and populate this list.
        </p>
      </div>
    );
  }

  return (
    <div className="table-card-wrapper animate-fade-in">
      <table className="custom-table">
        <thead>
          <tr className="table-header-row">
            <th>Company</th>
            <th>Role</th>
            <th>Platform</th>
            <th>Discovered</th>
            <th>Status</th>
            <th>Apply</th>
          </tr>
        </thead>
        <tbody>
          {opportunities.map((opp) => (
            <tr key={opp.id} className="table-body-row">
              <td>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 700 }}>
                  <Building2 size={15} />
                  {opp.company_name}
                </div>
              </td>
              <td>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Briefcase size={15} />
                  {opp.job_title}
                </div>
              </td>
              <td>{opp.platform || 'Unknown'}</td>
              <td>{opp.discovered_at ? new Date(opp.discovered_at).toLocaleDateString() : '—'}</td>
              <td>
                <span className="status-pill review">
                  {opp.is_promoted ? 'Promoted' : 'Lead'}
                </span>
              </td>
              <td>
                {opp.apply_url ? (
                  <a
                    className="apply-link"
                    href={opp.apply_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    title={
                      opp.apply_source === 'official-careers'
                        ? `Official ${opp.company_name} careers page`
                        : 'Search for the official careers page'
                    }
                  >
                    Apply <ExternalLink size={13} />
                  </a>
                ) : (
                  <span style={{ color: '#94A3B8' }}>—</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
