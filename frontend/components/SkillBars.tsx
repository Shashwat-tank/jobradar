"use client";
import Link from "next/link";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { SkillCount } from "@/lib/api";
import { fmtPct } from "@/lib/api";
import { CATEGORY_COLORS, categoryColor } from "@/lib/colors";
import { TooltipBox } from "./ChartTooltip";

export default function SkillBars({ data, labels }: { data: SkillCount[]; labels: Record<string, string> }) {
  const present = Array.from(new Set(data.map((d) => d.category)));
  const height = Math.max(160, data.length * 26 + 20);
  return (
    <div>
      <div className="legend" style={{ marginBottom: 10 }}>
        {Object.keys(CATEGORY_COLORS)
          .filter((c) => present.includes(c))
          .map((c) => (
            <span key={c}>
              <i style={{ background: categoryColor(c) }} />
              {labels[c] ?? c}
            </span>
          ))}
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} layout="vertical" margin={{ left: 8, right: 44, top: 0, bottom: 0 }} barCategoryGap={2}>
          <XAxis type="number" hide domain={[0, "dataMax"]} />
          <YAxis
            type="category"
            dataKey="skill"
            width={120}
            tickLine={false}
            axisLine={false}
            tick={{ fill: "var(--text-secondary)", fontSize: 12 }}
          />
          <Tooltip
            cursor={{ fill: "rgba(255,255,255,0.04)" }}
            content={({ active, payload }) => {
              if (!active || !payload?.length) return null;
              const d = payload[0].payload as SkillCount;
              return (
                <TooltipBox
                  title={d.skill}
                  rows={[
                    { name: "Jobs mentioning it", value: d.jobs.toLocaleString() },
                    { name: "Share of postings", value: fmtPct(d.share, 1) },
                    { name: labels[d.category] ?? d.category, value: "", color: categoryColor(d.category) },
                  ]}
                />
              );
            }}
          />
          <Bar
            dataKey="share"
            radius={[0, 4, 4, 0]}
            maxBarSize={16}
            label={{ position: "right", fill: "var(--text-secondary)", fontSize: 11, formatter: (v: unknown) => fmtPct(Number(v)) }}
          >
            {data.map((d) => (
              <Cell key={d.skill} fill={categoryColor(d.category)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <details>
        <summary>Show as table</summary>
        <table className="data">
          <thead>
            <tr><th>Skill</th><th>Category</th><th>Jobs</th><th>Share</th></tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.skill}>
                <td><Link href={`/skills/${encodeURIComponent(d.skill)}`}>{d.skill}</Link></td>
                <td>{labels[d.category] ?? d.category}</td>
                <td>{d.jobs}</td>
                <td>{fmtPct(d.share, 1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}
