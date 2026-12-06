"use client";
import { useEffect, useState } from "react";
import JobRow from "@/components/JobRow";
import { DemoBanner, ErrorNote, Loading } from "@/components/Status";
import type { JobPage, Taxonomy } from "@/lib/api";
import { get, SENIORITY_LABELS } from "@/lib/api";
import { useApi } from "@/lib/useApi";

const PROVINCES = ["AB", "BC", "ON", "QC", "MB", "SK", "NS", "NB", "NL", "PE"];

export default function JobsPage() {
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const [skill, setSkill] = useState("");
  const [seniority, setSeniority] = useState("");
  const [province, setProvince] = useState("");
  const [remote, setRemote] = useState("");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const p = new URLSearchParams(window.location.search);
    if (p.get("skill")) setSkill(p.get("skill")!);
    if (p.get("seniority")) setSeniority(p.get("seniority")!);
  }, []);
  useEffect(() => {
    const t = setTimeout(() => setQuery(q), 300);
    return () => clearTimeout(t);
  }, [q]);
  useEffect(() => setPage(1), [query, skill, seniority, province, remote]);

  const taxonomy = useApi(() => get<Taxonomy>("/api/taxonomy"), []);
  const jobs = useApi(
    () =>
      get<JobPage>("/api/jobs", {
        q: query,
        skill,
        seniority,
        province,
        remote: remote === "" ? undefined : remote === "yes",
        page,
        page_size: 20,
      }),
    [query, skill, seniority, province, remote, page],
  );
  const pages = jobs.data ? Math.max(1, Math.ceil(jobs.data.total / jobs.data.page_size)) : 1;
  const hasDemo = jobs.data?.items.some((j) => j.source === "demo");

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Job postings</h1>
          <p>Every posting the pipeline has collected, with the skills it found in each one.</p>
        </div>
      </div>
      {hasDemo && <DemoBanner sources={{ demo: jobs.data!.total }} />}
      <div className="filters">
        <input className="input" placeholder="Search title or company" value={q} onChange={(e) => setQ(e.target.value)} style={{ flex: "1 1 220px" }} />
        <select className="input" value={skill} onChange={(e) => setSkill(e.target.value)} aria-label="Skill">
          <option value="">Any skill</option>
          {taxonomy.data?.skills.map((s) => <option key={s.name} value={s.name}>{s.name}</option>)}
        </select>
        <select className="input" value={seniority} onChange={(e) => setSeniority(e.target.value)} aria-label="Seniority">
          <option value="">Any level</option>
          {Object.entries(SENIORITY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select className="input" value={province} onChange={(e) => setProvince(e.target.value)} aria-label="Province">
          <option value="">Any province</option>
          {PROVINCES.map((p) => <option key={p} value={p}>{p}</option>)}
        </select>
        <select className="input" value={remote} onChange={(e) => setRemote(e.target.value)} aria-label="Remote">
          <option value="">Remote or on-site</option>
          <option value="yes">Remote only</option>
          <option value="no">On-site / hybrid</option>
        </select>
      </div>
      <div className="card">
        {jobs.error ? (
          <ErrorNote error={jobs.error} />
        ) : !jobs.data ? (
          <Loading />
        ) : jobs.data.items.length === 0 ? (
          <div className="notice">No postings match those filters.</div>
        ) : (
          <>
            <div className="small muted" style={{ marginBottom: 4 }}>{jobs.data.total.toLocaleString()} postings</div>
            {jobs.data.items.map((j) => <JobRow key={j.id} job={j} highlight={skill ? new Set([skill]) : undefined} />)}
          </>
        )}
      </div>
      {jobs.data && pages > 1 && (
        <div style={{ display: "flex", gap: 10, justifyContent: "center", alignItems: "center", marginTop: 16 }}>
          <button className="btn ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="small muted">Page {page} of {pages}</span>
          <button className="btn ghost" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      )}
    </>
  );
}
