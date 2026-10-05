import React, { useState, useEffect, useCallback } from 'react';
import './App.css';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import FilterTabs from './components/FilterTabs';
import TableView from './components/TableView';
import KanbanView from './components/KanbanView';
import OpportunitiesView from './components/OpportunitiesView';
import CalendarView from './components/CalendarView';
import ResumeManager from './components/ResumeManager';
import ResumeRAGModal from './components/ResumeRAGModal';
import AIEmailModal from './components/AIEmailModal';
import CreateAppModal from './components/CreateAppModal';
import ReviewQueueModal from './components/ReviewQueueModal';
import ProfileView from './components/ProfileView';
import API_BASE from './api';

export default function App() {
  const [activeTab, setActiveTab] = useState('applications');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [viewMode, setViewMode] = useState('table');
  const [searchQuery, setSearchQuery] = useState('');

  const [applications, setApplications] = useState([]);
  const [opportunities, setOpportunities] = useState([]);
  const [proposals, setProposals] = useState([]);
  const [reviewsCount, setReviewsCount] = useState(0);
  const [scores, setScores] = useState({});
  const [resumeInfo, setResumeInfo] = useState(null);

  const [loading, setLoading] = useState(true);
  const [loadingExtras, setLoadingExtras] = useState(false);
  const [apiError, setApiError] = useState('');
  const [calendarError, setCalendarError] = useState('');
  const [toast, setToast] = useState('');

  const [selectedAppForRAG, setSelectedAppForRAG] = useState(null);
  const [selectedAppForAIDraft, setSelectedAppForAIDraft] = useState(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showReviewModal, setShowReviewModal] = useState(false);

  const flash = useCallback((message) => {
    setToast(message);
    window.setTimeout(() => setToast(''), 3200);
  }, []);

  const fetchApplications = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/applications`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setApplications(Array.isArray(data) ? data : []);
      setApiError('');
      return Array.isArray(data) ? data : [];
    } catch (err) {
      setApplications([]);
      setApiError(
        `Cannot reach the CareerSync API at ${API_BASE}. Start it with: uvicorn app.api.app:app`
      );
      return [];
    }
  }, []);

  const fetchReviewCount = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/reviews`);
      if (res.ok) {
        const data = await res.json();
        setReviewsCount(Array.isArray(data) ? data.length : 0);
      }
    } catch (err) {
      /* the banner already reports connectivity problems */
    }
  }, []);

  const fetchOpportunities = useCallback(async () => {
    setLoadingExtras(true);
    try {
      const res = await fetch(`${API_BASE}/opportunities`);
      if (res.ok) {
        const data = await res.json();
        setOpportunities(Array.isArray(data) ? data : []);
      }
    } finally {
      setLoadingExtras(false);
    }
  }, []);

  const fetchProposals = useCallback(async () => {
    setLoadingExtras(true);
    setCalendarError('');
    try {
      const res = await fetch(`${API_BASE}/calendar/proposals`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      setProposals(Array.isArray(data) ? data : []);
    } catch (err) {
      setProposals([]);
      setCalendarError(`Could not load calendar proposals: ${err.message}`);
    } finally {
      setLoadingExtras(false);
    }
  }, []);

  // Real job-fit scores: previously the UI hardcoded "88% Match" on every card.
  const fetchScores = useCallback(async (rows) => {
    const targets = rows.filter((a) => a && a.id);
    const entries = await Promise.all(
      targets.map(async (app) => {
        try {
          const res = await fetch(`${API_BASE}/api/applications/${app.id}/compatibility`);
          if (!res.ok) return [app.id, null];
          const data = await res.json();
          return [app.id, data.match_score];
        } catch (_) {
          return [app.id, null];
        }
      })
    );
    setScores(Object.fromEntries(entries));
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    const rows = await fetchApplications();
    await fetchReviewCount();
    await fetchScores(rows);
    setLoading(false);
  }, [fetchApplications, fetchReviewCount, fetchScores]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (activeTab === 'opportunities') fetchOpportunities();
    if (activeTab === 'calendar') fetchProposals();
  }, [activeTab, fetchOpportunities, fetchProposals]);

  const refreshAll = useCallback(async () => {
    const rows = await fetchApplications();
    await fetchReviewCount();
    await fetchScores(rows);
  }, [fetchApplications, fetchReviewCount, fetchScores]);

  const decideProposal = async (proposalId, action) => {
    try {
      const res = await fetch(`${API_BASE}/calendar/proposals/${proposalId}/${action}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(action === 'reject' ? { note: 'Rejected from dashboard.' } : {}),
      });
      if (!res.ok) {
        let detail = `HTTP ${res.status}`;
        try { detail = (await res.json()).detail || detail; } catch (_) { /* keep */ }
        flash(`Failed: ${detail}`);
        return;
      }
      flash(action === 'approve' ? 'Calendar event created.' : 'Proposal rejected.');
      await fetchProposals();
    } catch (err) {
      flash(`Failed: ${err.message}`);
    }
  };

  const proposeEvent = async (app) => {
    try {
      const res = await fetch(`${API_BASE}/applications/${app.id}/calendar/propose`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ duration_minutes: 45 }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      flash('Calendar proposal staged — approve it under Calendar HITL.');
      await fetchProposals();
    } catch (err) {
      flash(`Could not stage proposal: ${err.message}`);
    }
  };

  // Field is application_ref_id in the API (requisition_id never existed).
  const filteredApps = applications.filter((app) => {
    const q = searchQuery.trim().toLowerCase();
    const matchesSearch =
      !q ||
      (app.company_name || '').toLowerCase().includes(q) ||
      (app.job_title || '').toLowerCase().includes(q) ||
      (app.application_ref_id || '').toLowerCase().includes(q) ||
      (app.platform || '').toLowerCase().includes(q);

    if (!matchesSearch) return false;
    if (statusFilter === 'ALL') return true;
    if (statusFilter === 'CLOSED') {
      return ['REJECTED', 'WITHDRAWN', 'EXPIRED'].includes(app.current_state);
    }
    if (statusFilter === 'REVIEW') {
      return app.review_status === 'NEEDS_REVIEW';
    }
    return app.current_state === statusFilter;
  });

  const sharedViewProps = {
    applications: filteredApps,
    scores,
    onSelectAppForRAG: setSelectedAppForRAG,
    onSelectAppForAIDraft: setSelectedAppForAIDraft,
    onProposeEvent: proposeEvent,
  };

  return (
    <div className="app-container">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        onOpenCreateModal={() => setShowCreateModal(true)}
        onOpenReviewModal={() => setShowReviewModal(true)}
        reviewsCount={reviewsCount}
      />

      <main className="main-workspace">
        <Header
          searchQuery={searchQuery}
          setSearchQuery={setSearchQuery}
          reviewCount={reviewsCount}
          onOpenReviewModal={() => setShowReviewModal(true)}
          activeTab={activeTab}
        />

        {apiError && (
          <div className="error-banner">
            <strong>API unreachable.</strong> {apiError}
            <button className="link-btn" onClick={loadAll}>Retry</button>
          </div>
        )}

        {toast && <div className="toast-banner">{toast}</div>}

        {(activeTab === 'applications' || activeTab === 'ai-draft') && (
          <>
            <FilterTabs
              statusFilter={statusFilter}
              setStatusFilter={setStatusFilter}
              viewMode={viewMode}
              setViewMode={setViewMode}
              applications={applications}
            />

            {activeTab === 'ai-draft' && (
              <div className="info-banner">
                Pick a role below and use <strong>AI Reply</strong> to generate an interview
                confirmation, reschedule request, follow-up, salary inquiry or decline.
              </div>
            )}

            {loading ? (
              <div className="empty-panel">Loading applications...</div>
            ) : viewMode === 'table' ? (
              <TableView {...sharedViewProps} />
            ) : (
              <KanbanView {...sharedViewProps} />
            )}
          </>
        )}

        {activeTab === 'opportunities' && (
          <OpportunitiesView opportunities={opportunities} loading={loadingExtras} />
        )}

        {activeTab === 'calendar' && (
          <CalendarView
            proposals={proposals}
            loading={loadingExtras}
            error={calendarError}
            onDecide={decideProposal}
            onRefresh={fetchProposals}
          />
        )}

        {activeTab === 'resume' && (
          <ResumeManager resumeInfo={resumeInfo} onUploaded={setResumeInfo} />
        )}

        {activeTab === 'profile' && (
          <ProfileView
            applications={applications}
            reviewsCount={reviewsCount}
            opportunities={opportunities}
            proposals={proposals}
            resumeInfo={resumeInfo}
          />
        )}
      </main>

      {selectedAppForRAG && (
        <ResumeRAGModal app={selectedAppForRAG} onClose={() => setSelectedAppForRAG(null)} />
      )}

      {selectedAppForAIDraft && (
        <AIEmailModal app={selectedAppForAIDraft} onClose={() => setSelectedAppForAIDraft(null)} />
      )}

      {showCreateModal && (
        <CreateAppModal
          onClose={() => setShowCreateModal(false)}
          onCreated={async () => {
            await refreshAll();
            flash('Application added.');
          }}
        />
      )}

      {showReviewModal && (
        <ReviewQueueModal
          onClose={() => setShowReviewModal(false)}
          onResolved={async () => {
            await refreshAll();
            flash('Review resolved.');
          }}
        />
      )}
    </div>
  );
}
