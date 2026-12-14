import random
import re
from urllib.parse import quote_plus
import pandas as pd
import streamlit as st
from src.helper import ask_Groq, extract_text_from_pdf
from src.job_api import (
    DEFAULT_COMPANIES,
    DEFAULT_LOCATIONS,
    fetch_linkedin_jobs,
    fetch_naukri_jobs,
)

st.set_page_config(
    page_title="CareerPulse AI • Resume & Job Matcher",
    page_icon="✨",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 3rem;
            max-width: 1220px;
        }
        span[data-baseweb="tag"] {
            background-color: rgba(99, 102, 241, 0.16) !important;
            color: #c7d2fe !important;
            border: 1px solid rgba(129, 140, 248, 0.38) !important;
            border-radius: 8px !important;
        }
        span[data-baseweb="tag"] span[role="button"] {
            color: #c7d2fe !important;
        }
        span[data-baseweb="tag"] span[role="button"]:hover {
            color: #ffffff !important;
        }
        div[data-baseweb="checkbox"] > div:first-child {
            border-color: #6366f1 !important;
        }
        .hero-box {
            background: linear-gradient(135deg, rgba(99, 102, 241, 0.14) 0%, rgba(14, 165, 233, 0.10) 100%);
            border: 1px solid rgba(99, 102, 241, 0.28);
            border-radius: 16px;
            padding: 1.5rem 1.8rem;
            margin-bottom: 1.4rem;
        }
        .hero-badge {
            display: inline-block;
            background: rgba(99, 102, 241, 0.18);
            color: #818cf8;
            font-size: 0.75rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            margin-bottom: 0.55rem;
        }
        .hero-box h1 {
            font-size: 1.85rem;
            font-weight: 700;
            margin: 0 0 0.35rem 0;
            letter-spacing: -0.02em;
        }
        .hero-box p {
            margin: 0;
            opacity: 0.82;
            font-size: 0.98rem;
        }
        .kpi-card {
            background: rgba(128, 128, 128, 0.06);
            border: 1px solid rgba(128, 128, 128, 0.18);
            border-radius: 14px;
            padding: 0.95rem 1.15rem;
        }
        .kpi-label {
            font-size: 0.78rem;
            opacity: 0.72;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 0.25rem;
        }
        .kpi-value {
            font-size: 1.55rem;
            font-weight: 700;
            line-height: 1.2;
        }
        .pill-row {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            margin-top: 0.45rem;
        }
        .pill {
            font-size: 0.78rem;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            background: rgba(128, 128, 128, 0.12);
            border: 1px solid rgba(128, 128, 128, 0.2);
        }
        .pill-fresher {
            background: rgba(16, 185, 129, 0.14);
            border-color: rgba(16, 185, 129, 0.35);
            color: #10b981;
            font-weight: 600;
        }
        .pill-exp {
            background: rgba(59, 130, 246, 0.14);
            border-color: rgba(59, 130, 246, 0.35);
            color: #60a5fa;
            font-weight: 600;
        }
        .step-card {
            background: rgba(128, 128, 128, 0.05);
            border: 1px solid rgba(128, 128, 128, 0.18);
            border-radius: 14px;
            padding: 1.15rem 1.25rem;
            height: 100%;
        }
        .step-num {
            font-size: 0.78rem;
            font-weight: 700;
            color: #818cf8;
            margin-bottom: 0.3rem;
        }
        .step-title {
            font-size: 1.02rem;
            font-weight: 600;
            margin-bottom: 0.3rem;
        }
        .step-desc {
            font-size: 0.88rem;
            opacity: 0.78;
            margin: 0;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

if "custom_roles_list" not in st.session_state:
    st.session_state["custom_roles_list"] = [
        "AI Engineer",
        "Generative AI Engineer",
        "Data Science Analyst",
    ]
if "custom_role_query" not in st.session_state:
    st.session_state["custom_role_query"] = "AI Engineer"


def _add_custom_roles(raw_text: str) -> None:
    existing_lower = {r.lower() for r in st.session_state["custom_roles_list"]}
    for part in raw_text.split(","):
        cleaned = part.strip()
        if cleaned and cleaned.lower() not in existing_lower:
            st.session_state["custom_roles_list"].append(cleaned)
            existing_lower.add(cleaned.lower())


def _extract_section(text: str, start_header: str, next_headers: list[str]) -> str:
    pattern_start = re.escape(start_header)
    if next_headers:
        stop_group = "|".join(re.escape(h) for h in next_headers)
        match = re.search(
            rf"{pattern_start}\s*(.*?)(?=\s*(?:{stop_group})|\Z)",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        )
    else:
        match = re.search(
            rf"{pattern_start}\s*(.*)\Z",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        )
    return match.group(1).strip() if match else ""


def _iter_candidate_dicts(job: dict) -> list[dict]:
    candidates = [job]
    for nested_key in ("job", "data", "item", "jobPosting", "position", "details"):
        sub = job.get(nested_key)
        if isinstance(sub, dict):
            candidates.append(sub)
    return candidates


def extract_job_title(job: dict) -> str:
    title_keys = (
        "title",
        "positionName",
        "jobTitle",
        "job_title",
        "role",
        "designation",
        "position",
        "headline",
        "name",
    )
    for obj in _iter_candidate_dicts(job):
        for key in title_keys:
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return "Role Title Unavailable"


def extract_company(job: dict) -> str:
    company_keys = (
        "companyName",
        "company_name",
        "company",
        "hiringOrganization",
        "employerName",
        "orgName",
        "organizationName",
        "author",
    )
    for obj in _iter_candidate_dicts(job):
        for key in company_keys:
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, dict):
                for sub_k in ("name", "title", "companyName"):
                    if isinstance(val.get(sub_k), str) and val[sub_k].strip():
                        return val[sub_k].strip()
    return job.get("_searched_company") or "Company Unavailable"


def extract_location(job: dict) -> str:
    loc_keys = (
        "location",
        "jobLocation",
        "job_location",
        "formattedLocation",
        "city",
        "place",
    )
    for obj in _iter_candidate_dicts(job):
        for key in loc_keys:
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, dict):
                for sub_k in ("name", "city", "formatted"):
                    if isinstance(val.get(sub_k), str) and val[sub_k].strip():
                        return val[sub_k].strip()
            if isinstance(val, list) and val:
                joined = ", ".join(str(x).strip() for x in val if x and str(x).strip())
                if joined:
                    return joined
    return job.get("_searched_location") or "Location Unavailable"


def extract_experience_text(job: dict) -> str:
    for obj in _iter_candidate_dicts(job):
        for key in (
            "experience",
            "expText",
            "experienceLevel",
            "seniorityLevel",
            "requiredExperience",
        ):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
        min_exp = obj.get("minExp")
        max_exp = obj.get("maxExp")
        if min_exp is not None and max_exp is not None:
            return f"{min_exp}-{max_exp} Yrs"
        if min_exp is not None:
            return f"{min_exp}+ Yrs"
    return ""


def extract_posted_date(job: dict) -> str:
    for obj in _iter_candidate_dicts(job):
        for key in (
            "postedAt",
            "postedTime",
            "createdAt",
            "footerPlaceholderLabel",
            "relativeTime",
            "datePosted",
        ):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    return ""


def extract_job_url(job: dict, platform: str) -> str:
    for obj in _iter_candidate_dicts(job):
        for key in (
            "jdURL",
            "jdUrl",
            "jobUrl",
            "job_url",
            "url",
            "link",
            "applyUrl",
            "applyLink",
            "staticUrl",
            "redirectUrl",
        ):
            val = obj.get(key)
            if isinstance(val, str) and val.strip():
                clean_url = val.strip()
                if clean_url.startswith("/"):
                    base = (
                        "https://www.naukri.com"
                        if platform == "Naukri"
                        else "https://www.linkedin.com"
                    )
                    return f"{base}{clean_url}"
                if clean_url.startswith("http"):
                    return clean_url

    title = extract_job_title(job)
    company = extract_company(job)
    query = quote_plus(f"{title} {company}".strip())
    if platform == "Naukri":
        slug = "-".join(title.lower().split())
        return f"https://www.naukri.com/{slug}-jobs?k={query}"
    return f"https://www.linkedin.com/jobs/search/?keywords={query}"


def is_fresher_job(job: dict) -> bool:
    title = extract_job_title(job).lower()
    exp_text = extract_experience_text(job).lower()
    combined = f"{title} {exp_text}"

    min_exp = job.get("minExp")
    if min_exp is not None:
        try:
            if int(float(min_exp)) == 0:
                return True
        except (ValueError, TypeError):
            pass

    senior_markers = (
        "senior",
        "sr.",
        "sr ",
        "lead",
        "principal",
        "staff",
        "manager",
        "director",
        "head",
        "architect",
    )
    if any(m in title for m in senior_markers):
        return False

    fresher_keywords = (
        "fresher",
        "entry level",
        "entry-level",
        "intern",
        "internship",
        "trainee",
        "graduate",
        "junior",
        "jr.",
        "jr ",
        "associate",
        "apprentice",
    )
    if any(kw in combined for kw in fresher_keywords):
        return True

    if re.search(r"\b0\s*[-–to]+\s*[12]\s*(?:yr|yrs|year|years)?\b", combined):
        return True
    if re.search(r"\b0\s*(?:yr|yrs|year|years)\b", exp_text):
        return True

    return False


def render_job_cards(jobs: list[dict], platform: str) -> None:
    for job in jobs:
        title = extract_job_title(job)
        company = extract_company(job)
        loc = extract_location(job)
        exp = extract_experience_text(job)
        posted = extract_posted_date(job)
        url = extract_job_url(job, platform)
        fresher = is_fresher_job(job)

        level_badge = (
            '<span class="pill pill-fresher">Entry-Level / Fresher</span>'
            if fresher
            else '<span class="pill pill-exp">Experienced</span>'
        )
        pills_html = [
            level_badge,
            f'<span class="pill">🏢 {company}</span>',
            f'<span class="pill">📍 {loc}</span>',
        ]
        if exp:
            pills_html.append(f'<span class="pill">💼 {exp}</span>')
        if posted:
            pills_html.append(f'<span class="pill">🕒 {posted}</span>')

        with st.container(border=True):
            col_info, col_btn = st.columns([4.5, 1.1], vertical_alignment="center")
            with col_info:
                st.markdown(f"#### {title}")
                st.markdown(
                    f'<div class="pill-row">{"".join(pills_html)}</div>',
                    unsafe_allow_html=True,
                )
            with col_btn:
                st.link_button("Apply / View ↗", url, use_container_width=True)


def render_level_split_view(jobs: list[dict], platform: str) -> None:
    fresher_jobs = [j for j in jobs if is_fresher_job(j)]
    experienced_jobs = [j for j in jobs if not is_fresher_job(j)]

    fresh_tab, exp_tab = st.tabs(
        [
            f"🌱 Fresher / Entry-Level ({len(fresher_jobs)})",
            f"🚀 Experienced ({len(experienced_jobs)})",
        ]
    )

    with fresh_tab:
        if fresher_jobs:
            render_job_cards(fresher_jobs, platform)
        else:
            st.info(
                f"No Fresher / Entry-Level {platform} roles match these filters. "
                "Try widening 'Posted within' to Last 30 Days or selecting more locations."
            )

    with exp_tab:
        if experienced_jobs:
            render_job_cards(experienced_jobs, platform)
        else:
            st.info(
                f"No Experienced {platform} roles match these filters. "
                "Try widening 'Posted within' to Last 30 Days or clearing the company filter."
            )


default_loc_selection = list(DEFAULT_LOCATIONS)

with st.sidebar:
    st.markdown("### ✨ CareerPulse AI")
    st.caption("Smart Resume Intelligence & Live Job Discovery")
    st.divider()

    if st.session_state.get("resume_text"):
        st.success("Resume Active")
        words = len((st.session_state.get("resume_text") or "").split())
        st.caption(f"Parsed **{words:,} words** from your PDF.")

        if st.button("🔄 Upload New / Reset", use_container_width=True):
            for k in [
                "current_file_key",
                "resume_text",
                "summary",
                "gaps",
                "roadmap",
                "suggested_keywords",
                "linkedin_jobs",
                "naukri_jobs",
                "li_status",
                "nk_status",
                "tailored_pitch",
                "last_used_locations",
            ]:
                st.session_state.pop(k, None)
            st.rerun()
    else:
        st.info("Upload your PDF resume on the right or search custom roles directly.")

    st.divider()
    st.markdown("#### 🎯 Custom Roles (Multiple)")
    new_role_input = st.text_input(
        "Add role(s) (comma-separated)",
        placeholder="e.g., AI Developer, Prompt Engineer, ML Ops",
        key="sb_add_roles_input",
    )
    r_btn1, r_btn2 = st.columns(2)
    with r_btn1:
        if st.button("+ Add Roles", use_container_width=True):
            _add_custom_roles(new_role_input)
            st.rerun()
    with r_btn2:
        if st.button("Clear List", use_container_width=True):
            st.session_state["custom_roles_list"] = []
            st.rerun()

    for idx, role_item in enumerate(st.session_state["custom_roles_list"]):
        c_role, c_del = st.columns([4.2, 1], vertical_alignment="center")
        with c_role:
            is_active = st.session_state.get("custom_role_query") == role_item
            label = f"▶ {role_item}" if is_active else role_item
            if st.button(label, key=f"custom_role_btn_{idx}", use_container_width=True):
                st.session_state["custom_role_query"] = role_item
                st.rerun()
        with c_del:
            if st.button("✕", key=f"del_role_btn_{idx}", use_container_width=True):
                st.session_state["custom_roles_list"].pop(idx)
                st.rerun()

    st.divider()
    st.markdown("#### 📊 Session Overview")
    li_total = len(st.session_state.get("linkedin_jobs") or [])
    nk_total = len(st.session_state.get("naukri_jobs") or [])
    st.write(f"**Active Query:** `{st.session_state.get('custom_role_query', 'AI Engineer')}`")
    st.write(f"**Saved Roles:** {len(st.session_state['custom_roles_list'])}")
    st.write(f"**LinkedIn Matches:** {li_total}")
    st.write(f"**Naukri Matches:** {nk_total}")


st.markdown(
    """
    <div class="hero-box">
        <div class="hero-badge">AI Career Copilot</div>
        <h1>Resume Analyzer & Live Job Recommender</h1>
        <p>Audit your resume, uncover skill gaps, and discover fresh openings across LinkedIn and Naukri in one place.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

uploaded_file = st.file_uploader(
    "Upload your Resume (PDF)",
    type=["pdf"],
    help="We extract your skills and experience locally to generate insights and matching job queries.",
)

if uploaded_file is None:
    st.markdown("### How It Works")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            """
            <div class="step-card">
                <div class="step-num">STEP 01</div>
                <div class="step-title">📄 Resume Audit & Gaps</div>
                <p class="step-desc">Get an instant executive summary, missing high-value skills, and a 30-60-90 day roadmap.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            """
            <div class="step-card">
                <div class="step-num">STEP 02</div>
                <div class="step-title">🔍 Live LinkedIn & Naukri Search</div>
                <p class="step-desc">Filter fresh openings by city, remote preference, target companies, and experience level.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            """
            <div class="step-card">
                <div class="step-num">STEP 03</div>
                <div class="step-title">✉️ Tailored Pitch & Export</div>
                <p class="step-desc">Generate role-specific resume bullets, recruiter outreach messages, and CSV/Markdown exports.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

else:
    file_key = f"{uploaded_file.name}_{uploaded_file.size}"

    if st.session_state.get("current_file_key") != file_key:
        with st.spinner("Analyzing your resume with AI..."):
            resume_text = extract_text_from_pdf(uploaded_file)

            combined_prompt = f"""Analyze this resume and return four clearly labeled sections using exact headers:

### SUMMARY
Concise bullet points of core skills, education, projects, and experience.

### SKILL_GAPS
High-impact missing skills, tools, certifications, or experience areas to strengthen candidacy.

### ROADMAP
Practical 30-60-90 day career roadmap with key projects/certifications.

### ROLES
Up to 3 common job titles separated by commas only (no bullets or extra text).

Resume:
{resume_text[:12000]}
"""
            raw_analysis = ask_Groq(combined_prompt, max_tokens=1400) or ""

            summary = _extract_section(
                raw_analysis, "### SUMMARY", ["### SKILL_GAPS", "### ROADMAP", "### ROLES"]
            )
            gaps = _extract_section(
                raw_analysis, "### SKILL_GAPS", ["### ROADMAP", "### ROLES"]
            )
            roadmap = _extract_section(
                raw_analysis, "### ROADMAP", ["### ROLES"]
            )
            suggested_keywords = _extract_section(
                raw_analysis, "### ROLES", []
            ).replace("\n", "").strip()

            if not summary:
                summary = (
                    ask_Groq(
                        f"Provide a clear, structured summary of this resume highlighting core skills, education, and experience using concise bullet points:\n\n{resume_text[:10000]}",
                        max_tokens=500,
                    )
                    or "Could not generate resume summary. Please try again."
                )
            if not gaps:
                gaps = (
                    ask_Groq(
                        f"Analyze this resume and list high-impact missing skills, tools, certifications, or experience areas that would strengthen candidacy:\n\n{resume_text[:10000]}",
                        max_tokens=450,
                    )
                    or "Could not generate skill gaps. Please try again."
                )
            if not roadmap:
                roadmap = (
                    ask_Groq(
                        f"Create a practical, phased career roadmap (30-60-90 days + key certifications/projects) based on this resume:\n\n{resume_text[:10000]}",
                        max_tokens=450,
                    )
                    or "Could not generate roadmap. Please try again."
                )
            if not suggested_keywords:
                suggested_keywords = (
                    ask_Groq(
                        f"Based on this resume summary, return up to 3 common job titles separated by commas only. No extra text.\n\n{summary[:3000]}",
                        max_tokens=60,
                    )
                    or "AI Engineer, Generative AI Engineer, Data Science Analyst"
                ).replace("\n", "").strip()

        st.session_state["current_file_key"] = file_key
        st.session_state["resume_text"] = resume_text
        st.session_state["summary"] = summary
        st.session_state["gaps"] = gaps
        st.session_state["roadmap"] = roadmap
        st.session_state["suggested_keywords"] = suggested_keywords
        if suggested_keywords:
            first_role = suggested_keywords.split(",")[0].strip()
            st.session_state["custom_role_query"] = first_role
            _add_custom_roles(suggested_keywords)
        for k in ["linkedin_jobs", "naukri_jobs", "li_status", "nk_status", "tailored_pitch"]:
            st.session_state.pop(k, None)

    li_count = len(st.session_state.get("linkedin_jobs") or [])
    nk_count = len(st.session_state.get("naukri_jobs") or [])
    word_count = len((st.session_state.get("resume_text") or "").split())
    role_list = [
        x.strip() for x in st.session_state.get("suggested_keywords", "").split(",") if x.strip()
    ]

    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Resume Length</div><div class="kpi-value">{word_count:,} words</div></div>',
        unsafe_allow_html=True,
    )
    k2.markdown(
        f'<div class="kpi-card"><div class="kpi-label">AI Role Matches</div><div class="kpi-value">{len(role_list)} titles</div></div>',
        unsafe_allow_html=True,
    )
    k3.markdown(
        f'<div class="kpi-card"><div class="kpi-label">LinkedIn Jobs</div><div class="kpi-value">{li_count}</div></div>',
        unsafe_allow_html=True,
    )
    k4.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Naukri Jobs</div><div class="kpi-value">{nk_count}</div></div>',
        unsafe_allow_html=True,
    )

    st.write("")

    main_tab1, main_tab2, main_tab3 = st.tabs(
        ["📄 Resume & Roadmap", "🔍 Job Search", "✉️ Pitch & Export"]
    )

    with main_tab1:
        c_left, c_right = st.columns(2)
        with c_left:
            with st.container(border=True):
                st.subheader("📌 Resume Summary")
                st.markdown(st.session_state["summary"])
        with c_right:
            with st.container(border=True):
                st.subheader("🎯 High-Impact Skill Gaps")
                st.markdown(st.session_state["gaps"])

        with st.container(border=True):
            st.subheader("🗺️ 30-60-90 Day Career Roadmap")
            st.markdown(st.session_state["roadmap"])

    with main_tab2:
        with st.container(border=True):
            q_col1, q_col2 = st.columns([3.6, 1], vertical_alignment="bottom")
            with q_col1:
                role_query = st.text_input(
                    "Job Title or Keyword (Custom)",
                    value=st.session_state.get("custom_role_query", "AI Engineer"),
                    placeholder="Type any custom role or keyword, e.g., AI Engineer, GenAI, Python Developer",
                )
            with q_col2:
                search_clicked = st.button("Find Jobs 🚀", type="primary", use_container_width=True)

            m_col1, m_col2 = st.columns([3.6, 1], vertical_alignment="bottom")
            with m_col1:
                available_role_choices = list(
                    dict.fromkeys(
                        st.session_state["custom_roles_list"]
                        + ([role_query.strip()] if role_query and role_query.strip() else [])
                    )
                )
                selected_multi_roles = st.multiselect(
                    "Search Multiple Custom Roles (Optional)",
                    options=available_role_choices,
                    default=[],
                    placeholder="Select 1 or more roles to search together, or leave empty to use the keyword above",
                )
            with m_col2:
                if st.button("Save to Custom Roles", use_container_width=True):
                    if role_query and role_query.strip():
                        _add_custom_roles(role_query.strip())
                        st.toast(f"Saved '{role_query.strip()}' to custom roles.")
                        st.rerun()

            if role_list:
                st.caption("AI-suggested roles from your resume (click to apply):")
                chip_cols = st.columns(len(role_list))
                for idx, suggested_title in enumerate(role_list):
                    with chip_cols[idx]:
                        if st.button(
                            f"✨ {suggested_title}", key=f"chip_{idx}", use_container_width=True
                        ):
                            st.session_state["custom_role_query"] = suggested_title
                            st.rerun()

        with st.expander("⚙️ Search Filters & Preferences", expanded=True):
            ctrl_col1, ctrl_col2 = st.columns(2)
            with ctrl_col1:
                selected_locations = st.multiselect(
                    "Target Locations (Optional)",
                    options=DEFAULT_LOCATIONS,
                    default=default_loc_selection,
                    placeholder="Leave empty to pick random locations",
                )
                include_remote = st.checkbox("Include Remote roles", value=True)

            with ctrl_col2:
                selected_companies = st.multiselect(
                    "Target Companies (Optional)",
                    options=DEFAULT_COMPANIES,
                    default=[],
                    placeholder="Leave empty to search all companies",
                )
                strict_company_match = st.checkbox(
                    "Show only selected companies",
                    value=True,
                    help="Filters out unrelated companies when target companies are chosen.",
                )

            opt_col1, opt_col2 = st.columns(2)
            with opt_col1:
                freshness_options = {
                    "Last 24 Hours": 1,
                    "Last 7 Days (Latest)": 7,
                    "Last 30 Days": 30,
                    "All Time": 0,
                }
                freshness_choice = st.selectbox(
                    "Posted within",
                    options=list(freshness_options.keys()),
                    index=1,
                )
                freshness_days = freshness_options[freshness_choice]

            with opt_col2:
                rows_per_source = st.slider(
                    "Results per search",
                    min_value=20,
                    max_value=80,
                    value=50,
                    step=10,
                )

        combined_locations: list[str] = []
        for loc in selected_locations:
            if loc and loc.lower() not in {x.lower() for x in combined_locations}:
                combined_locations.append(loc)

        random_loc_mode = False
        if not combined_locations and DEFAULT_LOCATIONS:
            random_loc_mode = True
            pool = list(DEFAULT_LOCATIONS)
            sample_size = random.randint(1, len(pool))
            combined_locations = random.sample(pool, k=sample_size)

        combined_companies: list[str] = []
        for comp in selected_companies:
            if comp and comp.lower() not in {x.lower() for x in combined_companies}:
                combined_companies.append(comp)

        if search_clicked:
            clean_query = (role_query or "").strip() or "AI Engineer"
            st.session_state["custom_role_query"] = clean_query
            st.session_state["last_used_locations"] = list(combined_locations)
            roles_to_run = selected_multi_roles if selected_multi_roles else [clean_query]

            agg_li: list[dict] = []
            agg_nk: list[dict] = []
            li_errs: list[str] = []
            nk_errs: list[str] = []

            loc_label = ", ".join(combined_locations) if combined_locations else "all locations"
            with st.spinner(
                f"Fetching live listings for {', '.join(roles_to_run)} ({loc_label})..."
            ):
                for r_term in roles_to_run:
                    li_part, li_err = fetch_linkedin_jobs(
                        r_term,
                        location=combined_locations,
                        rows=rows_per_source,
                        include_remote=include_remote,
                        companies=combined_companies,
                        freshness_days=freshness_days,
                    )
                    nk_part, nk_err = fetch_naukri_jobs(
                        r_term,
                        location=combined_locations,
                        rows=rows_per_source,
                        include_remote=include_remote,
                        companies=combined_companies,
                        freshness_days=freshness_days,
                    )
                    agg_li.extend(li_part)
                    agg_nk.extend(nk_part)
                    if li_err:
                        li_errs.append(f"[{r_term}] {li_err}")
                    if nk_err:
                        nk_errs.append(f"[{r_term}] {nk_err}")

                st.session_state["linkedin_jobs"] = agg_li
                st.session_state["naukri_jobs"] = agg_nk
                st.session_state["li_status"] = (
                    " | ".join(li_errs) if (li_errs and not agg_li) else None
                )
                st.session_state["nk_status"] = (
                    " | ".join(nk_errs) if (nk_errs and not agg_nk) else None
                )
                st.rerun()

        if random_loc_mode and combined_locations:
            st.caption(
                f"No location selected — randomly searched: **{', '.join(combined_locations)}**"
            )

        if st.session_state.get("li_status"):
            st.warning(st.session_state["li_status"])
        if st.session_state.get("nk_status"):
            st.warning(st.session_state["nk_status"])

        if "linkedin_jobs" in st.session_state or "naukri_jobs" in st.session_state:
            l_jobs = st.session_state.get("linkedin_jobs") or []
            n_jobs = st.session_state.get("naukri_jobs") or []
            region_choices = (
                st.session_state.get("last_used_locations")
                or combined_locations
                or list(DEFAULT_LOCATIONS)
            )

            with st.container(border=True):
                st.caption("Refine fetched results:")
                f1, f2, f3, f4 = st.columns([2.2, 1.2, 1.2, 0.9], vertical_alignment="bottom")
                with f1:
                    text_filter = st.text_input(
                        "Keyword in title/company", value="", placeholder="e.g., Python, RAG"
                    )
                with f2:
                    region_filter = st.selectbox("Region", options=["All"] + region_choices, index=0)
                with f3:
                    company_filter = st.selectbox(
                        "Company",
                        options=["All"] + (combined_companies or DEFAULT_COMPANIES),
                        index=0,
                    )
                with f4:
                    remote_only = st.checkbox("Remote only", value=False)

            def matches_filters(job: dict) -> bool:
                title = extract_job_title(job)
                company = extract_company(job)
                loc = extract_location(job)
                searched_loc = str(job.get("_searched_location") or "")
                haystack = f"{title} {company} {loc} {searched_loc}".lower()

                if combined_companies and strict_company_match and company_filter == "All":
                    if not any(c.lower() in company.lower() for c in combined_companies):
                        return False

                if company_filter != "All" and company_filter.lower() not in company.lower():
                    return False

                if remote_only and "remote" not in haystack and not job.get("isRemote"):
                    return False

                if region_filter != "All":
                    reg_lower = region_filter.lower()
                    if reg_lower == "remote":
                        if "remote" not in haystack and not job.get("isRemote"):
                            return False
                    elif reg_lower not in haystack:
                        return False

                if text_filter.strip():
                    return text_filter.lower() in f"{title} {company}".lower()
                return True

            platform_tab1, platform_tab2 = st.tabs(
                [f"💼 LinkedIn ({len(l_jobs)})", f"🇮🇳 Naukri ({len(n_jobs)})"]
            )
            with platform_tab1:
                render_level_split_view([j for j in l_jobs if matches_filters(j)], "LinkedIn")
            with platform_tab2:
                render_level_split_view([j for j in n_jobs if matches_filters(j)], "Naukri")

    with main_tab3:
        with st.container(border=True):
            st.subheader("✍️ Tailored Resume Bullets & Recruiter Outreach")
            p_col1, p_col2 = st.columns([3.5, 1], vertical_alignment="bottom")
            with p_col1:
                target_role = st.text_input(
                    "Target role or company",
                    placeholder="e.g., AI Engineer at Optum / GenAI Role at HCL",
                )
            with p_col2:
                gen_pitch = st.button("Generate Pitch ✨", type="primary", use_container_width=True)

            if gen_pitch:
                with st.spinner("Crafting tailored bullets and outreach message..."):
                    pitch = ask_Groq(
                        f"Target Role/Company: {target_role or 'General AI/Software Role'}\n"
                        f"Resume Summary:\n{st.session_state['summary']}\n\n"
                        f"Provide:\n1) 3 concise, impact-focused resume bullet points.\n"
                        f"2) A short, polite outreach message to a recruiter or hiring manager.",
                        max_tokens=450,
                    )
                    st.session_state["tailored_pitch"] = pitch

            if st.session_state.get("tailored_pitch"):
                st.divider()
                st.markdown(st.session_state["tailored_pitch"])
                st.download_button(
                    "Download Pitch (.txt)",
                    data=st.session_state["tailored_pitch"],
                    file_name="tailored_pitch.txt",
                    mime="text/plain",
                )

        with st.container(border=True):
            st.subheader("📥 Export Reports & Job Lists")
            ex_col1, ex_col2 = st.columns(2)

            report_md = (
                f"# AI Resume Analysis Report\n\n"
                f"## Summary\n{st.session_state['summary']}\n\n"
                f"## Skill Gaps\n{st.session_state['gaps']}\n\n"
                f"## Roadmap\n{st.session_state['roadmap']}\n"
            )
            with ex_col1:
                st.download_button(
                    "📄 Download Resume Analysis (.md)",
                    data=report_md,
                    file_name="resume_analysis_report.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            export_rows = []
            for source_name, raw_list in [
                ("LinkedIn", st.session_state.get("linkedin_jobs") or []),
                ("Naukri", st.session_state.get("naukri_jobs") or []),
            ]:
                for j in raw_list:
                    export_rows.append(
                        {
                            "source": source_name,
                            "level": "Fresher / Entry-Level" if is_fresher_job(j) else "Experienced",
                            "title": extract_job_title(j),
                            "company": extract_company(j),
                            "location": extract_location(j),
                            "experience": extract_experience_text(j),
                            "posted": extract_posted_date(j),
                            "url": extract_job_url(j, source_name),
                        }
                    )

            with ex_col2:
                if export_rows:
                    df = pd.DataFrame(export_rows)
                    st.download_button(
                        "📊 Download Matched Jobs (.csv)",
                        data=df.to_csv(index=False),
                        file_name="matched_jobs.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )
                else:
                    st.button(
                        "📊 Run a Job Search to Export CSV",
                        disabled=True,
                        use_container_width=True,
                    )