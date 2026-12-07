"""
Deterministic, explainable job-fit analysis for the Resume RAG matcher.

Why this module exists
----------------------
The original compatibility endpoint inferred requirements by checking whether a
skill name appeared *as a substring of the job title* and then defaulted to a
generic ``{python, react, sql, git, rest api}`` set. Because the default resume
contains nearly all of those, every application scored ~95%. That is neither
accurate nor useful for tailoring a resume.

This module replaces substring matching with:

  * role profiles (backend, frontend, data analyst, data scientist, DevOps,
    academic, product, design, generic software engineering),
  * alias-aware, word-boundary skill detection (``ai`` no longer matches
    ``email`` / ``said``; ``java`` no longer matches ``javascript``),
  * weighted required vs. preferred skills,
  * a resume-quality/experience signal, and
  * actionable tailoring suggestions and keywords.

The output is deliberately simple primitives so it can be returned directly by
the FastAPI compatibility endpoint.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Skill vocabulary
# ---------------------------------------------------------------------------
# Canonical skill keys are lowercase so callers/tests can treat them as stable
# identifiers. Values are aliases matched with word-like boundaries.
SKILL_ALIASES: Dict[str, List[str]] = {
    "python": ["python"],
    "java": ["java"],
    "javascript": ["javascript", "js", "ecmascript"],
    "typescript": ["typescript", "ts"],
    "c++": ["c++", "cpp"],
    "go": ["golang", "go lang"],
    "rust": ["rust"],
    "sql": ["sql", "mysql"],
    "postgresql": ["postgresql", "postgres"],
    "sqlite": ["sqlite"],
    "mongodb": ["mongodb", "mongo"],
    "redis": ["redis"],
    "react": ["react", "react.js", "reactjs"],
    "node.js": ["node.js", "nodejs", "node js"],
    "fastapi": ["fastapi"],
    "django": ["django"],
    "flask": ["flask"],
    "spring boot": ["spring boot", "springboot"],
    "rest api": ["rest api", "rest apis", "restful", "restful api", "api design"],
    "graphql": ["graphql"],
    "microservices": ["microservices", "micro services"],
    "system design": ["system design", "distributed systems", "system architecture"],
    "docker": ["docker", "containerization", "containers"],
    "kubernetes": ["kubernetes", "k8s"],
    "aws": ["aws", "amazon web services"],
    "azure": ["azure", "microsoft azure"],
    "gcp": ["gcp", "google cloud", "google cloud platform"],
    "git": ["git", "github", "gitlab", "version control"],
    "pytest": ["pytest", "unit testing", "unit tests"],
    "testing": ["testing", "test automation", "qa", "quality assurance"],
    "ci/cd": ["ci/cd", "cicd", "continuous integration", "continuous delivery"],
    "linux": ["linux", "unix", "bash", "shell scripting"],
    "data structures": ["data structures"],
    "algorithms": ["algorithms", "algorithm design"],
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning", "neural networks"],
    "nlp": ["nlp", "natural language processing"],
    "llm": ["llm", "llms", "large language model", "large language models"],
    "langchain": ["langchain"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "excel": ["excel", "spreadsheets", "google sheets"],
    "tableau": ["tableau"],
    "power bi": ["power bi", "powerbi"],
    "data visualization": ["data visualization", "data visualisation", "visualization", "dashboards"],
    "statistics": ["statistics", "statistical analysis", "statistical"],
    "data analysis": ["data analysis", "data analytics", "analytics"],
    "r": ["r programming", "rstudio"],
    "spark": ["spark", "pyspark"],
    "hadoop": ["hadoop"],
    "airflow": ["airflow"],
    "terraform": ["terraform"],
    "kafka": ["kafka"],
    "html/css": ["html", "css", "html5", "css3"],
    "tailwind": ["tailwind", "tailwind css"],
    "figma": ["figma"],
    "ui/ux": ["ui/ux", "user experience", "user interface", "wireframing", "prototyping"],
    "product management": ["product management", "product owner", "roadmap", "roadmaps"],
    "project management": ["project management", "agile", "scrum", "kanban"],
    "teaching": ["teaching", "lecturer", "instructor", "classroom", "taught"],
    "research": ["research", "researcher", "researching"],
    "publications": ["publications", "publication", "peer-reviewed", "journal", "conference paper"],
    "curriculum": ["curriculum", "syllabus", "course design", "coursework design"],
    "mentoring": ["mentoring", "mentorship", "mentored", "supervised students", "student supervision"],
    "communication": ["communication", "presentation", "presentations", "public speaking"],
    "phd": ["phd", "ph.d", "doctorate", "doctoral"],
    "m.tech": ["m.tech", "mtech", "master of technology"],
}

# Public set retained for callers that only need the canonical vocabulary.
SKILL_TAXONOMY = set(SKILL_ALIASES)

_ALIAS_PATTERNS: List[Tuple[str, re.Pattern]] = []
for _canonical, _aliases in SKILL_ALIASES.items():
    for _alias in _aliases:
        # Boundaries that work for punctuation-heavy aliases (c++, ci/cd, node.js)
        # and prevent "ai" matching "email" or "java" matching "javascript".
        _pattern = re.compile(
            rf"(?<![a-z0-9]){re.escape(_alias.lower())}(?![a-z0-9])",
            re.IGNORECASE,
        )
        _ALIAS_PATTERNS.append((_canonical, _pattern))


def detect_skills(text: Optional[str]) -> List[str]:
    """Returns the canonical skills found in ``text`` (order of the vocabulary)."""
    if not text:
        return []
    lowered = text.lower()
    found: List[str] = []
    for canonical, pattern in _ALIAS_PATTERNS:
        if canonical not in found and pattern.search(lowered):
            found.append(canonical)
    return found


# ---------------------------------------------------------------------------
# Role profiles
# ---------------------------------------------------------------------------
# ``keywords`` are matched against the job title / description to select a
# profile. Order matters: the first profile whose keyword appears wins.
_ROLE_PROFILES: List[Tuple[str, Dict]] = [
    (
        "backend",
        {
            "keywords": ["backend", "back end", "back-end", "server side", "server-side", "api engineer"],
            "required": ["python", "sql", "rest api", "git", "docker"],
            "preferred": [
                "fastapi", "postgresql", "aws", "microservices", "system design",
                "ci/cd", "redis", "kubernetes", "testing",
            ],
        },
    ),
    (
        "frontend",
        {
            "keywords": ["frontend", "front end", "front-end", "ui engineer", "react developer", "web developer"],
            "required": ["javascript", "react", "html/css", "git", "rest api"],
            "preferred": ["typescript", "tailwind", "figma", "ui/ux", "testing", "node.js"],
        },
    ),
    (
        "fullstack",
        {
            "keywords": ["fullstack", "full stack", "full-stack", "mern", "mean stack"],
            "required": ["javascript", "react", "node.js", "sql", "rest api", "git"],
            "preferred": ["typescript", "mongodb", "docker", "aws", "testing"],
        },
    ),
    (
        "data_scientist",
        {
            "keywords": ["data scientist", "machine learning engineer", "ml engineer", "ai engineer", "research scientist"],
            "required": ["python", "sql", "machine learning", "statistics", "pandas", "numpy"],
            "preferred": [
                "deep learning", "nlp", "llm", "spark", "aws", "docker",
                "data visualization", "langchain",
            ],
        },
    ),
    (
        "data_analyst",
        {
            "keywords": ["data analyst", "business analyst", "analytics", "bi analyst", "business intelligence"],
            "required": ["sql", "python", "excel", "data analysis", "data visualization"],
            "preferred": ["tableau", "power bi", "statistics", "pandas", "numpy", "machine learning", "r"],
        },
    ),
    (
        "devops",
        {
            "keywords": ["devops", "site reliability", "sre", "platform engineer", "infrastructure engineer", "cloud engineer"],
            "required": ["linux", "docker", "kubernetes", "ci/cd", "git", "aws"],
            "preferred": ["terraform", "python", "kafka"],
        },
    ),
    (
        "academic",
        {
            "keywords": ["professor", "lecturer", "faculty", "teacher", "academic", "assistant professor"],
            "required": ["teaching", "research", "publications", "curriculum", "mentoring"],
            "preferred": ["phd", "communication", "project management", "machine learning", "python"],
        },
    ),
    (
        "product",
        {
            "keywords": ["product manager", "product management", "product owner", "program manager"],
            "required": ["product management", "data analysis", "communication", "project management"],
            "preferred": ["sql", "figma", "ui/ux", "analytics", "excel"],
        },
    ),
    (
        "design",
        {
            "keywords": ["designer", "ui designer", "ux designer", "graphic designer", "visual designer"],
            "required": ["figma", "ui/ux", "communication"],
            "preferred": ["html/css", "prototyping", "user research"],
        },
    ),
    (
        "software_engineering",
        {
            "keywords": ["software engineer", "software developer", "sde", "programmer", "application developer", "engineer"],
            "required": ["data structures", "algorithms", "python", "sql", "git", "rest api"],
            "preferred": [
                "system design", "docker", "microservices", "ci/cd", "testing",
                "java", "javascript", "kubernetes",
            ],
        },
    ),
]

_GENERIC_PROFILE = {
    "keywords": [],
    "required": ["communication", "project management", "data analysis"],
    "preferred": ["python", "sql", "excel", "git"],
}

# Skill aliases that the generic frontend "prototyping" text should not
# accidentally create; kept as plain strings so profiles stay data-only.
for _name, _profile in _ROLE_PROFILES:
    _profile["preferred"] = [s for s in _profile["preferred"] if s in SKILL_ALIASES]


def _detect_profile(job_text: str) -> Tuple[str, Dict]:
    lowered = (job_text or "").lower()
    for name, profile in _ROLE_PROFILES:
        for keyword in profile["keywords"]:
            if keyword in lowered:
                return name, profile
    return "general", _GENERIC_PROFILE


def _extract_years(text: str) -> float:
    """Best-effort total years of experience from a resume summary."""
    if not text:
        return 0.0
    lowered = text.lower()
    matches = re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|yrs|year)\b", lowered)
    if matches:
        try:
            return max(float(m) for m in matches)
        except ValueError:
            return 0.0
    # Senior titles imply experience even without an explicit number.
    if re.search(r"\b(senior|lead|principal|staff|architect)\b", lowered):
        return 3.0
    return 0.0


def _suggestions(
    role_label: str,
    missing: List[str],
    missing_preferred: List[str],
    matching: List[str],
) -> List[str]:
    """Builds concrete, resume-tailoring guidance from the gap analysis."""
    tips: List[str] = []
    if matching:
        preview = ", ".join(matching[:4])
        tips.append(f"Lead with measurable impact for {preview} in your top two bullet points.")
    if missing:
        preview = ", ".join(missing[:4])
        tips.append(
            f"Add verifiable evidence for the required skill(s): {preview}. "
            "Use project outcomes, not just a keyword list."
        )
    if missing_preferred:
        preview = ", ".join(missing_preferred[:3])
        tips.append(
            f"Bonus keywords that recruiters scan for this role: {preview}. "
            "Add them only where you have real experience."
        )
    tips.append(
        f"Mirror the exact job title \"{role_label}\" in your resume summary so ATS "
        "keyword matching aligns."
    )
    return tips


def _match_category(score: int) -> str:
    if score >= 80:
        return "Strong Match"
    if score >= 60:
        return "Moderate Match"
    return "Potential Skills Gap"


def analyze_job_fit(
    resume_text: str,
    job_title: str,
    company_name: str = "",
    job_description: str = "",
) -> Dict:
    """
    Scores how well ``resume_text`` fits a role.

    The score is a weighted blend of:
      * 52 points for required-skill coverage,
      * 18 points for preferred-skill coverage,
      *  7 points for demonstrated experience (3+ years saturates),
      *  3 points for resume substance (>=600 characters saturates),
      * 18 point baseline so an empty resume is not shown as 0%.
    """
    role_label = (job_title or "this role").strip() or "this role"
    profile_name, profile = _detect_profile(f"{job_title} {job_description}")
    job_text = f"{job_title} {job_description}"

    resume_lower = (resume_text or "").lower()
    resume_skills = set(detect_skills(resume_text))
    job_skills = set(detect_skills(job_text))

    required = list(profile["required"])
    preferred = [s for s in profile["preferred"] if s not in required]

    # If the posting names a concrete skill that is not already in the profile,
    # treat it as an additional preferred requirement. This keeps the score
    # sensitive to the actual job text without inventing hard requirements.
    for skill in sorted(job_skills):
        if skill not in required and skill not in preferred:
            preferred.append(skill)

    matching = [s for s in required if s in resume_skills]
    missing = [s for s in required if s not in resume_skills]
    matching_preferred = [s for s in preferred if s in resume_skills]
    missing_preferred = [s for s in preferred if s not in resume_skills]

    req_ratio = len(matching) / len(required) if required else 1.0
    pref_ratio = len(matching_preferred) / len(preferred) if preferred else 1.0
    exp_factor = min(1.0, _extract_years(resume_lower) / 3.0)
    length_factor = min(1.0, len((resume_text or "").strip()) / 600.0)

    raw_score = (
        18.0
        + 52.0 * req_ratio
        + 18.0 * pref_ratio
        + 7.0 * exp_factor
        + 3.0 * length_factor
    )
    score = max(15, min(97, int(round(raw_score))))

    all_matching = sorted(set(matching + matching_preferred))
    all_missing = sorted(set(missing + missing_preferred))

    summary = (
        f"Candidate profile matches {len(matching)} of {len(required)} required "
        f"skills and {len(matching_preferred)} of {len(preferred)} preferred skills "
        f"for the {role_label} role"
        + (f" at {company_name}" if company_name else "")
        + f" ({profile_name.replace('_', ' ')} profile)."
    )

    tailored_summary = (
        f"{role_label} targeting {company_name or 'the role'} with proven "
        + (", ".join(matching[:6]) if matching else "transferable experience")
        + "."
    )

    return {
        "role_profile": profile_name,
        "match_score": score,
        "match_category": _match_category(score),
        "matching_skills": all_matching,
        "missing_skills": all_missing,
        "required_skills": required,
        "preferred_skills": preferred,
        "summary_analysis": summary,
        "tailored_summary": tailored_summary,
        "tailored_suggestions": _suggestions(
            role_label, missing, missing_preferred, matching
        ),
        "recommended_keywords": all_missing[:10],
    }
