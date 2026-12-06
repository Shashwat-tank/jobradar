"use client";
import Link from "next/link";
import { useRef, useState } from "react";
import JobRow from "@/components/JobRow";
import { ErrorNote } from "@/components/Status";
import type { MatchResponse } from "@/lib/api";
import { fmtPct, post, upload } from "@/lib/api";

const SAMPLE = `Computer Science student (final year), graduating April 2027.
Projects: built a full-stack web app with React, TypeScript, Node.js and PostgreSQL, deployed with Docker on Render.
Trained machine learning models in Python with pandas and scikit-learn; built dashboards in Power BI.
Comfortable with Git, GitHub Actions CI/CD, REST APIs, SQL and Linux. Coursework in statistics and algorithms.`;

export default function MatchPage() {
  const [text, setText] = useState("");
  const [newGradOnly, setNewGradOnly] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<MatchResponse | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const run = async (fn: () => Promise<MatchResponse>) => {
    setBusy(true);
    setError(null);
    try {
      setResult(await fn());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const seniority = newGradOnly ? "entry" : undefined;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Match your resume to real jobs</h1>
          <p>
            Paste your resume or upload a PDF. JobRadar pulls out your skills, ranks current postings by how well they fit, and shows the skills
            that would open up the most jobs for you. Nothing you paste is stored.
          </p>
        </div>
      </div>

      <div className="grid grid-3-1" style={{ marginBottom: 16, alignItems: "start" }}>
        <div className="card">
          <textarea className="input" rows={10} placeholder="Paste your resume text here" value={text} onChange={(e) => setText(e.target.value)} />
          <div style={{ display: "flex", gap: 10, marginTop: 12, flexWrap: "wrap", alignItems: "center" }}>
            <button className="btn" disabled={busy || text.trim().length < 30} onClick={() => run(() => post<MatchResponse>("/api/match", { resume_text: text, seniority }))}>
              {busy ? "Matching..." : "Find my matches"}
            </button>
            <button className="btn ghost" disabled={busy} onClick={() => fileRef.current?.click()}>Upload PDF</button>
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.txt"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) run(() => upload<MatchResponse>(`/api/match/upload${seniority ? "?seniority=entry" : ""}`, f));
                e.target.value = "";
              }}
            />
            <button className="btn ghost" disabled={busy} onClick={() => setText(SAMPLE)}>Try a sample</button>
            <label className="small muted" style={{ display: "flex", gap: 6, alignItems: "center", marginLeft: "auto" }}>
              <input type="checkbox" checked={newGradOnly} onChange={(e) => setNewGradOnly(e.target.checked)} /> New grad roles only
            </label>
          </div>
          {error && <div className="error small" style={{ marginTop: 10 }}>{error}</div>}
        </div>
        <div className="card small muted">
          <h3 style={{ color: "var(--text-primary)", marginBottom: 8 }}>How the score works</h3>
          <p style={{ marginBottom: 8 }}>
            <b style={{ color: "var(--text-primary)" }}>60% text similarity:</b> TF-IDF vectors of your resume and each posting, compared with cosine similarity.
          </p>
          <p>
            <b style={{ color: "var(--text-primary)" }}>40% skill coverage:</b> the share of a job&apos;s required skills that also appear in your resume.
          </p>
        </div>
      </div>

      {result && (
        <div className="grid grid-3-1" style={{ alignItems: "start" }}>
          <div className="card">
            <div className="card-head">
              <div>
                <h2>Top matches</h2>
                <div className="sub">Ranked from {result.jobs_considered.toLocaleString()} current postings</div>
              </div>
            </div>
            {result.matches.length === 0 && <div className="notice">No postings to match against yet.</div>}
            {result.matches.map((m) => (
              <JobRow key={m.job.id} job={m.job}>
                <div style={{ gridColumn: "1 / -1", display: "grid", gridTemplateColumns: "90px 1fr", gap: 14, alignItems: "start" }}>
                  <div>
                    <div className="score-ring">{Math.round(m.score)}<span className="small muted">/100</span></div>
                    <div className="bar-track"><div className="bar-fill" style={{ width: `${Math.min(m.score, 100)}%` }} /></div>
                    <div className="small muted" style={{ marginTop: 4 }}>{fmtPct(m.skill_coverage)} of skills</div>
                  </div>
                  <div className="chips">
                    {m.matched_skills.map((s) => <span key={s} className="chip good">✓ {s}</span>)}
                    {m.missing_skills.map((s) => <span key={s} className="chip miss">+ {s}</span>)}
                  </div>
                </div>
              </JobRow>
            ))}
          </div>
          <div className="grid">
            <div className="card">
              <h2 style={{ marginBottom: 10 }}>Skills found in your resume</h2>
              <div className="chips">
                {result.resume_skills.length ? result.resume_skills.map((s) => <span key={s} className="chip good">{s}</span>) : <span className="muted small">None recognised yet.</span>}
              </div>
            </div>
            <div className="card">
              <h2 style={{ marginBottom: 4 }}>What to learn next</h2>
              <div className="sub small muted" style={{ marginBottom: 12 }}>Missing skills that come up most in your top matches</div>
              {result.skill_gaps.map((g) => (
                <div key={g.skill} style={{ marginBottom: 10 }}>
                  <div style={{ display: "flex", justifyContent: "space-between" }} className="small">
                    <Link href={`/skills/${encodeURIComponent(g.skill)}`}>{g.skill}</Link>
                    <span className="muted">{g.jobs} of {result.matches.length} jobs</span>
                  </div>
                  <div className="bar-track"><div className="bar-fill" style={{ width: `${g.share * 100}%`, background: "var(--warn)" }} /></div>
                </div>
              ))}
              {!result.skill_gaps.length && <div className="small muted">You cover every skill in your top matches.</div>}
            </div>
          </div>
        </div>
      )}
      {!result && error && <ErrorNote error={error} />}
    </>
  );
}
