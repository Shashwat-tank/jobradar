"use client";
import Link from "next/link";
import { use } from "react";
import JobRow from "@/components/JobRow";
import { ErrorNote, Loading } from "@/components/Status";
import TrendChart from "@/components/TrendChart";
import type { JobPage, SkillDetail, Trends } from "@/lib/api";
import { fmtMoney, fmtPct, get, SENIORITY_LABELS } from "@/lib/api";
import { categoryColor } from "@/lib/colors";
import { useApi } from "@/lib/useApi";

export default function SkillPage({ params }: { params: Promise<{ skill: string }> }) {
  const skill = decodeURIComponent(use(params).skill);
  const detail = useApi(() => get<SkillDetail>(`/api/skills/detail/${encodeURIComponent(skill)}`), [skill]);
  const trends = useApi(() => get<Trends>("/api/skills/trends", { skills: skill, weeks: 12 }), [skill]);
  const jobs = useApi(() => get<JobPage>("/api/jobs", { skill, page_size: 8 }), [skill]);

  if (detail.error) return <ErrorNote error={detail.error} />;
  const d = detail.data;
  if (!d) return <Loading />;
  const color = categoryColor(d.category);
  const totalSen = Object.values(d.seniority).reduce((a, b) => a + b, 0) || 1;
  return (
    <>
      <div className="page-head">
        <div>
          <Link href="/" className="small muted">← Dashboard</Link>
          <h1 style={{ marginTop: 6 }}>{d.skill}</h1>
          <p>Mentioned in {d.jobs.toLocaleString()} postings ({fmtPct(d.share, 1)} of all jobs){d.median_salary ? `, median advertised salary ${fmtMoney(d.median_salary)}` : ""}.</p>
        </div>
        <Link className="btn ghost" href={`/jobs?skill=${encodeURIComponent(d.skill)}`}>See all {d.skill} jobs</Link>
      </div>
      <div className="grid grid-2" style={{ marginBottom: 16, alignItems: "start" }}>
        <div className="card">
          <h2 style={{ marginBottom: 12 }}>Demand over 12 weeks</h2>
          {trends.data ? <TrendChart data={trends.data} colorOf={() => color} /> : <Loading />}
        </div>
        <div className="grid">
          <div className="card">
            <h2 style={{ marginBottom: 4 }}>Often asked for together</h2>
            <div className="small muted" style={{ marginBottom: 10 }}>Lift = how much more often the pair appears than chance</div>
            <table className="data">
              <thead><tr><th>Skill</th><th>Jobs</th><th>Lift</th></tr></thead>
              <tbody>
                {d.related.map((r) => (
                  <tr key={r.skill}>
                    <td><Link href={`/skills/${encodeURIComponent(r.skill)}`}>{r.skill}</Link></td>
                    <td>{r.jobs}</td>
                    <td>{r.lift.toFixed(2)}×</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="card">
            <h2 style={{ marginBottom: 10 }}>By seniority</h2>
            {Object.entries(SENIORITY_LABELS).filter(([k]) => d.seniority[k]).map(([k, label]) => (
              <div key={k} style={{ marginBottom: 8 }}>
                <div className="small" style={{ display: "flex", justifyContent: "space-between" }}><span>{label}</span><span className="muted">{d.seniority[k]}</span></div>
                <div className="bar-track"><div className="bar-fill" style={{ width: `${(d.seniority[k] / totalSen) * 100}%`, background: color }} /></div>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="card">
        <h2>Recent postings</h2>
        {jobs.data ? jobs.data.items.map((j) => <JobRow key={j.id} job={j} highlight={new Set([d.skill])} />) : <Loading />}
      </div>
    </>
  );
}
