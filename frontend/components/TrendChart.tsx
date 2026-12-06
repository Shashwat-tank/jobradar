"use client";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Trends } from "@/lib/api";
import { fmtPct } from "@/lib/api";
import { SERIES } from "@/lib/colors";
import { TooltipBox } from "./ChartTooltip";

const fmtWeek = (w: string) => new Date(w + "T00:00:00").toLocaleDateString("en-CA", { month: "short", day: "numeric" });

/** `colorOf` keeps a skill's color stable no matter which other skills are picked. */
export default function TrendChart({ data, colorOf }: { data: Trends; colorOf: (skill: string) => string }) {
  const skills = Object.keys(data.series);
  const rows = data.weeks.map((w, i) => ({
    week: w,
    jobs: data.jobs_per_week[i],
    ...Object.fromEntries(skills.map((s) => [s, data.series[s][i]])),
  }));
  if (!rows.length) return <div className="notice">No postings in this window yet.</div>;
  return (
    <div>
      <div className="legend" style={{ marginBottom: 10 }}>
        {skills.map((s) => (
          <span key={s}>
            <i style={{ background: colorOf(s), height: 3, width: 14 }} />
            {s}
          </span>
        ))}
      </div>
      <ResponsiveContainer width="100%" height={260}>
        <LineChart data={rows} margin={{ left: 0, right: 16, top: 8, bottom: 0 }}>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis dataKey="week" tickFormatter={fmtWeek} tick={{ fill: "var(--text-secondary)", fontSize: 11 }} tickLine={false} axisLine={{ stroke: "var(--grid)" }} minTickGap={24} />
          <YAxis tickFormatter={(v) => fmtPct(v)} tick={{ fill: "var(--text-secondary)", fontSize: 11 }} tickLine={false} axisLine={false} width={44} />
          <Tooltip
            cursor={{ stroke: "var(--text-muted)", strokeDasharray: "3 3" }}
            content={({ active, payload, label }) => {
              if (!active || !payload?.length) return null;
              const row = payload[0].payload as { jobs: number };
              return (
                <TooltipBox
                  title={`Week of ${fmtWeek(String(label))} · ${row.jobs} jobs`}
                  rows={payload.map((p) => ({ name: String(p.dataKey), value: fmtPct(Number(p.value), 1), color: colorOf(String(p.dataKey)) }))}
                />
              );
            }}
          />
          {skills.map((s) => (
            <Line key={s} type="monotone" dataKey={s} stroke={colorOf(s)} strokeWidth={2} dot={false} activeDot={{ r: 4, stroke: "var(--surface-1)", strokeWidth: 2 }} />
          ))}
        </LineChart>
      </ResponsiveContainer>
      <p className="small muted" style={{ marginTop: 6 }}>Share of that week&apos;s postings that mention each skill.</p>
    </div>
  );
}

export { SERIES };
