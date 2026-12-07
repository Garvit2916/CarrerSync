import React, { useState, useEffect } from 'react';
import { X, Upload, CheckCircle2, AlertTriangle, FileText } from 'lucide-react';
import API_BASE from '../api';

export default function ResumeRAGModal({ app, onClose }) {
  const [loading, setLoading] = useState(false);
  const [compatibility, setCompatibility] = useState(null);
  const [resumeText, setResumeText] = useState('');
  const [file, setFile] = useState(null);
  const [uploadMessage, setUploadMessage] = useState('');
  const [uploadError, setUploadError] = useState('');

  const fetchCompatibility = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/applications/${app.id}/compatibility`);
      if (res.ok) {
        setCompatibility(await res.json());
      }
    } catch {
      setCompatibility(null);
    }
  };

  useEffect(() => {
    if (app) {
      setCompatibility(null);
      setUploadMessage('');
      setUploadError('');
      fetchCompatibility();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [app]);

  const handleUpload = async (e) => {
    e.preventDefault();
    setUploadError('');
    setUploadMessage('');

    if (!file && !resumeText.trim()) {
      setUploadError('Choose a resume file or paste resume text first.');
      return;
    }

    setLoading(true);
    try {
      const formData = new FormData();
      if (file) formData.append('file', file);
      if (resumeText.trim()) formData.append('raw_text', resumeText);

      const res = await fetch(`${API_BASE}/api/resume/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        let detail = `Upload failed (HTTP ${res.status})`;
        try { detail = (await res.json()).detail || detail; } catch { /* not JSON; keep status */ }
        setUploadError(detail);
        return;
      }

      const data = await res.json();
      setUploadMessage(
        `Resume indexed: ${data.character_count.toLocaleString()} characters, ` +
        `${data.extracted_skills.length} skills detected.`
      );
      setFile(null);
      setResumeText('');
      await fetchCompatibility();
    } catch (err) {
      setUploadError(`Could not reach the API: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  if (!app) return null;

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        {/* Header */}
        <div className="modal-header">
          <div>
            <h2>Resume RAG Matcher</h2>
            <p style={{ fontSize: '0.85rem', color: '#64748B', marginTop: '2px' }}>
              Job-Fit Analysis for <strong>{app.job_title}</strong> at <strong>{app.company_name}</strong>
            </p>
          </div>
          <button className="modal-close-btn" onClick={onClose}>
            <X size={18} />
          </button>
        </div>

        {loading && !compatibility && (
          <div style={{ textAlign: 'center', padding: '1.5rem', color: '#94A3B8' }}>
            Calculating match score...
          </div>
        )}

        {/* Compatibility Gauge */}
        {compatibility && (
          <div 
            style={{ 
              background: 'linear-gradient(135deg, #F0FDF4 0%, #DCFCE7 100%)',
              borderRadius: '16px',
              padding: '1.5rem',
              border: '1px solid #BBF7D0',
              display: 'flex',
              alignItems: 'center',
              gap: '1.5rem'
            }}
          >
            <div 
              style={{
                width: '75px',
                height: '75px',
                borderRadius: '50%',
                background: '#16A34A',
                color: 'white',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                fontWeight: 900,
                fontSize: '1.4rem',
                boxShadow: '0 4px 14px rgba(22, 163, 74, 0.3)',
                flexShrink: 0
              }}
            >
              {compatibility.match_score}%
            </div>
            <div>
              <div style={{ fontWeight: 800, fontSize: '1.1rem', color: '#14532D' }}>
                {compatibility.match_category}
              </div>
              <div style={{ fontSize: '0.88rem', color: '#166534', marginTop: '4px' }}>
                {compatibility.summary_analysis}
              </div>
            </div>
          </div>
        )}

        {/* Skills Breakdown */}
        {compatibility && (
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
            {/* Matching Skills */}
            <div style={{ background: '#F8FAFC', borderRadius: '12px', padding: '1rem', border: '1px solid #E2E8F0' }}>
              <div style={{ fontWeight: 700, fontSize: '0.88rem', color: '#16A34A', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                <CheckCircle2 size={16} />
                <span>Matching Skills ({compatibility.matching_skills.length})</span>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                {compatibility.matching_skills.map((s) => (
                  <span key={s} style={{ background: '#DCFCE7', color: '#15803D', padding: '0.25rem 0.55rem', borderRadius: '6px', fontSize: '0.78rem', fontWeight: 600 }}>
                    {s}
                  </span>
                ))}
              </div>
            </div>

            {/* Missing Skills */}
            <div style={{ background: '#F8FAFC', borderRadius: '12px', padding: '1rem', border: '1px solid #E2E8F0' }}>
              <div style={{ fontWeight: 700, fontSize: '0.88rem', color: '#EA580C', display: 'flex', alignItems: 'center', gap: '0.4rem', marginBottom: '0.75rem' }}>
                <AlertTriangle size={16} />
                <span>Skills Gaps ({compatibility.missing_skills.length})</span>
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
                {compatibility.missing_skills.length === 0 ? (
                  <span style={{ fontSize: '0.82rem', color: '#64748B' }}>None! Perfect alignment.</span>
                ) : (
                  compatibility.missing_skills.map((s) => (
                    <span key={s} style={{ background: '#FFEDD5', color: '#C2410C', padding: '0.25rem 0.55rem', borderRadius: '6px', fontSize: '0.78rem', fontWeight: 600 }}>
                      {s}
                    </span>
                  ))
                )}
              </div>
            </div>
          </div>
        )}

        {/* Tailoring guidance from the role-aware job-fit engine */}
        {compatibility &&
          ((compatibility.tailored_suggestions && compatibility.tailored_suggestions.length > 0) ||
            compatibility.tailored_summary) && (
            <div
              style={{
                background: '#F8FAFC',
                borderRadius: '12px',
                padding: '1rem',
                border: '1px solid #E2E8F0',
              }}
            >
              <div
                style={{
                  fontWeight: 700,
                  fontSize: '0.88rem',
                  color: '#334155',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  marginBottom: '0.6rem',
                }}
              >
                <span>Tailored Resume Guidance</span>
                {compatibility.role_profile && (
                  <span
                    style={{
                      background: '#E0E7FF',
                      color: '#3730A3',
                      padding: '0.2rem 0.55rem',
                      borderRadius: '6px',
                      fontSize: '0.72rem',
                      fontWeight: 700,
                    }}
                  >
                    {compatibility.role_profile.replaceAll('_', ' ')} profile
                  </span>
                )}
              </div>

              {compatibility.tailored_summary && (
                <p style={{ fontSize: '0.84rem', color: '#475569', marginBottom: '0.6rem' }}>
                  <strong>Suggested summary:</strong> {compatibility.tailored_summary}
                </p>
              )}

              {Array.isArray(compatibility.tailored_suggestions) &&
                compatibility.tailored_suggestions.length > 0 && (
                  <ul
                    style={{
                      margin: 0,
                      paddingLeft: '1.1rem',
                      fontSize: '0.83rem',
                      color: '#475569',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.35rem',
                    }}
                  >
                    {compatibility.tailored_suggestions.map((tip) => (
                      <li key={tip}>{tip}</li>
                    ))}
                  </ul>
                )}
            </div>
          )}

        {/* Update Resume Section */}
        <div style={{ borderTop: '1px solid #F1F5F9', paddingTop: '1rem' }}>
          <h4 style={{ fontSize: '0.92rem', fontWeight: 700, marginBottom: '0.5rem' }}>
            Update Candidate Resume
          </h4>

          {/* Real file picker — the previous UI had no <input type="file"> at all */}
          <label
            htmlFor="resume-file-input"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              border: '1.5px dashed #CBD5E1',
              borderRadius: '10px',
              padding: '0.75rem',
              background: '#F8FAFC',
              cursor: 'pointer',
              fontSize: '0.85rem',
              color: '#475569',
              fontWeight: 600
            }}
            onMouseOver={(e) => (e.currentTarget.style.borderColor = '#4F75FF')}
            onMouseOut={(e) => (e.currentTarget.style.borderColor = '#CBD5E1')}
          >
            <FileText size={16} style={{ color: '#4F75FF' }} />
            <span>
              {file ? file.name : 'Choose a resume file (.pdf, .docx, .txt, .md)'}
            </span>
          </label>
          <input
            id="resume-file-input"
            type="file"
            accept=".pdf,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />

          <textarea
            rows={3}
            placeholder="...or paste raw resume text / a skills list to re-evaluate the match score"
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            style={{
              width: '100%',
              padding: '0.75rem',
              borderRadius: '10px',
              border: '1px solid #E2E8F0',
              outline: 'none',
              fontSize: '0.85rem',
              marginTop: '0.75rem',
              fontFamily: 'inherit'
            }}
          />

          <button
            onClick={handleUpload}
            disabled={loading}
            style={{
              marginTop: '0.75rem',
              background: loading ? '#94A3B8' : '#4F75FF',
              color: 'white',
              border: 'none',
              borderRadius: '9999px',
              padding: '0.6rem 1.2rem',
              fontSize: '0.85rem',
              fontWeight: 700,
              cursor: loading ? 'not-allowed' : 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.4rem'
            }}
          >
            <Upload size={15} />
            <span>{loading ? 'Uploading...' : 'Update Resume & Re-evaluate'}</span>
          </button>

          {uploadError && (
            <div
              style={{
                marginTop: '0.75rem',
                background: '#FEF2F2',
                border: '1px solid #FECACA',
                color: '#B91C1C',
                borderRadius: '10px',
                padding: '0.7rem',
                fontSize: '0.82rem',
                fontWeight: 600,
                display: 'flex',
                gap: '0.45rem',
                alignItems: 'flex-start'
              }}
            >
              <AlertTriangle size={15} style={{ flexShrink: 0, marginTop: '1px' }} />
              <span>{uploadError}</span>
            </div>
          )}

          {uploadMessage && (
            <div
              style={{
                marginTop: '0.75rem',
                background: '#F0FDF4',
                border: '1px solid #BBF7D0',
                color: '#15803D',
                borderRadius: '10px',
                padding: '0.7rem',
                fontSize: '0.82rem',
                fontWeight: 600,
                display: 'flex',
                gap: '0.45rem',
                alignItems: 'center'
              }}
            >
              <CheckCircle2 size={15} style={{ flexShrink: 0 }} />
              <span>{uploadMessage}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
