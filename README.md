# JobRadar

**Canadian tech job market analytics with ML-powered resume matching.**

**Live demo:** [jobradar-self.vercel.app](https://jobradar-self.vercel.app) · **API docs:** [jobradar-api-bx8b.onrender.com/docs](https://jobradar-api-bx8b.onrender.com/docs) (free tier: the API may take ~50 s to wake up)

JobRadar collects software, data and cloud job postings every day, pulls the skills out of each one, and turns them into a live dashboard: which
skills employers want, how demand is shifting week to week, and what each skill pays. Paste your resume and it ranks current postings by fit and
tells you which skills would open up the most jobs. A salary model, retrained daily, estimates pay for any role.

![Dashboard](docs/dashboard.png)
<sub>Screenshots use the generated demo dataset.</sub>

| Resume match | Salary model |
|---|---|
| ![Resume match](docs/match.png) | ![Salary model](docs/salary.png) |

## What it shows off

| Area | In this project |
|---|---|
| **Full stack** | Next.js 16 + React 19 + TypeScript frontend; FastAPI + SQLAlchemy 2 + Pydantic backend; REST API with OpenAPI docs at `/docs` |
| **AI / ML** | TF-IDF + cosine similarity resume matcher blended with skill coverage; ridge regression salary model with held-out evaluation and a baseline; NLP skill extraction over a 100+ skill taxonomy |
| **Data analytics** | SQL aggregates and pandas for skill share, weekly trends, salary percentiles by skill, co-occurrence lift; interactive Recharts dashboard |
| **Data engineering** | Daily ETL: fetch 45+ company career boards and job APIs, clean HTML, dedupe across sources, normalize salaries to CAD/year, tag seniority/province, load, prune, retrain |
| **Software engineering** | pytest suite (extractor, models, every route, idempotent ingest), Ruff lint/format, typed frontend build, modular layout |
| **Cloud / DevOps** | Docker images for API and web, Docker Compose stack with Postgres, GitHub Actions CI and a scheduled ingest workflow, Render blueprint, free-tier Neon Postgres + Vercel |

## Architecture

```mermaid
flowchart LR
  subgraph GH[GitHub Actions]
    CRON[Daily ingest job] --> ETL[Fetch, clean, extract skills, normalize salary]
    ETL --> TRAIN[Retrain salary model]
  end
  APIS[(Company career boards<br/>Greenhouse / Lever / Ashby<br/>+ Remotive / Jobicy / Adzuna)] --> CRON
  ETL --> PG[(Neon Postgres)]
  TRAIN -->|model + metrics| PG
  PG --> API[FastAPI on Render<br/>analytics + ML endpoints]
  API --> WEB[Next.js on Vercel<br/>dashboard, jobs, resume match, salary]
```

The trained model is stored in Postgres next to its test metrics, so the pipeline and the API never need shared disk.

### API

| Endpoint | What it returns |
|---|---|
| `GET /api/overview` | KPIs: postings, companies, new this week, median salary, remote and entry-level share |
| `GET /api/skills/top` | Most requested skills, filterable by window, category and seniority |
| `GET /api/skills/trends?skills=Python,LLMs` | Weekly share of postings mentioning each skill |
| `GET /api/skills/detail/{skill}` | Demand, salary, seniority split and co-occurring skills (lift) |
| `GET /api/salary/by-skill` | p25 / median / p75 salary per skill |
| `GET /api/jobs` | Paginated, filterable postings |
| `POST /api/match` / `POST /api/match/upload` | Ranked matches, matched/missing skills, skill gaps (text or PDF) |
| `GET /api/model`, `POST /api/salary/predict` | Model metrics, top skill effects, and predictions |

## Run it locally

**With Docker:**

```bash
docker compose up --build
docker compose run --rm api python -m app.pipeline.demo     # generated demo data, or:
docker compose run --rm api python -m app.pipeline.ingest   # real postings
```

Open http://localhost:3000 (API docs at http://localhost:8000/docs).

**Without Docker:**

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.pipeline.demo        # SQLite + demo data
uvicorn app.main:app --reload      # http://localhost:8000
pytest                             # tests

cd ../frontend
npm install
cp .env.example .env.local
npm run dev                        # http://localhost:3000
```

## Deploy for free

1. **Database:** create a free Postgres project on [Neon](https://neon.tech) and copy its connection string.
2. **API:** on [Render](https://render.com), New > Blueprint > this repo. Paste the Neon string as `DATABASE_URL`. After step 3, set
   `CORS_ORIGINS` to your Vercel URL.
3. **Frontend:** on [Vercel](https://vercel.com), import this repo with root directory `frontend` and set `NEXT_PUBLIC_API_URL` to the Render URL.
4. **Data:** in GitHub, Settings > Secrets and variables > Actions, add `DATABASE_URL` (and optionally free
   [Adzuna](https://developer.adzuna.com) keys `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` for Canadian on-site jobs with salaries). Then run the
   **Daily ingest** workflow once from the Actions tab; it repeats every day.

## Data notes

- **Main source: company career boards.** 45 employers hiring in Canada (Canadian startups to big tech: Wealthsimple, Cohere,
  1Password, Benevity, Neo Financial, Jobber, Geotab, Questrade, Stripe, Databricks and more) publish their open roles through the free,
  official job board APIs of Greenhouse, Lever and Ashby. JobRadar reads those boards and keeps tech roles located in Canada. The list lives in
  [`backend/app/pipeline/companies.json`](backend/app/pipeline/companies.json); the **Discover company boards** workflow checks new ones.
- Extra sources: Remotive and Jobicy (remote roles open to Canada) and Adzuna Canada (optional, free key).
- Why not LinkedIn? LinkedIn's Job Posting API is only for approved partners to *post* jobs, and scraping it breaks its terms.
- Salaries come from postings that list one, mostly Canadian pay transparency ranges.
- Salaries come only from postings that list one and are converted to CAD at fixed rates, so treat them as indicative.
- Each refresh re-reads every board; a posting that's no longer listed is marked closed (`closed_at`) and hidden from the job list, resume matching and headline stats. Trends and pay keep closed postings. Postings older than 120 days are dropped. Demo data is clearly flagged in the UI and deleted automatically on the first real ingest.

---

Built by [Shashwat Tank](https://shashwat-tank.github.io).
