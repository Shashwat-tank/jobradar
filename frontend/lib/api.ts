export const API_URL = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type Overview = {
  total_jobs: number;
  companies: number;
  new_last_7_days: number;
  remote_share: number;
  entry_level_share: number;
  median_salary: number | null;
  salaried_jobs: number;
  sources: Record<string, number>;
  last_ingest: { at: string; status: string } | null;
};
export type SkillCount = { skill: string; category: string; jobs: number; share: number };
export type Trends = { weeks: string[]; jobs_per_week: number[]; series: Record<string, number[]> };
export type SalaryBySkill = { skill: string; category: string; jobs: number; median: number; p25: number; p75: number };
export type LocationCount = { location: string; jobs: number };
export type Job = {
  id: number;
  source: string;
  title: string;
  company: string;
  location: string;
  province: string | null;
  remote: boolean;
  url: string;
  seniority: string;
  category: string | null;
  salary_annual: number | null;
  posted_at: string;
  closed?: boolean;
  skills: string[];
};
export type JobDetail = Job & { description: string };
export type JobPage = { items: Job[]; total: number; page: number; page_size: number };
export type MatchItem = {
  job: Job;
  score: number;
  text_similarity: number;
  skill_coverage: number;
  matched_skills: string[];
  missing_skills: string[];
};
export type MatchResponse = {
  resume_skills: string[];
  matches: MatchItem[];
  skill_gaps: { skill: string; jobs: number; share: number }[];
  jobs_considered: number;
};
export type ModelInfo =
  | { trained: false }
  | {
      trained: true;
      trained_at: string;
      metrics: { rows: number; train_rows: number; test_rows: number; mae: number; baseline_mae: number; r2: number };
      top_skills: { skill: string; effect_pct: number }[];
    };
export type SkillDetail = {
  skill: string;
  category: string;
  jobs: number;
  share: number;
  median_salary: number | null;
  seniority: Record<string, number>;
  related: { skill: string; jobs: number; lift: number }[];
};
export type Taxonomy = { categories: Record<string, string>; skills: { name: string; category: string }[] };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

function qs(params?: Record<string, string | number | boolean | undefined | null>) {
  if (!params) return "";
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return entries.length ? "?" + new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString() : "";
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {}
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export function get<T>(path: string, params?: Record<string, string | number | boolean | undefined | null>): Promise<T> {
  return fetch(`${API_URL}${path}${qs(params)}`).then((r) => handle<T>(r));
}

export function post<T>(path: string, body: unknown): Promise<T> {
  return fetch(`${API_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).then((r) => handle<T>(r));
}

export function upload<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return fetch(`${API_URL}${path}`, { method: "POST", body: form }).then((r) => handle<T>(r));
}

export const fmtMoney = (n: number | null | undefined) =>
  n == null ? "n/a" : new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 }).format(n);
export const fmtK = (n: number) => `$${Math.round(n / 1000)}k`;
export const fmtPct = (n: number, digits = 0) => `${(n * 100).toFixed(digits)}%`;
export const SENIORITY_LABELS: Record<string, string> = {
  intern: "Intern / co-op",
  entry: "Entry / new grad",
  mid: "Mid",
  senior: "Senior",
  lead: "Lead / staff",
};
