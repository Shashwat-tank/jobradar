"use client";
import { useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { TooltipBox } from "@/components/ChartTooltip";
import { ErrorNote, Loading } from "@/components/Status";
import type { ModelInfo, Taxonomy } from "@/lib/api";
import { fmtMoney, get, post, SENIORITY_LABELS } from "@/lib/api";
import { SERIES } from "@/lib/colors";
import { useApi } from "@/lib/useApi";

type Prediction = { predicted_salary: number; model_mae: number | null };
const PROVINCES = ["AB", "BC", "ON", "QC", "MB", "SK", "NS", "NB", "NL", "PE"];

export default function SalaryPage() {
  const model = useApi(() => get<ModelInfo>("/api/model"), []);
  const taxonomy = useApi(() => get<Taxonomy>("/api/taxonomy"), []);
  const [title, setTitle] = useState("Software Developer");
  const [seniority, setSeniority] = useState("entry");
  const [province, setProvince] = useState("AB");
  const [remote, setRemote] = useState(false);
  const [skills, setSkills] = useState<string[]>(["Python", "React", "SQL", "AWS"]);
  const [pick, setPick] = useState("");
  const [pred, setPred] = useState<Prediction | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const predict = async () => {
    setBusy(true);
    setError(null);
    try {
      setPred(await post<Prediction>("/api/salary/predict", { title, skills, seniority, province: province || null, remote }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const m = model.data;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Salary prediction model</h1>
          <p>
            A ridge regression trained every day on postings that list a salary. It learns from the job title, the skills, seniority and location.
            Use it to see what a role is likely to pay, and which skills move the number.
          </p>
        </div>
      </div>

      <div className="grid grid-2" style={{ alignItems: "start", marginBottom: 16 }}>
        <div className="card">
          <h2 style={{ marginBottom: 14 }}>Estimate a salary</h2>
          <div className="grid" style={{ gap: 12 }}>
            <label className="small muted">Job title
              <input className="input" style={{ width: "100%", marginTop: 4 }} value={title} onChange={(e) => setTitle(e.target.value)} />
            </label>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <label className="small muted" style={{ flex: 1 }}>Level
                <select className="input" style={{ width: "100%", marginTop: 4 }} value={seniority} onChange={(e) => setSeniority(e.target.value)}>
                  {Object.entries(SENIORITY_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                </select>
              </label>
              <label className="small muted" style={{ flex: 1 }}>Province
                <select className="input" style={{ width: "100%", marginTop: 4 }} value={province} onChange={(e) => setProvince(e.target.value)}>
                  <option value="">Remote / other</option>
                  {PROVINCES.map((p) => <option key={p} value={p}>{p}</option>)}
                </select>
              </label>
              <label className="small muted" style={{ display: "flex", alignItems: "flex-end", gap: 6, paddingBottom: 8 }}>
                <input type="checkbox" checked={remote} onChange={(e) => setRemote(e.target.checked)} /> Remote
              </label>
            </div>
            <div>
              <div className="small muted" style={{ marginBottom: 6 }}>Skills</div>
              <div className="chips" style={{ marginBottom: 8 }}>
                {skills.map((s) => (
                  <button key={s} className="chip" style={{ cursor: "pointer" }} onClick={() => setSkills(skills.filter((x) => x !== s))}>{s} ×</button>
                ))}
              </div>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const name = taxonomy.data?.skills.find((s) => s.name.toLowerCase() === pick.trim().toLowerCase())?.name;
                  if (name && !skills.includes(name)) setSkills([...skills, name]);
                  setPick("");
                }}
              >
                <input className="input" list="salary-skills" placeholder="Add a skill and press Enter" value={pick} onChange={(e) => setPick(e.target.value)} style={{ width: "100%" }} />
                <datalist id="salary-skills">{taxonomy.data?.skills.map((s) => <option key={s.name} value={s.name} />)}</datalist>
              </form>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
              <button className="btn" onClick={predict} disabled={busy || !m?.trained}>{busy ? "Predicting..." : "Predict salary"}</button>
              {pred && (
                <div>
                  <div style={{ fontSize: 26, fontWeight: 700 }}>{fmtMoney(pred.predicted_salary)}</div>
                  {pred.model_mae != null && <div className="small muted">typical error ± {fmtMoney(pred.model_mae)}</div>}
                </div>
              )}
            </div>
            {error && <div className="error small">{error}</div>}
          </div>
        </div>

        <div className="card">
          <h2 style={{ marginBottom: 14 }}>How good is the model?</h2>
          {model.error ? <ErrorNote error={model.error} /> : !m ? <Loading /> : !m.trained ? (
            <div className="muted">Not trained yet. It needs at least 40 postings with salaries.</div>
          ) : (
            <>
              <div className="grid grid-2" style={{ gap: 12, marginBottom: 16 }}>
                <div className="kpi"><div className="label">Average error (MAE)</div><div className="value" style={{ fontSize: 24 }}>{fmtMoney(m.metrics.mae)}</div><div className="hint">on {m.metrics.test_rows} held-out postings</div></div>
                <div className="kpi"><div className="label">Guessing the median</div><div className="value" style={{ fontSize: 24, color: "var(--text-secondary)" }}>{fmtMoney(m.metrics.baseline_mae)}</div><div className="hint">baseline error to beat</div></div>
                <div className="kpi"><div className="label">R² (log salary)</div><div className="value" style={{ fontSize: 24 }}>{m.metrics.r2.toFixed(2)}</div><div className="hint">1.0 is a perfect fit</div></div>
                <div className="kpi"><div className="label">Trained on</div><div className="value" style={{ fontSize: 24 }}>{m.metrics.rows.toLocaleString()}</div><div className="hint">postings, {new Date(m.trained_at + "Z").toLocaleDateString("en-CA")}</div></div>
              </div>
              <h3 style={{ marginBottom: 4 }}>Skills that raise pay the most</h3>
              <div className="small muted" style={{ marginBottom: 8 }}>Model&apos;s estimated effect of having the skill, all else equal</div>
              <ResponsiveContainer width="100%" height={m.top_skills.length * 24 + 10}>
                <BarChart data={m.top_skills} layout="vertical" margin={{ left: 0, right: 44 }} barCategoryGap={2}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="skill" width={120} tickLine={false} axisLine={false} tick={{ fill: "var(--text-secondary)", fontSize: 12 }} />
                  <Tooltip
                    cursor={{ fill: "rgba(255,255,255,0.04)" }}
                    content={({ active, payload }) =>
                      active && payload?.length ? (
                        <TooltipBox title={String((payload[0].payload as { skill: string }).skill)} rows={[{ name: "Effect on predicted salary", value: `+${payload[0].value}%` }]} />
                      ) : null
                    }
                  />
                  <Bar dataKey="effect_pct" fill={SERIES[2]} radius={[0, 4, 4, 0]} maxBarSize={14} label={{ position: "right", fill: "var(--text-secondary)", fontSize: 11, formatter: (v: unknown) => `+${v}%` }} />
                </BarChart>
              </ResponsiveContainer>
            </>
          )}
        </div>
      </div>
    </>
  );
}
