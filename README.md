# AI Resume Analyzer & Live Job Recommender

An AI-powered career intelligence and job discovery web application built with **Streamlit**, **Groq**, **PyMuPDF**, and **Apify**. Upload a PDF resume to audit skill gaps, generate a structured career roadmap, search live job listings across LinkedIn and Naukri for single or multiple target roles, and draft tailored outreach.

## Live Demo: https://shadmaniahrar-resume-analyzer-live-job-recommender.streamlit.app/

## Key Features

* **PDF Resume Parsing & Audit:** Extracts text from uploaded PDF resumes via PyMuPDF and evaluates strengths, missing skills, and role alignment using Groq LLMs.
* **Actionable Career Roadmap:** Generates structured guidance and next steps to close identified skill gaps for target roles.
* **Multi-Role & Custom Job Discovery:** Supports preset and custom roles across both the sidebar and main search workflow, fetching live job postings via Apify actors for LinkedIn and Naukri with result deduplication.
* **Interactive SaaS-Style UI:** Includes KPI summary cards, clickable role-selection chips, and tabbed navigation across resume insights, live job search, and pitch/outreach generation.

## Tech Stack

* **Frontend / UI:** Streamlit
* **LLM Inference:** Groq API
* **Resume Parsing:** PyMuPDF (`fitz`)
* **Job Data Scraping:** Apify (`apify-client`)
* **Data & Environment:** Pandas, `python-dotenv`

## Project Structure

```text
.
├── app.py              # Main Streamlit UI, state handling, and multi-tab workflows
├── src/
│   ├── __init__.py
│   ├── helper.py       # Resume parsing, LLM prompts, skill analysis, and roadmap helpers
│   └── job_api.py      # Apify job scraper integrations and deduplication logic
├── requirements.txt    # Python dependencies
└── .gitignore          # Excludes secrets (.env), virtual environments, and cache files.


## Local Setup

# Clone the repository
git clone [https://github.com/shadmanahrar/resume-analyzer-live-job-recommender.git](https://github.com/shadmanahrar/resume-analyzer-live-job-recommender.git)
cd resume-analyzer-live-job-recommender

# Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

#Install dependencies
pip install -r requirements.txt
Configure environment variables
Create a .env file in the project root (never commit this file to Git):

GROQ_API_KEY=your_groq_api_key_here
APIFY_API_TOKEN=your_apify_api_token_here

## Run the application
streamlit run app.py

## Deployment (Streamlit Community Cloud)
Push your code to GitHub with .env and .venv/ excluded via .gitignore.

# In Streamlit Community Cloud (share.streamlit.io),
select the repository, main branch, and app.py as the main file.
Open Advanced settings (or Settings -> Secrets) and add your keys in TOML format:
GROQ_API_KEY = "your_groq_api_key_here"
APIFY_API_TOKEN = "your_apify_api_token_here"
Deploy the app and verify end-to-end resume upload and job search functionality.

## Security Note
​Keep API keys out of source control. Use a local .env file during development and st.secrets in production deployme
