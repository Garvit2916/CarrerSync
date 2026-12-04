import React from 'react';
import {
  ArrowRight,
  BriefcaseBusiness,
  CalendarCheck,
  FileSearch,
  MailCheck,
  ShieldCheck,
  Sparkles,
  Target,
} from 'lucide-react';
import { navigate } from '../router';

const FEATURES = [
  {
    icon: MailCheck,
    title: 'Automatic intake',
    body: 'Career emails are parsed, de-duplicated and turned into tracked applications without manual copy-paste.',
  },
  {
    icon: Target,
    title: 'Lifecycle intelligence',
    body: 'Every update moves through a validated ATS state machine, with contradictory signals routed to human review.',
  },
  {
    icon: ShieldCheck,
    title: 'PII protection',
    body: 'Presidio redaction runs before storage so personal data never leaks into analytics or AI prompts.',
  },
  {
    icon: FileSearch,
    title: 'Resume match scoring',
    body: 'Compare your resume against each role and see the skills you already match and the gaps to close.',
  },
  {
    icon: CalendarCheck,
    title: 'Calendar approval queue',
    body: 'Interview and deadline events are proposed, then created only after you explicitly approve them.',
  },
  {
    icon: BriefcaseBusiness,
    title: 'Official apply links',
    body: 'Jump straight to each company’s own careers page — never an expired job-board redirect.',
  },
];

const STEPS = [
  { number: '01', title: 'Create your account', body: 'Sign in locally with email and password. No external identity provider required.' },
  { number: '02', title: 'Connect your workflow', body: 'Track applications manually or ingest career mail with the optional CLI pipeline.' },
  { number: '03', title: 'Apply with confidence', body: 'Use live official career links, fit scores and approval queues to move faster.' },
];

export default function LandingPage({ isAuthenticated }) {
  return (
    <div className="landing-page">
      <header className="landing-nav">
        <button className="brand" onClick={() => navigate('/')} aria-label="CareerSync home">
          <span className="brand-mark">CS</span>
          <span className="brand-name">CareerSync</span>
        </button>
        <nav className="landing-nav-links" aria-label="Primary">
          <a href="#features">Features</a>
          <a href="#how-it-works">How it works</a>
          <button
            className="btn-nav"
            onClick={() => navigate(isAuthenticated ? '/dashboard' : '/login')}
          >
            {isAuthenticated ? 'Open dashboard' : 'Sign in'}
          </button>
        </nav>
      </header>

      <main>
        <section className="landing-hero">
          <div className="landing-hero-copy">
            <span className="eyebrow">
              <Sparkles size={14} /> AI-assisted career operations
            </span>
            <h1>
              Turn scattered career emails into a
              <span className="hero-gradient"> clear application pipeline.</span>
            </h1>
            <p className="hero-subtitle">
              CareerSync tracks every opportunity, protects your personal data and keeps
              the next action in front of you — from first lead to signed offer.
            </p>
            <div className="hero-actions">
              <button
                className="btn-primary btn-hero"
                onClick={() => navigate(isAuthenticated ? '/dashboard' : '/login')}
              >
                {isAuthenticated ? 'Go to dashboard' : 'Get started free'}
                <ArrowRight size={17} />
              </button>
              <button className="btn-ghost btn-hero" onClick={() => navigate('/login')}>
                I already have an account
              </button>
            </div>
            <div className="hero-trust">
              <span>Local accounts</span>
              <span>Private by default</span>
              <span>No job-board detours</span>
            </div>
          </div>

          <div className="landing-hero-card" aria-hidden="true">
            <div className="preview-topbar">
              <span className="preview-dot" />
              <span className="preview-dot" />
              <span className="preview-dot" />
              <span className="preview-title">Application pipeline</span>
            </div>
            <div className="preview-stat-row">
              <div>
                <strong>24</strong>
                <span>Active roles</span>
              </div>
              <div>
                <strong>6</strong>
                <span>Interviews</span>
              </div>
              <div>
                <strong>92%</strong>
                <span>Top match</span>
              </div>
            </div>
            <div className="preview-list">
              {[
                ['Infosys', 'Backend Developer', 'Applied'],
                ['Stripe', 'Software Engineer', 'Interview'],
                ['Razorpay', 'Platform Engineer', 'Assessment'],
                ['Google', 'STEP Intern', 'Offer'],
              ].map(([company, role, state]) => (
                <div className="preview-row" key={`${company}-${role}`}>
                  <span className="preview-avatar">{company.slice(0, 1)}</span>
                  <span className="preview-role">
                    <strong>{role}</strong>
                    <small>{company}</small>
                  </span>
                  <span className={`preview-pill preview-pill-${state.toLowerCase()}`}>{state}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="landing-features" id="features">
          <div className="section-heading">
            <span className="eyebrow">Everything in one workspace</span>
            <h2>Built for the way applications actually progress</h2>
            <p>
              Not another spreadsheet. CareerSync understands the lifecycle behind each email
              and keeps every next step accountable.
            </p>
          </div>
          <div className="feature-grid">
            {FEATURES.map(({ icon: Icon, title, body }) => (
              <article className="feature-card" key={title}>
                <span className="feature-icon">
                  <Icon size={20} />
                </span>
                <h3>{title}</h3>
                <p>{body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="landing-steps" id="how-it-works">
          <div className="section-heading">
            <span className="eyebrow">How it works</span>
            <h2>From inbox noise to a calm, deliberate search</h2>
          </div>
          <div className="steps-grid">
            {STEPS.map((step) => (
              <article className="step-card" key={step.number}>
                <span className="step-number">{step.number}</span>
                <h3>{step.title}</h3>
                <p>{step.body}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="landing-cta">
          <div>
            <h2>Your next role deserves a better system.</h2>
            <p>Create a local account and bring your applications into focus in minutes.</p>
          </div>
          <button
            className="btn-primary btn-hero"
            onClick={() => navigate(isAuthenticated ? '/dashboard' : '/login')}
          >
            {isAuthenticated ? 'Open dashboard' : 'Create your account'}
            <ArrowRight size={17} />
          </button>
        </section>
      </main>

      <footer className="landing-footer">
        <span>CareerSync</span>
        <span>Intelligent career tracking · Local-first authentication</span>
      </footer>
    </div>
  );
}
