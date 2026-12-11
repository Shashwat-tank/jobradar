export const metadata = { title: "How JobRadar works" };

export default function About() {
  return (
    <div className="prose">
      <h1 style={{ color: "var(--text-primary)" }}>How JobRadar works</h1>
      <p style={{ marginTop: 10 }}>
        JobRadar is an end-to-end data product: a scheduled pipeline collects job postings, NLP turns free text into structured skills, SQL and pandas
        power the analytics, and two machine learning models drive the resume matcher and the salary estimator.
      </p>
      <div className="arch">
        <div><b>1. Ingest</b>GitHub Actions runs a Python ETL job every day. It reads the official career boards of 45+ companies hiring in Canada (via Greenhouse, Lever and Ashby), cleans the postings and removes duplicates.</div>
        <div><b>2. Enrich</b>A skill taxonomy of 100+ technologies extracts skills; rules tag seniority, province and remote work; salaries are normalised to CAD/year.</div>
        <div><b>3. Store &amp; train</b>Data lands in PostgreSQL. The pipeline retrains the salary model and saves it, with its test metrics, to the database.</div>
        <div><b>4. Serve</b>A FastAPI service (Docker, on Render) exposes analytics and ML endpoints. This Next.js app (on Vercel) visualises them.</div>
      </div>
      <h2>Machine learning</h2>
      <ul>
        <li><b>Resume matching:</b> TF-IDF vectors with cosine similarity, blended with skill coverage, rank thousands of postings in milliseconds. No paid AI API needed.</li>
        <li><b>Salary prediction:</b> ridge regression on log salary, with title n-grams, skill indicators, seniority and province as features. It is evaluated on a held-out 20% split against a predict-the-median baseline.</li>
        <li><b>Skill extraction:</b> a curated taxonomy with aliases and context-aware rules for ambiguous names like Go, R and C.</li>
      </ul>
      <h2>Engineering</h2>
      <ul>
        <li>Typed Python (FastAPI, SQLAlchemy 2, Pydantic) and TypeScript (Next.js, React, Recharts).</li>
        <li>pytest suite covering the extractor, the models and every API route; Ruff linting; type-checked frontend build.</li>
        <li>CI on every push with GitHub Actions; Docker Compose for one-command local setup.</li>
        <li>Runs on free tiers: Neon Postgres, Render, Vercel and GitHub Actions.</li>
      </ul>
      <h2>Data notes</h2>
      <p>
        Salaries come only from postings that list pay in Canadian dollars, so treat them as indicative. Every daily refresh checks each company&apos;s
        board again: a job that is no longer listed is marked closed and disappears from the job list, resume matching and the headline numbers.
        Closed postings stay in the weekly trends and pay figures, since they were real demand when posted, and everything older than 120 days is
        dropped.
      </p>
    </div>
  );
}
