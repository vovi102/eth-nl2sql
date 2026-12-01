"use client";

import { useState } from "react";
import { toNumber } from "@/lib/chart";
import { formatCell } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { ChartTooltip, seriesColor, TICK, TipRow, TipTitle, useWidth, valueAxis } from "./common";

const HIT = 24; // the pointer only has to come this close to a dot

/** One dot per row: one number across, another up. */
export function ScatterChart({
  rows,
  columns,
  xCol,
  yCol,
  labelCol,
}: {
  rows: Cell[][];
  columns: string[];
  xCol: number;
  yCol: number;
  labelCol: number | null;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const points = rows
    .map((r, i) => ({ i, x: toNumber(r[xCol]), y: toNumber(r[yCol]) }))
    .filter((p): p is { i: number; x: number; y: number } => p.x !== null && p.y !== null);
  const ax = valueAxis(points.map((p) => p.x), false);
  const ay = valueAxis(points.map((p) => p.y), false);

  const height = 280;
  const m = { top: 14, right: 16, bottom: 40, left: ay.width + 12 };
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const sx = (v: number) => m.left + ((v - ax.min) / (ax.max - ax.min)) * innerW;
  const sy = (v: number) => m.top + (1 - (v - ay.min) / (ay.max - ay.min)) * innerH;

  function nearest(px: number, py: number): number | null {
    let best: number | null = null;
    let dist = HIT * HIT;
    points.forEach((p, k) => {
      const d = (sx(p.x) - px) ** 2 + (sy(p.y) - py) ** 2;
      if (d <= dist) {
        dist = d;
        best = k;
      }
    });
    return best;
  }

  const h = hover === null ? null : points[hover];
  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Biểu đồ phân tán ${columns[yCol]} theo ${columns[xCol]}, ${points.length} điểm`}
        tabIndex={0}
        className="block rounded outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          setHover(nearest(e.clientX - r.left, e.clientY - r.top));
        }}
        onPointerLeave={() => setHover(null)}
        onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const step = e.key === "ArrowLeft" ? -1 : 1;
          setHover((k) => Math.min(points.length - 1, Math.max(0, (k ?? (step > 0 ? -1 : points.length)) + step)));
        }}
      >
        {ay.ticks.map((t) => (
          <g key={`y${t}`}>
            <line x1={m.left} x2={width - m.right} y1={sy(t)} y2={sy(t)} stroke="var(--border)" strokeWidth={1} />
            <text x={m.left - 8} y={sy(t)} dy="0.32em" textAnchor="end" className={TICK}>
              {ay.format(t)}
            </text>
          </g>
        ))}
        {ax.ticks.map((t) => (
          <g key={`x${t}`}>
            <line x1={sx(t)} x2={sx(t)} y1={m.top} y2={m.top + innerH} stroke="var(--border)" strokeWidth={1} />
            <text x={sx(t)} y={m.top + innerH + 16} textAnchor="middle" className={TICK}>
              {ax.format(t)}
            </text>
          </g>
        ))}
        <text x={m.left + innerW} y={height - 4} textAnchor="end" className="fill-muted text-[11px]">
          {columns[xCol]} →
        </text>
        {points.map((p, k) => (
          <circle
            key={p.i}
            cx={sx(p.x)}
            cy={sy(p.y)}
            r={hover === k ? 5 : 4}
            fill={seriesColor(-1)}
            fillOpacity={hover === null || hover === k ? 0.85 : 0.35}
            stroke="var(--surface)"
            strokeWidth={2}
          />
        ))}
      </svg>
      {h && (
        <ChartTooltip left={sx(h.x)} top={sy(h.y)} width={width}>
          {labelCol !== null && <TipTitle>{formatCell(rows[h.i][labelCol])}</TipTitle>}
          <TipRow name={columns[yCol]} value={formatCell(rows[h.i][yCol])} />
          <TipRow name={columns[xCol]} value={formatCell(rows[h.i][xCol])} />
        </ChartTooltip>
      )}
    </div>
  );
}
