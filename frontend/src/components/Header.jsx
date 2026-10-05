import React from 'react';
import { Search, Bell, ChevronDown } from 'lucide-react';

export default function Header({ searchQuery, setSearchQuery, reviewCount, onOpenReviewModal, activeTab }) {
  return (
    <header className="top-header">
      <div className="header-title-section">
        <h1>
          {activeTab === 'calendar'
            ? 'Calendar Approval Queue'
            : activeTab === 'resume'
              ? 'Resume RAG Matcher'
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

        {/* Local initials avatar: the previous Unsplash URL broke offline */}
        <div className="user-avatar" title="Candidate (local profile)">
          <span className="avatar-initials">CS</span>
          <ChevronDown size={14} style={{ color: '#64748B' }} />
        </div>
      </div>
    </header>
  );
}
