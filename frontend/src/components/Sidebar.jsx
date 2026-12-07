import React, { useState } from 'react';
import {
  Briefcase,
  Layers,
  FileText,
  AlertCircle,
  Calendar,
  Sparkles,
  Plus,
  ChevronRight,
  User,
  Compass,
  Mail
} from 'lucide-react';

export default function Sidebar({ activeTab, setActiveTab, onOpenCreateModal, onOpenReviewModal, reviewsCount }) {
  const [showSubMenu, setShowSubMenu] = useState(false);

  const openReview = () => {
    setActiveTab('review');
    onOpenReviewModal();
  };

  return (
    <aside className="sidebar">
      {/* Brand Header */}
      <div className="sidebar-logo-container">
        <div className="sidebar-logo-icon">
          <Briefcase size={22} />
        </div>
        <span className="sidebar-logo-text">CareerSync</span>
      </div>

      {/* Add Application Button */}
      <button className="sidebar-add-btn" onClick={onOpenCreateModal}>
        <Plus size={18} />
        <span>+ Add Application</span>
      </button>

      {/* Navigation List */}
      <nav className="sidebar-nav">
        {/* Candidate Profile — previously had no click handler at all */}
        <div
          className={`nav-item ${activeTab === 'profile' ? 'active' : ''}`}
          onClick={() => setActiveTab('profile')}
        >
          <User size={18} />
          <span>Candidate Profile</span>
        </div>

        {/* Applications + submenu */}
        <div
          className={`nav-item ${activeTab === 'applications' || activeTab === 'ai-draft' ? 'active' : ''}`}
          onClick={() => setActiveTab('applications')}
          onMouseEnter={() => setShowSubMenu(true)}
          onMouseLeave={() => setShowSubMenu(false)}
        >
          <Layers size={18} />
          <span>Applications</span>
          <ChevronRight size={16} style={{ marginLeft: 'auto', opacity: 0.7 }} />

          {showSubMenu && (
            <div className="nav-popover">
              <div
                className="nav-popover-item"
                onClick={(e) => { e.stopPropagation(); setActiveTab('applications'); }}
              >
                All Active Jobs
              </div>
              <div
                className="nav-popover-item"
                onClick={(e) => { e.stopPropagation(); setActiveTab('opportunities'); }}
              >
                Discovered Opportunities
              </div>
            </div>
          )}
        </div>

        {/* Resume RAG Matcher */}
        <div
          className={`nav-item ${activeTab === 'resume' ? 'active' : ''}`}
          onClick={() => setActiveTab('resume')}
        >
          <FileText size={18} />
          <span>Resume RAG Matcher</span>
        </div>

        {/* Gmail Email Sync */}
        <div
          className={`nav-item ${activeTab === 'gmail' ? 'active' : ''}`}
          onClick={() => setActiveTab('gmail')}
        >
          <Mail size={18} />
          <span>Gmail Email Sync</span>
        </div>

        {/* Human Review Queue */}
        <div
          className={`nav-item ${activeTab === 'review' ? 'active' : ''}`}
          onClick={openReview}
        >
          <AlertCircle size={18} />
          <span>Review Queue</span>
          {reviewsCount > 0 && (
            <span className="nav-count-badge">{reviewsCount}</span>
          )}
        </div>

        {/* Calendar HITL */}
        <div
          className={`nav-item ${activeTab === 'calendar' ? 'active' : ''}`}
          onClick={() => setActiveTab('calendar')}
        >
          <Calendar size={18} />
          <span>Calendar HITL</span>
        </div>

        {/* AI Response Generator */}
        <div
          className={`nav-item ${activeTab === 'ai-draft' ? 'active' : ''}`}
          onClick={() => setActiveTab('ai-draft')}
        >
          <Sparkles size={18} />
          <span>AI Response Generator</span>
        </div>

        {/* Leads shortcut */}
        <div
          className={`nav-item ${activeTab === 'opportunities' ? 'active' : ''}`}
          onClick={() => setActiveTab('opportunities')}
        >
          <Compass size={18} />
          <span>Discovered Leads</span>
        </div>
      </nav>
    </aside>
  );
}
