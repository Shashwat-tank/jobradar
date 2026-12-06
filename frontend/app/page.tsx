"use client";
import { useMemo, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { TooltipBox } from "@/components/ChartTooltip";
import SalaryRanges from "@/components/SalaryRanges";
import SkillBars from "@/components/SkillBars";
import { DemoBanner, ErrorNote, Loading } from "@/components/Status";
import TrendChart from "@/components/TrendChart";
import type { LocationCount, Overview, SalaryBySkill, SkillCount, Taxonomy, Trends } from "@/lib/api";
import { fmtMoney, fmtPct, get } from "@/lib/api";
import { SERIES } from "@/lib/colors";
import { useApi } from "@/lib/useApi";

const WINDOWS = [
  { label: "30 days", days: 30 },
  { label: "90 days", days: 90 },
  { label: "All", days: undefined },
] as const;

const LEVELS = [
  { label: "All levels", value: undefined },
  { label: "New grad", value: "entry" },
  { label: "Senior", value: "senior" },
] as const;

const DEFAULT_TREND = ["Python", "React", "AWS", "LLMs"];

export default function Dashboard() {
  const [days, setDays] = useState<number | undefined>(90);
  const [level, setLevel] = useState<string | undefined>(undefined);
  const [category, setCategory] = useState<string>("");
  // Each trend skill keeps the color slot it was given until it's removed.
  const [trendSlots, setTrendSlots] = useState<{ skill: string; slot: number }[]>(DEFAULT_TREND.map((skill, slot) => ({ skill, slot })));
  const trendSkills = trendSlots.map((t) => t.skill);
  const addTrend = (skill: string) =>
    setTrendSlots((cur) => {
      const kept = cur.length >= 4 ? cur.slice(1) : cur;
      const used = new Set(kept.map((t) => t.slot));
      const slot = [0, 1, 2, 3].find((i) => !used.has(i)) ?? 0;
      return [...kept, { skill, slot }];
    });
  const removeTrend = (skill: string) => setTrendSlots((cur) => (cur.length > 1 ? cur.filter((t) => t.skill !== skill) : cur));

  const overview = useApi(() => get<Overview>("/api/overview", { days }), [days]);
  const taxonomy = useApi(() => get<Taxonomy>("/api/taxonomy"), []);
  const skills = useApi(
    () => get<SkillCount[]>("/api/skills/top", { days, seniority: level, category: category || undefined, limit: 15 }),
    [days, level, category],
  );
  const trends = useApi(() => get<Trends>("/api/skills/trends", { skills: trendSkills.join(","), weeks: 12 }), [trendSkills.join(",")]);
  const salary = useApi(() => get<SalaryBySkill[]>("/api/salary/by-skill", { days, min_jobs: 5 }), [days]);
  const locations = useApi(() => get<LocationCount[]>("/api/locations", { days }), [days]);

  const labels = taxonomy.data?.categories ?? {};
  const colorSlots = useMemo(() => new Map(trendSlots.map((t) => [t.skill, SERIES[t.slot]])), [trendSlots]);
  const [pick, setPick] = useState("");

  const o = overview.data;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>What Canadian tech employers are hiring for</h1>
          <p>Live analysis of software, data and cloud job postings across Canada: in-demand skills, how demand is shifting, and what each skill pays.</p>
        </div>
        <div className="seg" role="group" aria-label="Time window">
          {WINDOWS.map((w) => (
            <button key={w.label} className={days === w.days ? "on" : ""} onClick={() => setDays(w.days)}>{w.label}</button>
          ))}
        </div>
      </div>

      <DemoBanner sources={o?.sources} />
      {overview.error && <ErrorNote error={overview.error} />}

      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <div className="card kpi">
          <div className="label">Job postings analysed</div>
          <div className="value">{o ? o.total_jobs.toLocaleString() : "..."}</div>
          <div className="hint">{o ? `${o.companies.toLocaleString()} companies` : ""}</div>
        </div>
        <div className="card kpi">
          <div className="label">New in the last 7 days</div>
          <div className="value">{o ? o.new_last_7_days.toLocaleString() : "..."}</div>
          <div className="hint">{o?.last_ingest ? `Last refresh ${new Date(o.last_ingest.at + "Z").toLocaleDateString("en-CA", { month: "short", day: "numeric" })}` : ""}</div>
        </div>
        <div className="card kpi">
          <div className="label">Median advertised salary</div>
          <div className="value">{o ? fmtMoney(o.median_salary) : "..."}</div>
          <div className="hint">{o ? `from ${o.salaried_jobs.toLocaleString()} postings with pay listed` : ""}</div>
        </div>
        <div className="card kpi">
          <div className="label">Entry-level / new grad</div>
          <div className="value">{o ? fmtPct(o.entry_level_share) : "..."}</div>
          <div className="hint">{o ? `${fmtPct(o.remote_share)} of postings are remote` : ""}</div>
        </div>
      </div>

      <div className="grid grid-3-1" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-head">
            <div>
              <h2>Most requested skills</h2>
              <div className="sub">Share of postings that mention each skill</div>
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <select className="input" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Skill category">
                <option value="">All categories</option>
                {Object.entries(labels).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
              <div className="seg" role="group" aria-label="Seniority">
                {LEVELS.map((l) => (
                  <button key={l.label} className={level === l.value ? "on" : ""} onClick={() => setLevel(l.value)}>{l.label}</button>
                ))}
              </div>
            </div>
          </div>
          {skills.loading && !skills.data ? <Loading /> : skills.error ? <ErrorNote error={skills.error} /> : <SkillBars data={skills.data ?? []} labels={labels} />}
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h2>Where the jobs are</h2>
              <div className="sub">Postings by province</div>
            </div>
          </div>
          {locations.data ? (
            <ResponsiveContainer width="100%" height={Math.max(160, locations.data.length * 30)}>
              <BarChart data={locations.data} layout="vertical" margin={{ left: 0, right: 36 }} barCategoryGap={2}>
                <XAxis type="number" hide />
                <YAxis type="category" dataKey="location" width={70} tickLine={false} axisLine={false} tick={{ fill: "var(--text-secondary)", fontSize: 12 }} />
                <Tooltip
                  cursor={{ fill: "rgba(255,255,255,0.04)" }}
                  content={({ active, payload }) =>
                    active && payload?.length ? (
                      <TooltipBox title={String((payload[0].payload as LocationCount).location)} rows={[{ name: "Postings", value: String(payload[0].value) }]} />
                    ) : null
                  }
                />
                <Bar dataKey="jobs" fill={SERIES[0]} radius={[0, 4, 4, 0]} maxBarSize={16} label={{ position: "right", fill: "var(--text-secondary)", fontSize: 11 }} />
              </BarChart>
            </ResponsiveContainer>
          ) : locations.error ? <ErrorNote error={locations.error} /> : <Loading />}
        </div>
      </div>

      <div className="grid grid-2">
        <div className="card">
          <div className="card-head">
            <div>
              <h2>Skill demand over time</h2>
              <div className="sub">Last 12 weeks, compare up to 4 skills</div>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const name = taxonomy.data?.skills.find((s) => s.name.toLowerCase() === pick.trim().toLowerCase())?.name;
                if (name && !trendSkills.includes(name)) addTrend(name);
                setPick("");
              }}
              style={{ display: "flex", gap: 6 }}
            >
              <input className="input" list="skill-list" placeholder="Add a skill" value={pick} onChange={(e) => setPick(e.target.value)} style={{ width: 140 }} />
              <datalist id="skill-list">{taxonomy.data?.skills.map((s) => <option key={s.name} value={s.name} />)}</datalist>
            </form>
          </div>
          <div className="chips" style={{ marginBottom: 10 }}>
            {trendSkills.map((s) => (
              <button key={s} className="chip" onClick={() => removeTrend(s)} title="Remove" style={{ cursor: "pointer" }}>
                <span className="dot" style={{ background: colorSlots.get(s) }} />
                {s} ×
              </button>
            ))}
          </div>
          {trends.data ? <TrendChart data={trends.data} colorOf={(s) => colorSlots.get(s) ?? SERIES[0]} /> : trends.error ? <ErrorNote error={trends.error} /> : <Loading />}
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h2>Best-paying skills</h2>
              <div className="sub">Advertised salary ranges by skill</div>
            </div>
          </div>
          {salary.data ? <SalaryRanges data={salary.data.slice(0, 12)} /> : salary.error ? <ErrorNote error={salary.error} /> : <Loading />}
        </div>
      </div>
    </>
  );
}
