# EuroVisa Career Copilot

Python 3.12, FastAPI, SQLAlchemy, SQLite and LangGraph. The Next.js App Router frontend uses TypeScript, Tailwind CSS, Lucide and dnd-kit.

## Run locally

Use Python 3.12 and Node.js 22 or 24 with npm. Start both terminals at the extracted project root. No API key is needed for the seeded demo.

### Terminal 1 — API

```sh
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
uvicorn app.main:app --workers 1 --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for the API. SQLite defaults to backend/career.db. Override DATABASE_URL with a SQLite URL for separate deployments.

### Terminal 2 — Dashboard

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000 using that exact origin for CORS. The client defaults to http://localhost:8000. To change it, set NEXT_PUBLIC_API_URL in frontend/.env.local before starting or building. Use the API origin without /api. To enable live mode, export GEMINI_API_KEY, DEEPSEEK_API_KEY or OPENAI_API_KEY only in terminal 1 before launching FastAPI. Use the header badge to switch between demo and live when a key is present.

Drag jobs between columns, or select a stage inside the drawer. On touch screens hold briefly before dragging. Paste a description or a direct posting URL in Add Job. Clear the automatic run checkbox to save first. Job-specific overrides stay in page memory until reload. Derived reports persist. For Dutch jobs the automatic run uses the 30+ threshold. Select the under-30 checkbox in the drawer and rerun when applicable.

### Frontend checks and production server

Stop the development server first. In frontend run

```sh
npm run typecheck
npm run lint
npm run build
npm start
```

## Try the API

```sh
api=http://127.0.0.1:8000/api
curl "$api/config"
curl "$api/jobs?demo=true"
curl "$api/jobs" --json '{"demo":true,"description":"Backend Engineer at Adyen\nAmsterdam NL €6,200–€7,000 monthly. Python SQL Kafka. Visa sponsorship available."}'
curl -N -X POST "$api/jobs/1/run-agents" --json '{"under_30":false,"resume":"Built Python services on AWS."}'
curl "$api/jobs/1/move" -X PATCH --json '{"stage":"Applied"}'
curl "$api/jobs/1"
```

Job 1 is a demo job on a fresh database. POST with a URL instead of description to read public, direct HTML or plain text pages. Redirects and JavaScript-rendered listings may require pasting text. Demo parsing works best with the format above or separate Title and Company lines with colon separators.

Creation runs Scout for immediate card data. POST run-agents streams all six steps again. Use streaming fetch for POST. Each progress event includes agent and status, with result on completion. Refresh the job on done. An error event indicates a failed run. Trace records the latest attempt, while results retain the last successful output until all steps finish. Stage moves are independent.

## Modes and limitations

With a provider key set on a private server, live mode becomes the default. Each AI request tries Gemini (gemini-2.5-flash), DeepSeek (deepseek-chat), then OpenAI (gpt-4.1-mini), skipping missing keys. Timeouts and quota failures trigger automatic fallback. Configure only providers you trust with the submitted data. See DEPLOYMENT.md for settings. The demo query flag on listing and demo field on creation select separate job sets. Runs inherit the job mode. Demo uses a sample résumé when omitted, keyword matching and extractive claim checks. Live runs require a résumé and send it to the configured provider for tailoring, writing and auditing. Company profiles use the posting as evidence. The database stores postings and generated materials that may contain personal details. Treat it as sensitive.

Both modes use illustrative CSVs until a country register is imported. Verified Sponsor means a normalized company or brand match in the relevant file. Similarity of at least 75% without an exact match is Unverified. Not Listed only describes this limited sample. Check current official registers and the actual employing entity before relying on a result. Salary uses the minimum, defaults to age 30+, and returns false for unknown pay, unknown period or incompatible currency. The configured thresholds are screening assumptions, not legal advice.

For private use run as a single-user service with one worker for in-process run exclusion. Keep it private. Before public deployment add authentication, tenant isolation, rate and request size limits, and protected storage. Disable reverse proxy buffering for SSE and allow over 300 seconds for streams. Review all application materials before use. No applications are sent.

## Cloud deployment

Follow [DEPLOYMENT.md](DEPLOYMENT.md) for GitHub, Render and Vercel. The Render Blueprint uses a paid disk and defaults to demo-only browser boards. Local development defaults to one private board. Backend variables must be exported in the shell or passed via `uvicorn app.main:app --env-file .env` after installing python-dotenv. Next.js reads frontend/.env.local. Both directories include .env.example.

## Register imports

Download the [UK licensed worker sponsors CSV](https://www.gov.uk/government/publications/register-of-licensed-sponsors-workers) and the employment or highly skilled migrant list from the [IND public register](https://ind.nl/en/public-register-recognised-sponsors). If IND supplies only a web table, export that table to CSV with a name column. Select the employment register specifically. The importer does not validate authenticity or sponsor category for an IND file.

With the backend virtual environment active, run these from the repository root. Use the same DATABASE_URL as the API when overriding the default.

```sh
python scripts/import_sponsors.py UK ~/Downloads/uk.csv
python scripts/import_sponsors.py NL ~/Downloads/ind.csv
```

In the container use /srv/scripts/import_sponsors.py. Alternatively set a strong ADMIN_TOKEN server-side, restart and use the header settings button. Uploads above 40 MB require the CLI. Accepts UTF-8 with or without BOM or Windows-1252, with comma, semicolon or tab delimiters. UK uses Organisation Name and filters Route to Skilled Worker if present. NL accepts Naam, Organisatie, Name or Organisation Name among other variants. A successful transaction replaces the country's lookup data. Other countries retain their current data. Normalized duplicate names collapse to one record. The lookup checks indexed exact names first, then fuzzy candidates with the same first two normalized characters. Brand names, typos and subsidiaries can cause misses. An imported match indicates a name in your file only. Confirm the legal entity, licence rating and vacancy directly. Existing job reports are snapshots. Rerun Copilot to refresh.

## Pay and relocation assumptions

Open **Relocation & Net Pay** and enter annual gross and monthly rent in the job's currency. Gross defaults to the lower salary bound. Monthly figures are multiplied by twelve. After-rent income excludes utilities, insurance, transport, food and one-off fees. City rents are editable examples. The score adds 40 points for an exact register match, 20 for meeting the configured salary floor, up to 10 more at a 20% margin and up to 30 for retaining half of net pay after rent. It is a planning aid, not a probability.

- UK 2026/27 uses annualised [income tax](https://www.gov.uk/income-tax-rates) including the personal allowance taper and [employee NI category A](https://www.gov.uk/national-insurance-rates-letters). Scottish bands are excluded. One overseas adult, three years, standard route, no exemptions. Applicant pays [visa and IHS](https://www.gov.uk/skilled-worker-visa/how-much-it-costs) unless reimbursed. The large employer pays for the [certificate](https://www.gov.uk/uk-visa-sponsorship-employers/certificates-of-sponsorship) and [skills charge](https://www.gov.uk/uk-visa-sponsorship-employers/immigration-skills-charge). No licence acquisition fee included.
- Netherlands 2026 uses [Box 1](https://www.belastingdienst.nl/wps/wcm/connect/bldcontentnl/belastingdienst/prive/inkomstenbelasting/heffingskortingen_boxen_tarieven/boxen_en_tarieven/box_1/box_1), general and employment credits for a full-year employee below AOW age. The ruling is an optional scenario within the same gross package. Exemption is capped at 30% of €262,000 and keeps taxable pay above €48,013. No special graduate exception or partial years. The under-30 toggle changes the visa salary screen only.
- All figures are estimates. Check current rules, holiday allowance treatment, tax residence and employer terms before making decisions.

## Prep and export

Use **Outreach & Prep** to generate three editable-by-copy drafts and five interview questions with coaching and resume excerpts. Demo uses templates and a sample resume if blank. Live mode uses the configured AI provider. No message is sent. Prep is transient and can be regenerated.

## Home search, CV and chat

- Empty installations start with five labelled sample roles in the default mode. Portfolio boards initialize per browser. Clear Sample Data only deletes tagged samples in the selected mode, including edits to them. Reset Demo inserts five new examples while preserving other jobs. Existing installations retain untagged jobs, including historic examples. If a board has no samples, use Reset Demo to add them.
- **Search Live Jobs** combines public feeds from Arbeitnow, Jobicy, Remotive, The Stack, Greenhouse, Lever, Ashby, SmartRecruiters and Workable with the ATS Radar watchlist. Other feeds activate with server secrets described in DEPLOYMENT.md. GET /api/jobs/live-search accepts q, country (All, UK or NL) and refresh (true bypasses the ten-minute cache). POST also accepts a JSON profile containing titles, skills and seniority. Results are deduplicated by company and title after country filtering. Coverage is limited by feed availability, public listing windows and location metadata. No demo roles are injected into search.
- **Match Jobs to My CV** uses the profile extracted on save. Live mode sends your CV to the configured AI provider. Demo mode and provider failure use local keyword extraction on the server. Search providers receive search terms such as your primary target title, never the entire CV. With target titles, title overlap accounts for 40% and recognized skills coverage accounts for 60%. A seniority mismatch reduces the score by 15%. Without titles, the score uses skills only. Match scores are estimates.
- **Sponsor badges** compare normalized names with the selected register at 95% similarity or better. Seed means sample data. Hover for the register source. The second badge scans available text, with exclusions taking priority. Review the exact quote and original posting. Relocation and tax benefits are indicators only. Some feeds supply a snippet or no description, so a missing mention is inconclusive.
- **My Resume** accepts pasted text, UTF-8 TXT, DOCX and text-based PDF files up to 6 MB and 30 pages. Check extracted text before saving (25,000 characters maximum). The saved CV is stored unencrypted in local storage on this browser, shared between modes. Use Remove saved CV to clear it. This does not erase derived job reports or other copies. Avoid shared browsers. Live analysis transmits the CV to the backend and AI provider. Demo analysis sends text to the backend without a model call.
- Run Copilot with your own CV and review QA before exporting. **Download PDF** generates selectable text locally in the Tailored Resume and Cover Letter tabs. Select a subset of bullets to customize resume highlights. Print preview and Markdown remain available.
- **Ask Copilot** uses guided responses in demo and the configured model in live mode. Choose a role or general advice. CV review uses the saved CV. The conversation is transient. Confirm immigration information with official authorities.

## Follow-ups, radar and analytics

The five starting cards include two follow-up alerts. Rejection charts fill as you reject jobs. Startup adds tracking columns to older SQLite databases without dropping jobs. Back up the database before upgrading. Old untracked jobs start their timer at migration. The original demo Applied and Interviewing examples receive backdated timers. Timestamps use UTC. Follow-up alerts use whole days since the later of stage entry and the latest follow-up. Applied waits seven days and Interviewing waits five. Reload the board to refresh timers. Drafts can be edited and copied. Marking a follow-up records the action without sending anything.

**ATS Radar** starts with six public Greenhouse boards. To add another board choose Greenhouse, Lever or Ashby and enter the company slug from its public careers URL. The watchlist is shared between modes within a board. Sync retrieves current UK/NL openings using location text, which may miss ambiguous locations. Demo listings and offline samples are illustrative and have no application link. An available board with zero matching jobs stays empty. An employer appearing here does not guarantee sponsorship. Import adds a Discovered card. Run Copilot to analyse the full posting. Use the Direct apply link to visit the employer.

**Analytics** counts all tracked jobs at discovery. Subsequent bars count the furthest milestone reached, including earlier milestones implied by a later stage. Each conversion uses the preceding count as denominator. Rejected assumes at least Applied, and Tech Round assumes Interviewing. Moving cards backwards does not erase milestones. The rejection chart uses current Rejected cards only. Skip records an unspecified reason. Live analysis sends aggregate counts, scores and skills to the configured provider. Follow-up drafting sends the role, company, stage and visa route.

Use the same X-Board header in portfolio mode. Pass the demo query parameter to watchlist sync/import, analytics and rejection insights to override the default mode. The follow-up endpoints inherit the job mode. API schemas are available at /docs.
