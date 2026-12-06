"use client";

type Row = { name: string; value: string; color?: string };

export function TooltipBox({ title, rows }: { title: string; rows: Row[] }) {
  return (
    <div className="tooltip">
      <div className="t">{title}</div>
      {rows.map((r) => (
        <div className="r" key={r.name}>
          {r.color && <i style={{ width: 8, height: 8, borderRadius: 2, background: r.color, display: "inline-block" }} />}
          {r.name}
          <b>{r.value}</b>
        </div>
      ))}
    </div>
  );
}
