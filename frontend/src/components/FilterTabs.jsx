import React from 'react';
import { Table, LayoutGrid } from 'lucide-react';

export default function FilterTabs({
  statusFilter,
  setStatusFilter,
  viewMode,
  setViewMode,
  applications = [],
}) {
  const CLOSED_STATES = ['REJECTED', 'WITHDRAWN', 'EXPIRED'];

  // Counts come from the live application list, so the tabs reflect reality.
  const countFor = (key) => {
    if (key === 'ALL') return applications.length;
    if (key === 'CLOSED') {
      return applications.filter((a) => CLOSED_STATES.includes(a.current_state)).length;
    }
    if (key === 'REVIEW') {
      return applications.filter((a) => a.review_status === 'NEEDS_REVIEW').length;
    }
    return applications.filter((a) => a.current_state === key).length;
  };

  const tabs = [
    { key: 'ALL', label: 'All Jobs' },
    { key: 'APPLIED', label: 'Applied' },
    { key: 'ASSESSMENT', label: 'Assessment' },
    { key: 'INTERVIEW', label: 'Interview' },
    { key: 'OFFER_SELECTED', label: 'Offer' },
    { key: 'REVIEW', label: 'Needs Review' },
    { key: 'CLOSED', label: 'Closed' },
  ];

  return (
    <div className="filter-section">
      <span className="filter-label">Status:</span>
      <div className="filter-tabs">
        {tabs.map((tab) => {
          const count = countFor(tab.key);
          return (
            <button
              key={tab.key}
              className={`filter-tab ${statusFilter === tab.key ? 'active' : ''}`}
              onClick={() => setStatusFilter(tab.key)}
            >
              {tab.label}
              <span className="filter-count">{count}</span>
            </button>
          );
        })}
      </div>

      {/* View Switcher: Table vs Kanban */}
      <div className="view-toggle">
        <button
          className={`view-toggle-btn ${viewMode === 'table' ? 'active' : ''}`}
          onClick={() => setViewMode('table')}
        >
          <Table size={15} />
          <span>Table</span>
        </button>
        <button
          className={`view-toggle-btn ${viewMode === 'kanban' ? 'active' : ''}`}
          onClick={() => setViewMode('kanban')}
        >
          <LayoutGrid size={15} />
          <span>Kanban</span>
        </button>
      </div>
    </div>
  );
}
