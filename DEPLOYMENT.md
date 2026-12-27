# Deploy EuroVisa Career Copilot

Render runs FastAPI and keeps SQLite on a persistent disk. Vercel hosts the Next.js frontend. The Blueprint provisions **a paid Starter service and a 1 GB paid disk** in Frankfurt. Review the price before applying. The two providers require separate account authorization and an exchange of production URLs. No AI key is needed.

## 1. Publish your repository

1. Extract EuroVisa.zip to a new folder. Open a terminal in the folder containing render.yaml.
2. In GitHub choose **New repository**, name it `eurovisa-career-copilot`, and create it without a README or license. Copy its HTTPS URL.
3. Run the following, replacing YOUR-USER with your GitHub account. Check the staged file list before committing. Keep secrets, personal documents, databases and imported registers out of Git.

```sh
git init -b main
git add .gitignore README.md DEPLOYMENT.md render.yaml backend frontend scripts
git diff --cached --name-only
git commit -m "Launch EuroVisa Career Copilot"
git remote add origin https://github.com/YOUR-USER/eurovisa-career-copilot.git
git push -u origin main
```

## 2. Create the Render API

1. In [Render](https://dashboard.render.com/) choose **New → Blueprint**. Connect GitHub and grant access to the repository. Select main and the root `render.yaml`. For a public repository you can also open the following launch URL after substituting YOUR-USER.

   `https://render.com/deploy?repo=https://github.com/YOUR-USER/eurovisa-career-copilot`

2. Give the Blueprint a name. Enter `http://localhost:3000` for ALLOWED_ORIGINS for initial testing. Review the region, service and disk, then choose **Apply**. The Blueprint uses backend as the Docker context, generates ADMIN_TOKEN, and sets PORTFOLIO_MODE=true. Keep the generated token in Render. Never add it to Vercel.
3. Open the service and copy the assigned HTTPS origin, for example `https://eurovisa-api-abc.onrender.com`. Visit its `/api/config` endpoint. Expect `{"default_demo":true,"live_available":false}`. The root API path has no dashboard.
4. Confirm the disk is mounted at /data. Keep one instance and one Uvicorn worker. The SQLite connection string has four slashes before data. Do not point a public demo at a personal database.

## 3. Deploy the dashboard on Vercel

1. In [Vercel](https://vercel.com/new) select **Import Git Repository** and choose the same repository.
2. Select **Next.js**, edit **Root Directory** to `frontend`, and use Node.js 22 or 24. The included vercel.json runs npm ci and npm run build.
3. Under **Environment Variables**, add NEXT_PUBLIC_API_URL with the Render HTTPS origin only, without /api. Include Production. Click **Deploy**.
4. Copy the stable production origin, for example `https://eurovisa-career-copilot.vercel.app`. In Render open the service's **Environment**, update ALLOWED_ORIGINS to this exact origin and save with redeploy. For local development as well, enter a comma-separated list such as `http://localhost:3000,https://eurovisa-career-copilot.vercel.app`. Omit paths and wildcards. Add custom domains separately. Preview domains need their own explicit origin.
5. Reload the production dashboard after Render restarts. Confirm Demo Mode, five cards, a successful drag and a six-step run. In a private window confirm an independent board. If the API origin changes, update NEXT_PUBLIC_API_URL and **redeploy Vercel** because Next.js builds it into the client.

## 4. Manage data and access

- Portfolio mode forces demo-only execution even if an API key is present. Each browser gets a random board token in local storage. Treat it as a bearer credential. Clearing storage loses access. There is no account recovery or automatic deletion. Avoid real personal information in public demos. Anyone can create a board. Add gateway rate limits, request size limits, storage monitoring, retention and authentication before a large public rollout.
- CORS controls browsers only. Keep PORTFOLIO_MODE=false for private installations behind authentication on a separate database. Only there, configure provider keys on the API. Live processing sends job and resume data to your configured AI provider. Never toggle a populated public database into single-user mode, which exposes all jobs.
- To import a register, open the header settings icon on your trusted HTTPS deployment, choose the country, select the CSV, and enter ADMIN_TOKEN from Render. The client does not persist the admin token. Rotate the token if exposed. See README.md for format and CLI instructions. Back up the database before replacing data. Re-run checks on older cards.
- Maintain SQLite backups and monitor /data usage. A disk prevents horizontal scaling. Web service restarts can interrupt SSE. Rerun an interrupted job from its drawer.
- To stop billing, remove the Vercel project and Render resources including the disk after saving any required backups.

## Local Docker smoke test

From the repository root run

```sh
docker build -t eurovisa-api backend
docker run --rm -p 8000:8000 -e PORTFOLIO_MODE=true -v eurovisa-data:/data eurovisa-api
```

Use the frontend instructions in README.md. A custom bind mount must be writable by UID 10001. For networks using an internal certificate authority pass `--secret id=ca,src=/path/to/trusted-ca-bundle.pem` to docker build. The certificate is mounted only during dependency installation.


## Private AI deployment

Keep the public Blueprint in portfolio mode. For a private deployment behind authentication set PORTFOLIO_MODE=false. In the Render backend service, open Environment and add one or more secrets. Save and redeploy. Never put secrets in NEXT_PUBLIC variables.

| Order | Secret | Endpoint | Model |
| --- | --- | --- | --- |
| 1 | GEMINI_API_KEY | https://generativelanguage.googleapis.com/v1beta/openai/ | gemini-2.5-flash |
| 2 | DEEPSEEK_API_KEY | https://api.deepseek.com/v1 | deepseek-chat |
| 3 | OPENAI_API_KEY | https://api.openai.com/v1 | gpt-4.1-mini |

Missing keys are skipped. With no keys, the service defaults to demo mode. GET /api/config reports the first configured provider. OPENAI_BASE_URL and OPENAI_MODEL apply only to the final compatibility client. If you previously used OPENAI_API_KEY for DeepSeek, move that secret to DEEPSEEK_API_KEY and clear the legacy overrides before adding an OpenAI key.

Each model call starts with the first configured provider. Quota errors, HTTP 429, timeouts, network failures and server outages advance to the next configured provider. Each provider gets up to 18 seconds per call. The client requests JSON object mode, retries unsupported format parameters without the option and validates replies with Pydantic. Only configure providers authorized to receive your data, as a request may send the same CV, job or chat context to multiple providers. If all providers fail, live generation can still fail.

## Live discovery

The API fetches public listings even in portfolio mode. In Render, open the backend service, choose Environment and add the variables below as secrets. Save and redeploy. Never put them in Vercel or NEXT_PUBLIC variables.

| Feed | Server variables | Coverage |
| --- | --- | --- |
| Jina Reader | JINA_API_KEY (optional) | Public careers pages on rate limits |
| Reed | REED_API_KEY | UK |
| Jooble | JOOBLE_API_KEY | UK, NL |
| JSearch via RapidAPI | RAPIDAPI_KEY with JSearch subscription | UK, NL |
| The Stack | STACK_API_KEY if required by the publisher | UK, NL |

The Stack endpoint returned an API-key requirement during verification. The client always tries this source and reports unavailable feeds. Use only a publisher-approved public jobs API key. Source coverage and quotas vary. Restrict access and rate-limit search and refresh at your gateway before enabling quota-based services for visitors. No credentials are needed for the other public feeds.

After deployment, select Search Live Jobs, choose a country, run a search and inspect unavailable feeds. Use Refresh Live Jobs to bypass the ten-minute in-memory cache. Import current official registers before relying on company matches. The bundled data is illustrative.


When a jobs API reports a rate limit or quota error, the backend tries Jina Reader. Direct boards use the employer’s public careers page. For aggregate feeds the fallback uses Monzo for the UK and Adyen for the Netherlands. These boards provide partial coverage. Only public careers URLs and the optional Reader token go to Jina. Reader results can contain only a title and location, so confirm sponsorship against the original posting. If the page is unavailable or contains no recognizable vacancies, the source is reported as unavailable. The Stack still requires a publisher key where anonymous access is denied.
