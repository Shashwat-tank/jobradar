import Link from "next/link";
import type { Job } from "@/lib/api";
import { fmtMoney, SENIORITY_LABELS } from "@/lib/api";

export function timeAgo(iso: string) {
  const days = Math.floor((Date.now() - new Date(iso + (iso.endsWith("Z") ? "" : "Z")).getTime()) / 86_400_000);
  if (days <= 0) return "today";
  if (days === 1) return "yesterday";
  if (days < 30) return `${days} days ago`;
  return `${Math.floor(days / 30)} mo ago`;
}

export default function JobRow({ job, children, highlight }: { job: Job; children?: React.ReactNode; highlight?: Set<string> }) {
  const title = job.url ? (
    <a href={job.url} target="_blank" rel="noopener noreferrer" className="title">{job.title}</a>
  ) : (
    <span className="title">{job.title}</span>
  );
  return (
    <div className="job">
      <div>
        {title}
        <div className="meta">
          {job.company} · {job.location} · {SENIORITY_LABELS[job.seniority] ?? job.seniority}
        </div>
      </div>
      <div className="right">
        {job.salary_annual ? <div style={{ color: "var(--text-primary)" }}>{fmtMoney(job.salary_annual)}</div> : null}
        <div>{timeAgo(job.posted_at)}</div>
      </div>
      {children ?? (
        <div className="chips">
          {job.skills.map((s) => (
            <Link key={s} href={`/skills/${encodeURIComponent(s)}`} className={`chip ${highlight?.has(s) ? "good" : ""}`}>{s}</Link>
          ))}
        </div>
      )}
    </div>
  );
}
