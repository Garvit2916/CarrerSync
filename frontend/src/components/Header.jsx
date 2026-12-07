import React from 'react';
import { Search, Bell, ChevronDown } from 'lucide-react';

/** Derives up to two uppercase initials from a display name. */
function initialsOf(name) {
  const tokens = (name || '').trim().split(/\s+/).filter(Boolean);
  if (tokens.length === 0) return 'CS';
  if (tokens.length === 1) return tokens[0].slice(0, 2).toUpperCase();
  return (tokens[0][0] + tokens[tokens.length - 1][0]).toUpperCase();
}

export default function Header({
  searchQuery,
  setSearchQuery,
  reviewCount,
  onOpenReviewModal,
  activeTab,
  account,
  onOpenAccount,
}) {
  return (
    <header className="top-header">
      <div className="header-title-section">
        <h1>
          {activeTab === 'calendar'
            ? 'Calendar Approval Queue'
            : activeTab === 'resume'
              ? 'Resume RAG Matcher'
              : activeTab === 'gmail'
                ? 'Gmail Email Sync'
                : activeTab === 'opportunities'
                  ? 'Discovered Opportunities'
                  : activeTab === 'profile'
                    ? 'Candidate Profile'
                    : activeTab === 'ai-draft'
                      ? 'AI Response Generator'
                      : 'Career Tracking Dashboard'}
        </h1>
        <p>Automated Intake, Presidio PII Protection &amp; Local AI Job Intelligence</p>
      </div>

      <div className="header-actions">
        {/* Search Input */}
        <div className="search-box">
          <Search size={16} />
          <input 
            type="text" 
            placeholder="Search company, role, requisition..." 
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        {/* Bell opens the human review queue; was previously inert */}
        <button className="icon-btn" onClick={onOpenReviewModal} title="Open review queue">
          <Bell size={18} />
          {reviewCount > 0 && <span className="notification-badge">{reviewCount}</span>}
        </button>

        {/* Real account identity; opens the account panel */}
        <button
          className="user-avatar"
          onClick={onOpenAccount}
          title={account?.email ? `Signed in as ${account.email}` : 'Account settings'}
          style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', border: 'none', cursor: 'pointer', background: 'transparent' }}
        >
          <span className="avatar-initials">{initialsOf(account?.display_name)}</span>
          <span style={{ fontSize: '0.8rem', fontWeight: 800, color: '#334155', maxWidth: '130px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            {account?.display_name || 'Candidate'}
          </span>
          <ChevronDown size={14} style={{ color: '#64748B' }} />
        </button>
      </div>
    </header>
  );
}
