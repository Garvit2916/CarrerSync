"""Tests for the deterministic, explainable resume/job-fit scorer."""

from app.opportunities.job_fit import analyze_job_fit, detect_skills

BACKEND_RESUME = (
    "Senior Software Engineer with 5 years of experience. "
    "Python, FastAPI, PostgreSQL, SQL, Docker, Kubernetes, AWS, Redis, "
    "REST APIs, microservices, system design, CI/CD, Git, pytest. "
    "B.Tech in Computer Science. Built and operated high-traffic backend services."
)

TEACHING_RESUME = (
    "Assistant Professor with 6 years of teaching and research experience. "
    "Curriculum design, syllabus development, mentoring students, publications, "
    "peer-reviewed journal articles, classroom instruction, Python and statistics."
)


def test_detect_skills_uses_word_boundaries():
    # "ai" must not fire inside "email"/"said", "java" must not fire on "javascript".
    assert "ai" not in detect_skills("Please reply to this email as I said")
    skills = detect_skills("We use JavaScript and TypeScript, not Java.")
    assert "javascript" in skills
    assert "typescript" in skills
    assert "java" in skills


def test_backend_role_scores_higher_than_academic_role_for_engineer():
    backend = analyze_job_fit(BACKEND_RESUME, "Senior Python Backend Engineer", "TCS")
    academic = analyze_job_fit(BACKEND_RESUME, "Assistant Professor", "UPES")

    assert backend["role_profile"] == "backend"
    assert academic["role_profile"] == "academic"
    assert backend["match_score"] >= 80
    assert academic["match_score"] < backend["match_score"]
    assert "teaching" in academic["missing_skills"]


def test_academic_role_rewards_teaching_profile():
    academic = analyze_job_fit(TEACHING_RESUME, "Assistant Professor", "UPES")
    backend = analyze_job_fit(TEACHING_RESUME, "Senior Python Backend Engineer", "TCS")

    assert academic["match_score"] > backend["match_score"]
    assert {"teaching", "research", "publications"}.issubset(
        set(academic["matching_skills"])
    )


def test_scores_are_not_a_uniform_high_value():
    """The old scorer gave almost every application ~95%; profiles must differ."""
    roles = [
        ("Senior Python Backend Engineer", "TCS"),
        ("Data Analyst", "Infosys"),
        ("Frontend Engineer", "Amazon"),
        ("Machine Learning Engineer", "Microsoft"),
        ("Product Manager", "Flipkart"),
        ("Assistant Professor", "UPES"),
    ]
    scores = {
        title: analyze_job_fit(BACKEND_RESUME, title, company)["match_score"]
        for title, company in roles
    }
    assert len(set(scores.values())) >= 4
    assert min(scores.values()) < 65
    assert max(scores.values()) >= 85


def test_result_is_actionable_and_bounded():
    result = analyze_job_fit(BACKEND_RESUME, "Backend Engineer", "Wipro")

    assert 0 <= result["match_score"] <= 100
    assert result["match_category"] in {
        "Strong Match",
        "Moderate Match",
        "Potential Skills Gap",
    }
    assert result["required_skills"]
    assert result["tailored_suggestions"]
    assert result["tailored_summary"]
    assert result["recommended_keywords"] == result["missing_skills"][:10]
