import React, { useState } from 'react';
import { Upload, FileText, CheckCircle2, AlertTriangle } from 'lucide-react';
import API_BASE from '../api';

/**
 * Standalone resume manager.
 *
 * Uploads a real file or pasted text to POST /api/resume/upload (multipart), shows
 * the skills the backend extracted, and surfaces any error instead of failing silently.
 */
export default function ResumeManager({ resumeInfo, onUploaded }) {
  const [resumeText, setResumeText] = useState('');
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    if (!file && !resumeText.trim()) {
      setError('Choose a resume file or paste resume text first.');
      return;
    }

    setBusy(true);
    try {
      const formData = new FormData();
      if (file) {
        formData.append('file', file);
      }
      if (resumeText.trim()) {
        formData.append('raw_text', resumeText);
      }

      const res = await fetch(`${API_BASE}/api/resume/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        let detail = `Upload failed (HTTP ${res.status})`;
        try {
          detail = (await res.json()).detail || detail;
        } catch (_) { /* keep default */ }
        setError(detail);
        return;
      }

      const data = await res.json();
      setSuccess(
        `Indexed ${data.character_count.toLocaleString()} characters — ${data.extracted_skills.length} skills detected.`
      );
      setFile(null);
      setResumeText('');
      onUploaded(data);
    } catch (err) {
      setError(`Could not reach the API: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const current = resumeInfo;

  return (
    <div className="table-card-wrapper animate-fade-in" style={{ padding: '1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '1rem' }}>
        <FileText size={20} />
        <div>
          <h2 style={{ fontSize: '1.05rem', fontWeight: 800, color: '#0F172A' }}>Resume RAG Matcher</h2>
          <p style={{ fontSize: '0.85rem', color: '#64748B' }}>
            Upload your resume once, then open any application to see your job-fit score.
          </p>
        </div>
      </div>

      {current && current.character_count > 0 && (
        <div style={{ marginBottom: '1.25rem' }}>
          <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#16A34A', marginBottom: '0.4rem' }}>
            Currently indexed: {current.character_count.toLocaleString()} characters
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
            {current.extracted_skills.map((skill) => (
              <span
                key={skill}
                style={{
                  background: '#DCFCE7', color: '#15803D', padding: '0.25rem 0.55rem',
                  borderRadius: '6px', fontSize: '0.78rem', fontWeight: 600,
                }}
              >
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
        <label
          style={{
            border: '2px dashed #CBD5E1', borderRadius: '14px', padding: '1.25rem',
            textAlign: 'center', cursor: 'pointer', background: '#F8FAFC',
          }}
        >
          <input
            type="file"
            accept=".pdf,.docx,.txt,.md"
            style={{ display: 'none' }}
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <Upload size={22} color="#4F75FF" />
          <div style={{ fontWeight: 700, marginTop: '0.4rem', fontSize: '0.9rem' }}>
            {file ? file.name : 'Click to choose a resume file'}
          </div>
          <div style={{ fontSize: '0.78rem', color: '#94A3B8', marginTop: '0.2rem' }}>
            PDF, DOCX, TXT or MD
          </div>
        </label>

        <div>
          <label style={{ fontSize: '0.85rem', fontWeight: 700, color: '#334155', display: 'block', marginBottom: '0.35rem' }}>
            ...or paste resume text
          </label>
          <textarea
            rows={4}
            placeholder="Paste your resume or a skills list..."
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            style={{
              width: '100%', padding: '0.75rem', borderRadius: '10px',
              border: '1px solid #CBD5E1', outline: 'none', fontSize: '0.88rem', resize: 'vertical',
            }}
          />
        </div>

        {error && (
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', color: '#DC2626', fontSize: '0.85rem' }}>
            <AlertTriangle size={16} /> {error}
          </div>
        )}
        {success && (
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', color: '#16A34A', fontSize: '0.85rem' }}>
            <CheckCircle2 size={16} /> {success}
          </div>
        )}

        <button
          type="submit"
          disabled={busy}
          style={{
            alignSelf: 'flex-start', background: '#4F75FF', color: 'white', border: 'none',
            borderRadius: '9999px', padding: '0.65rem 1.3rem', fontSize: '0.88rem',
            fontWeight: 700, cursor: busy ? 'not-allowed' : 'pointer', opacity: busy ? 0.6 : 1,
            display: 'inline-flex', alignItems: 'center', gap: '0.45rem',
          }}
        >
          <Upload size={15} />
          <span>{busy ? 'Uploading...' : 'Index Resume'}</span>
        </button>
      </form>
    </div>
  );
}
