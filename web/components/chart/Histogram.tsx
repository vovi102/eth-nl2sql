"use client";

import { useState } from "react";
import { histogram, toNumber } from "@/lib/chart";
import { formatCount } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { barPath, ChartNote, ChartTooltip, seriesColor, TICK, TipRow, TipTitle, useWidth, valueAxis } from "./common";

const GAP = 2;

/** How the values of one numeric column spread: rows counted in equal-width bins. */
export function Histogram({ rows, measure, label }: { rows: Cell[][]; measure: number; label: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const values = rows.map((r) => toNumber(r[measure])).filter((v): v is number => v !== null);
  const bins = histogram(values);
  if (bins.length === 0) return <ChartNote>Cột này không có giá trị số nào.</ChartNote>;

  const counts = valueAxis(bins.map((b) => b.count), true, 4);
  const edges = valueAxis([bins[0].lo, bins[bins.length - 1].hi], false, 1); // only for the format
  const height = 240;
  const m = { top: 14, right: 16, bottom: 26, left: counts.width + 12 };
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const band = innerW / bins.length;
  const y = (v: number) => m.top + (1 - (v - counts.min) / (counts.max - counts.min)) * innerH;
  const base = y(0);
  const every = Math.max(1, Math.ceil(bins.length / Math.max(2, Math.floor(innerW / 56))));
  // Whole numbers: "5" or "5 – 9" (hi is excluded); other numbers: "0,5 – 1".
  const range = (i: number) => {
    const { lo, hi, whole } = bins[i];
    const top = whole ? hi - 1 : hi;
    return top <= lo ? edges.format(lo) : `${edges.format(lo)} – ${edges.format(top)}`;
  };

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Phân phối ${label}: ${values.length} giá trị trong ${bins.length} khoảng`}
        className="block"
        onPointerLeave={() => setHover(null)}
      >
        {counts.ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeWidth={1} />
            <text x={m.left - 8} y={y(t)} dy="0.32em" textAnchor="end" className={TICK}>
              {counts.format(t)}
            </text>
          </g>
        ))}
        {bins.map((b, i) => {
          const x0 = m.left + band * i + GAP / 2;
          const show = () => setHover(i);
          return (
            <g key={i} tabIndex={0} role="img" aria-label={`${range(i)}: ${b.count} dòng`} className="outline-none" onPointerMove={show} onFocus={show} onBlur={() => setHover(null)}>
              <rect x={m.left + band * i} y={m.top} width={band} height={innerH} fill="transparent" />
              {b.count > 0 && (
                <path
                  d={barPath("up", base, y(b.count), x0, Math.max(1, band - GAP))}
                  fill={seriesColor(-1)}
                  fillOpacity={hover === null || hover === i ? 1 : 0.6}
                />
              )}
            </g>
          );
        })}
        {[...bins.map((b) => b.lo), bins[bins.length - 1].hi].map((e, i) =>
          i % every === 0 ? (
            <text key={i} x={m.left + band * i} y={height - 8} textAnchor="middle" className={TICK}>
              {edges.format(e)}
            </text>
          ) : null,
        )}
        <line x1={m.left} x2={width - m.right} y1={base} y2={base} stroke="var(--border-strong)" strokeWidth={1} />
      </svg>
      {hover !== null && (
        <ChartTooltip left={m.left + band * hover + band / 2} top={y(bins[hover].count / 2)} width={width}>
          <TipTitle>{range(hover)}</TipTitle>
          <TipRow name="dòng" value={formatCount(bins[hover].count)} />
          <TipRow name="trên tổng" value={`${((bins[hover].count / values.length) * 100).toFixed(1).replace(".", ",")}%`} />
        </ChartTooltip>
      )}
    </div>
  );
}
