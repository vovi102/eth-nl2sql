"use client";

import { useState } from "react";
import type { Grid } from "@/lib/chart";
import { formatCell } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { ChartTooltip, CHAR_W, labelStep, seriesColor, TICK, TipRow, TipTitle, useWidth, valueAxis } from "./common";

const MAX_END_LABELS = 4;

/** Lines over a time or number axis, one per series; a crosshair finds the x. */
export function LineChart({ grid, rows, measure, label }: { grid: Grid; rows: Cell[][]; measure: number; label: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const all = grid.series.flatMap((s) => s.values.filter((v): v is number => v !== null));
  const axis = valueAxis(all, true);
  const multi = grid.series.length > 1;

  // Direct end labels for up to 4 series, unless two would collide (then the legend carries them).
  const endName = (s: Grid["series"][number]) => (multi ? s.name : axis.format(lastValue(s.values) ?? 0));
  const labelW = Math.max(0, ...grid.series.map((s) => endName(s).length)) * CHAR_W;

  const height = 260;
  const m = { top: 18, right: 18, bottom: 26, left: axis.width + 12 };
  const ends = multi && grid.series.length <= MAX_END_LABELS;
  if (ends) m.right = labelW + 14;
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const p0 = grid.xs[0].pos!;
  const p1 = grid.xs[grid.xs.length - 1].pos!;
  const xs = grid.xs.map((p) => m.left + (p1 === p0 ? innerW / 2 : ((p.pos! - p0) / (p1 - p0)) * innerW));
  const y = (v: number) => m.top + (1 - (v - axis.min) / (axis.max - axis.min)) * innerH;
  const base = y(Math.max(axis.min, Math.min(0, axis.max)));

  const endYs = grid.series.map((s) => {
    const v = lastValue(s.values);
    return v === null ? null : y(v);
  });
  const sortedEnds = endYs.filter((v): v is number => v !== null).sort((a, b) => a - b);
  const endsFit = ends && sortedEnds.every((v, i) => i === 0 || v - sortedEnds[i - 1] >= 13);

  const every = labelStep(grid.xs.length, innerW, Math.max(...grid.xs.map((p) => p.label.length)) * CHAR_W + 16);

  function nearest(px: number): number {
    let best = 0;
    xs.forEach((x, i) => {
      if (Math.abs(x - px) < Math.abs(xs[best] - px)) best = i;
    });
    return best;
  }

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Biểu đồ đường ${label}, ${grid.series.length} đường, ${grid.xs.length} điểm`}
        tabIndex={0}
        className="block rounded outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
        onPointerMove={(e) => setHover(nearest(e.clientX - e.currentTarget.getBoundingClientRect().left))}
        onPointerLeave={() => setHover(null)}
        onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const step = e.key === "ArrowLeft" ? -1 : 1;
          setHover((h) => Math.min(grid.xs.length - 1, Math.max(0, (h ?? (step > 0 ? -1 : grid.xs.length)) + step)));
        }}
      >
        {axis.ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeWidth={1} />
            <text x={m.left - 8} y={y(t)} dy="0.32em" textAnchor="end" className={TICK}>
              {axis.format(t)}
            </text>
          </g>
        ))}
        {grid.xs.map((p, i) =>
          i % every === 0 ? (
            <text key={i} x={xs[i]} y={height - 8} textAnchor="middle" className={TICK}>
              {p.label}
            </text>
          ) : null,
        )}
        {grid.series.map((s) => {
          const runs = runsOf(s.values);
          const d = runs.map((r) => r.map((i, k) => `${k ? "L" : "M"}${xs[i]},${y(s.values[i]!)}`).join("")).join("");
          const area = runs
            .map((r) => `M${xs[r[0]]},${base}` + r.map((i) => `L${xs[i]},${y(s.values[i]!)}`).join("") + `L${xs[r[r.length - 1]]},${base}Z`)
            .join("");
          const lone = runs.filter((r) => r.length === 1).map((r) => r[0]); // a point with no neighbour still shows
          return (
            <g key={s.key}>
              {!multi && <path d={area} fill={seriesColor(s.slot)} fillOpacity={0.1} />}
              <path d={d} fill="none" stroke={seriesColor(s.slot)} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
              {lone.map((i) => (
                <circle key={i} cx={xs[i]} cy={y(s.values[i]!)} r={3} fill={seriesColor(s.slot)} />
              ))}
            </g>
          );
        })}
        {hover !== null && (
          <line x1={xs[hover]} x2={xs[hover]} y1={m.top} y2={m.top + innerH} stroke="var(--border-strong)" strokeWidth={1} />
        )}
        {grid.series.map((s, si) => {
          const i = hover ?? lastIndex(s.values);
          const v = i === null ? null : s.values[i];
          if (i === null || v === null) return null;
          if (hover === null && multi && !endsFit) return null;
          return (
            <g key={s.key}>
              <circle cx={xs[i]} cy={y(v)} r={4} fill={seriesColor(s.slot)} stroke="var(--surface)" strokeWidth={2} />
              {hover === null && (
                <text
                  x={multi ? xs[i] + 8 : xs[i] - 8}
                  y={multi ? endYs[si]! : y(v) < m.top + 12 ? y(v) + 16 : y(v) - 10}
                  dy={multi ? "0.32em" : undefined}
                  textAnchor={multi ? "start" : "end"}
                  stroke="var(--surface)"
                  strokeWidth={3}
                  paintOrder="stroke"
                  className={multi ? "fill-text font-mono text-[11px]" : "fill-text text-[11px] font-medium tabular-nums"}
                >
                  {endName(s)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      {hover !== null && (
        <ChartTooltip left={xs[hover]} top={m.top + innerH / 2} width={width}>
          <TipTitle>{grid.xs[hover].title}</TipTitle>
          {grid.series.map((s) => {
            const row = s.rows[hover];
            return (
              <TipRow
                key={s.key}
                color={multi ? seriesColor(s.slot) : undefined}
                name={s.name}
                value={row === null ? "–" : formatCell(rows[row][measure])}
              />
            );
          })}
        </ChartTooltip>
      )}
    </div>
  );
}

function runsOf(values: (number | null)[]): number[][] {
  const runs: number[][] = [];
  values.forEach((v, i) => {
    if (v === null) return;
    if (i === 0 || values[i - 1] === null) runs.push([]);
    runs[runs.length - 1].push(i);
  });
  return runs;
}

function lastIndex(values: (number | null)[]): number | null {
  for (let i = values.length - 1; i >= 0; i--) if (values[i] !== null) return i;
  return null;
}

function lastValue(values: (number | null)[]): number | null {
  const i = lastIndex(values);
  return i === null ? null : values[i];
}
