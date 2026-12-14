import os
from urllib.parse import quote_plus
from apify_client import ApifyClient
from dotenv import load_dotenv

load_dotenv()

APIFY_TOKEN = (os.getenv("APIFY_API_TOKEN") or "").strip()
apify_client = ApifyClient(token=APIFY_TOKEN) if APIFY_TOKEN else None

LINKEDIN_ACTOR_ID = "hKByXkMQaC5Qt9UMN"
NAUKRI_ACTOR_ID = "alpcnRV9YI9lYVPWk"

DEFAULT_LOCATIONS = [
    "India",
    "Remote",
    "Bengaluru (Karnataka)",
    "Hyderabad (Telangana)",
    "Pune (Maharashtra)",
    "Gurugram (Haryana / Delhi NCR)",
    "Noida (Uttar Pradesh / Delhi NCR)",
    "Mumbai (Maharashtra)",
    "Chennai (Tamil Nadu)",
    "Kolkata (West Bengal)",
    "Jaipur (Rajasthan)",
    "Kochi (Kerala)",
    "Thiruvananthapuram (Kerala)",
    "Coimbatore (Tamil Nadu)",
    "Indore (Madhya Pradesh)",
    "Bhubaneswar (Odisha)",
    "Chandigarh / Mohali (Punjab / Chandigarh)",
    "Ahmedabad / GIFT City (Gujarat)",
    "Visakhapatnam (Andhra Pradesh)",
    "Nagpur (Maharashtra)",
    "Lucknow (Uttar Pradesh)",
    "United States (San Francisco Bay Area, Seattle, New York, Austin, Boston)",
    "United Kingdom (London, Cambridge, Manchester)",
    "Germany (Berlin, Munich, Frankfurt)",
    "Singapore",
    "United Arab Emirates (Dubai, Abu Dhabi)",
    "Canada (Toronto, Vancouver, Montreal)",
    "Netherlands (Amsterdam, Eindhoven)",
    "Ireland (Dublin)",
    "Australia (Sydney, Melbourne)",
    "France (Paris)",
    "Switzerland (Zurich)",
    "Japan (Tokyo)",
]

DEFAULT_COMPANIES = [
    "Optum",
    "HCL",
    "Google",
    "Deloitte",
    "American Express",
    "SAP",
    "OpenAI",
    "Anthropic",
    "Microsoft",
    "NVIDIA",
    "Meta",
    "Amazon",
    "Apple",
    "Adobe",
    "Salesforce",
    "Oracle",
    "IBM",
    "ServiceNow",
    "Databricks",
    "Snowflake",
    "Palantir",
    "C3.ai",
    "Scale AI",
    "Hugging Face",
    "Mistral AI",
    "Cohere",
    "Perplexity",
    "Cognition",
    "Cursor (Anysphere)",
    "Runway",
    "ElevenLabs",
    "Midjourney",
    "Stability AI",
    "Together AI",
    "Fireworks AI",
    "Groq",
    "Cerebras",
    "SambaNova Systems",
    "Glean",
    "Writer",
    "Jasper",
    "Synthesia",
    "Harvey",
    "Sierra",
    "LangChain",
    "Pinecone",
    "Weaviate",
    "Qdrant",
    "Weights & Biases",
    "Sarvam AI",
    "Krutrim",
    "Yellow.ai",
    "Uniphore",
    "Haptik",
    "Gnani.ai",
    "Qure.ai",
    "Cropin",
    "Arya.ai",
    "Mad Street Den",
    "Observe.AI",
    "Gupshup",
    "Kore.ai",
    "Leena AI",
    "Niramai",
    "SigTuple",
    "Locus.sh",
    "Wysa",
    "Neysa",
    "Soket AI Labs",
    "Tata Consultancy Services (TCS)",
    "Infosys",
    "Wipro",
    "HCLTech",
    "Tech Mahindra",
    "Persistent Systems",
    "Coforge",
    "LTIMindtree",
    "Hexaware Technologies",
    "Tata Elxsi",
    "Mphasis",
    "Zensar Technologies",
    "Cyient",
    "KPIT Technologies",
    "Birlasoft",
    "Sonata Software",
    "Happiest Minds Technologies",
    "Firstsource",
    "Genpact",
    "EXL Service",
    "Mu Sigma",
    "Fractal Analytics",
    "Tiger Analytics",
    "Tredence",
    "LatentView Analytics",
    "Course5 Intelligence",
    "TheMathCompany",
    "Accenture",
    "Cognizant",
    "Capgemini",
    "Ernst & Young (EY)",
    "PwC",
    "KPMG",
    "UST",
]


def _field(obj, key: str, default=None):
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _run_actor(actor_id: str, run_input: dict, platform_name: str) -> tuple[list[dict], str | None]:
    if not APIFY_TOKEN or not apify_client:
        return [], f"{platform_name}: APIFY_API_TOKEN is missing in .env."

    try:
        started = apify_client.actor(actor_id).start(run_input=run_input)
        run_id = _field(started, "id")
        if not run_id:
            return [], f"{platform_name}: Could not start actor ({actor_id})."

        run_client = apify_client.run(run_id)
        run_client.wait_for_finish()
        run_info = run_client.get()

        status = _field(run_info, "status") or _field(started, "status") or "UNKNOWN"
        dataset_id = (
            _field(run_info, "defaultDatasetId")
            or _field(run_info, "default_dataset_id")
            or _field(started, "defaultDatasetId")
            or _field(started, "default_dataset_id")
        )

        items = (
            list(apify_client.dataset(dataset_id).iterate_items())
            if dataset_id
            else list(run_client.dataset().iterate_items())
        )

        if not items:
            return [], f"{platform_name}: Run status is '{status}', but 0 jobs were returned."
        return items, None
    except Exception as exc:
        return [], f"{platform_name} error ({actor_id}): {exc}"


def _dedupe_jobs(jobs: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for job in jobs:
        url_val = str(
            job.get("link")
            or job.get("url")
            or job.get("jobUrl")
            or job.get("jdURL")
            or ""
        ).strip()
        fallback_key = (
            f"{job.get('title') or job.get('positionName') or ''}|"
            f"{job.get('companyName') or job.get('company') or ''}|"
            f"{job.get('location') or ''}"
        ).lower()
        key = url_val or fallback_key
        if key and key not in seen:
            seen.add(key)
            unique.append(job)
    return unique


def _parse_list(items_input: str | list[str] | None, fallback: list[str] | None = None) -> list[str]:
    if isinstance(items_input, list):
        raw = [str(p).strip() for p in items_input if str(p).strip()]
    else:
        raw = [p.strip() for p in (items_input or "").split(",") if p.strip()]

    result: list[str] = []
    for item in raw:
        if item.lower() not in {x.lower() for x in result}:
            result.append(item)
    return result if result else list(fallback or [])


def _parse_locations(location: str | list[str], include_remote: bool = True) -> list[str]:
    parts = _parse_list(location, fallback=["India"])
    if include_remote and not any(p.lower() == "remote" for p in parts):
        parts.append("Remote")
    elif not include_remote:
        parts = [p for p in parts if p.lower() != "remote"] or ["India"]
    return parts


def _build_queries(search_query: str, companies: str | list[str] | None = None) -> list[tuple[str, str]]:
    base_q = (search_query or "").strip() or "AI Engineer"
    clean_companies = _parse_list(companies, fallback=[])
    if not clean_companies:
        return [("", base_q)]
    return [(comp, f"{base_q} {comp}".strip()) for comp in clean_companies]


def _linkedin_time_suffix(freshness_days: int) -> str:
    mapping = {
        1: "&f_TPR=r86400&sortBy=DD",
        7: "&f_TPR=r604800&sortBy=DD",
        30: "&f_TPR=r2592000&sortBy=DD",
    }
    return mapping.get(freshness_days, "&sortBy=DD")


def _naukri_freshness_value(freshness_days: int) -> str:
    return str(freshness_days) if freshness_days in (1, 3, 7, 15, 30) else "all"


def _tag_metadata(items: list[dict], loc_label: str, company_label: str = "") -> list[dict]:
    tagged = []
    for item in items:
        row = dict(item)
        existing_loc = str(
            row.get("location") or row.get("jobLocation") or row.get("city") or ""
        ).strip()

        if loc_label.lower() == "remote":
            row["_searched_location"] = "Remote"
            if not existing_loc:
                row["location"] = "Remote"
            elif "remote" not in existing_loc.lower():
                row["location"] = f"{existing_loc} (Remote)"
        else:
            row["_searched_location"] = loc_label
            if not existing_loc:
                row["location"] = loc_label

        if company_label:
            row["_searched_company"] = company_label
            existing_comp = str(row.get("companyName") or row.get("company") or "").strip()
            if not existing_comp:
                row["companyName"] = company_label

        tagged.append(row)
    return tagged


def fetch_linkedin_jobs(
    search_query: str,
    location: str | list[str] = DEFAULT_LOCATIONS,
    rows: int = 50,
    include_remote: bool = True,
    companies: str | list[str] | None = None,
    freshness_days: int = 7,
) -> tuple[list[dict], str | None]:
    locations = _parse_locations(location, include_remote=include_remote)
    query_pairs = _build_queries(search_query, companies=companies)
    time_suffix = _linkedin_time_suffix(freshness_days)

    all_items: list[dict] = []
    errors: list[str] = []

    for comp_label, q_str in query_pairs:
        start_urls = []
        for loc in locations:
            if loc.lower() == "remote":
                url = (
                    f"https://www.linkedin.com/jobs/search/"
                    f"?keywords={quote_plus(q_str)}&f_WT=2{time_suffix}"
                )
            else:
                url = (
                    f"https://www.linkedin.com/jobs/search/"
                    f"?keywords={quote_plus(q_str)}&location={quote_plus(loc)}{time_suffix}"
                )
            start_urls.append({"url": url})

        run_input = {
            "startUrls": start_urls,
            "maxItems": max(25, rows),
        }
        items, err = _run_actor(LINKEDIN_ACTOR_ID, run_input, "LinkedIn")
        if items:
            all_items.extend(_tag_metadata(items, ", ".join(locations), company_label=comp_label))
        elif err:
            prefix = f"[{comp_label}] " if comp_label else ""
            errors.append(f"{prefix}{err}")

    deduped = _dedupe_jobs(all_items)
    status_msg = " | ".join(errors) if (errors and not deduped) else None
    return deduped, status_msg


def fetch_naukri_jobs(
    search_query: str,
    location: str | list[str] = DEFAULT_LOCATIONS,
    rows: int = 50,
    include_remote: bool = True,
    companies: str | list[str] | None = None,
    freshness_days: int = 7,
) -> tuple[list[dict], str | None]:
    locations = _parse_locations(location, include_remote=include_remote)
    query_pairs = _build_queries(search_query, companies=companies)
    nk_freshness = _naukri_freshness_value(freshness_days)

    all_items: list[dict] = []
    errors: list[str] = []
    per_run_limit = max(50, rows)

    for comp_label, q_str in query_pairs:
        for loc in locations:
            if loc.lower() == "remote":
                kw = f"{q_str} remote"
                slug = "-".join(kw.lower().split())
                naukri_url = f"https://www.naukri.com/{slug}-jobs?k={quote_plus(kw)}&jobAge={nk_freshness}"
            else:
                kw = q_str
                loc_slug = "-".join(loc.lower().split())
                role_slug = "-".join(q_str.lower().split())
                naukri_url = (
                    f"https://www.naukri.com/{role_slug}-jobs-in-{loc_slug}"
                    f"?k={quote_plus(q_str)}&jobAge={nk_freshness}"
                )

            run_input = {
                "keyword": kw,
                "searchUrl": naukri_url,
                "maxJobs": per_run_limit,
                "freshness": nk_freshness,
                "sortBy": "date",
                "experience": "all",
            }
            items, err = _run_actor(NAUKRI_ACTOR_ID, run_input, "Naukri")
            if items:
                all_items.extend(_tag_metadata(items, loc, company_label=comp_label))
            elif err:
                prefix = f"[{comp_label} · {loc}] " if comp_label else f"[{loc}] "
                errors.append(f"{prefix}{err}")

    deduped = _dedupe_jobs(all_items)
    status_msg = " | ".join(errors) if (errors and not deduped) else None
    return deduped, status_msg