"use client";
import Link from "next/link";
import { useState } from "react";
import type { SalaryBySkill } from "@/lib/api";
import { fmtK, fmtMoney } from "@/lib/api";
import { categoryColor } from "@/lib/colors";

/** Interquartile range (p25 to p75) as a band, with the median as a dot. */
export default function SalaryRanges({ data }: { data: SalaryBySkill[] }) {
  const [hover, setHover] = useState<string | null>(null);
  if (!data.length) return <div className="notice">Not enough postings with salaries yet.</div>;
  const min = Math.min(...data.map((d) => d.p25)) * 0.9;
  const max = Math.max(...data.map((d) => d.p75)) * 1.05;
  const x = (v: number) => ((v - min) / (max - min)) * 100;
  return (
    <div>
      {data.map((d) => (
        <div
          key={d.skill}
          onMouseEnter={() => setHover(d.skill)}
          onMouseLeave={() => setHover(null)}
          style={{ display: "grid", gridTemplateColumns: "120px 1fr 64px", alignItems: "center", gap: 10, padding: "5px 0", position: "relative" }}
        >
          <Link href={`/skills/${encodeURIComponent(d.skill)}`} className="small muted" style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
            {d.skill}
          </Link>
          <div style={{ position: "relative", height: 14 }}>
            <div style={{ position: "absolute", top: 6, left: 0, right: 0, height: 2, background: "var(--grid)" }} />
            <div
              style={{
                position: "absolute", top: 3, height: 8, borderRadius: 4,
                left: `${x(d.p25)}%`, width: `${Math.max(x(d.p75) - x(d.p25), 1)}%`,
                background: categoryColor(d.category), opacity: hover && hover !== d.skill ? 0.35 : 0.55,
              }}
            />
            <div
              style={{
                position: "absolute", top: 1, width: 12, height: 12, borderRadius: "50%", marginLeft: -6,
                left: `${x(d.median)}%`, background: categoryColor(d.category), border: "2px solid var(--surface-1)",
              }}
            />
          </div>
          <span className="small" style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{fmtK(d.median)}</span>
          {hover === d.skill && (
            <div className="tooltip" style={{ position: "absolute", right: 70, top: -44, zIndex: 5, pointerEvents: "none" }}>
              <div className="t">{d.skill} · {d.jobs} salaried jobs</div>
              <div className="r">Middle 50%<b>{fmtMoney(d.p25)} to {fmtMoney(d.p75)}</b></div>
              <div className="r">Median<b>{fmtMoney(d.median)}</b></div>
            </div>
          )}
        </div>
      ))}
      <div style={{ display: "grid", gridTemplateColumns: "120px 1fr 64px", gap: 10 }}>
        <span />
        <div className="small" style={{ display: "flex", justifyContent: "space-between", color: "var(--text-muted)" }}>
          <span>{fmtK(min)}</span>
          <span>{fmtK((min + max) / 2)}</span>
          <span>{fmtK(max)}</span>
        </div>
      </div>
      <p className="small muted" style={{ marginTop: 8 }}>Band = middle 50% of advertised salaries (CAD/year), dot = median.</p>
    </div>
  );
}
