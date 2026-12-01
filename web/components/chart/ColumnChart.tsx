"use client";

import { useState } from "react";
import type { Grid } from "@/lib/chart";
import { formatCell } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { barPath, ChartNote, ChartTooltip, CHAR_W, labelStep, seriesColor, TICK, TipRow, TipTitle, useWidth, valueAxis } from "./common";

const GAP = 2; // surface gap between stacked segments

/** Columns over the x values in order; one column per x, its series stacked from the baseline. */
export function ColumnChart({ grid, rows, measure, label }: { grid: Grid; rows: Cell[][]; measure: number; label: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const stacked = grid.series.length > 1;
  const negative = grid.series.some((s) => s.values.some((v) => v !== null && v < 0));
  const totals = grid.xs.map((_, i) => grid.series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0));
  const axis = valueAxis(stacked ? totals : grid.series[0].values.filter((v): v is number => v !== null), true);
  if (stacked && negative) return <ChartNote>Không chồng được các giá trị âm; hãy xem dạng Đường hoặc Bảng.</ChartNote>;

  const height = 260;
  const m = { top: 14, right: 12, bottom: 26, left: axis.width + 12 };
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const band = innerW / grid.xs.length;
  const thick = Math.max(2, Math.min(24, band - 2 * GAP));
  const cx = (i: number) => m.left + band * i + band / 2;
  const y = (v: number) => m.top + (1 - (v - axis.min) / (axis.max - axis.min)) * innerH;
  const zero = y(Math.max(axis.min, Math.min(0, axis.max)));
  const every = labelStep(grid.xs.length, innerW, Math.max(...grid.xs.map((p) => p.label.length)) * CHAR_W + 14);

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Biểu đồ cột ${label}, ${grid.xs.length} cột${stacked ? `, ${grid.series.length} nhóm chồng` : ""}`}
        className="block"
        onPointerLeave={() => setHover(null)}
      >
        {axis.ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeWidth={1} />
            <text x={m.left - 8} y={y(t)} dy="0.32em" textAnchor="end" className={TICK}>
              {axis.format(t)}
            </text>
          </g>
        ))}
        {grid.xs.map((p, i) => {
          const x0 = cx(i) - thick / 2;
          const show = () => setHover(i);
          let acc = 0;
          const top = grid.series.reduce((last, s, si) => (s.values[i] ? si : last), -1);
          return (
            <g
              key={p.key}
              tabIndex={0}
              role="img"
              aria-label={`${p.title}: ${stacked ? formatCell(totals[i]) : formatCell(grid.series[0].rows[i] === null ? null : rows[grid.series[0].rows[i]!][measure])}`}
              className="outline-none"
              onPointerMove={show}
              onFocus={show}
              onBlur={() => setHover(null)}
            >
              <rect x={m.left + band * i} y={m.top} width={band} height={innerH} fill={hover === i ? "var(--accent-soft)" : "transparent"} fillOpacity={0.6} />
              {grid.series.map((s, si) => {
                const v = s.values[i];
                if (!v) return null;
                if (!stacked) {
                  return <path key={s.key} d={barPath(v >= 0 ? "up" : "down", zero, y(v), x0, thick)} fill={seriesColor(s.slot)} />;
                }
                const lo = y(acc);
                acc += v;
                const hi = y(acc);
                const gapBelow = acc - v > 0 ? GAP / 2 : 0;
                const gapAbove = si === top ? 0 : GAP / 2;
                return (
                  <path
                    key={s.key}
                    d={barPath("up", lo - gapBelow, Math.min(lo - gapBelow, hi + gapAbove), x0, thick, si === top)}
                    fill={seriesColor(s.slot)}
                  />
                );
              })}
              {i % every === 0 && (
                <text x={cx(i)} y={height - 8} textAnchor="middle" className={TICK}>
                  {p.label}
                </text>
              )}
            </g>
          );
        })}
        <line x1={m.left} x2={width - m.right} y1={zero} y2={zero} stroke="var(--border-strong)" strokeWidth={1} />
      </svg>
      {hover !== null && (
        <ChartTooltip left={cx(hover)} top={m.top + innerH / 2} width={width}>
          <TipTitle>{grid.xs[hover].title}</TipTitle>
          {[...grid.series].reverse().map((s) => {
            const row = s.rows[hover];
            return (
              <TipRow
                key={s.key}
                color={stacked ? seriesColor(s.slot) : undefined}
                line={false}
                name={s.name}
                value={row === null ? "–" : formatCell(rows[row][measure])}
              />
            );
          })}
          {stacked && <TipRow name="tổng" value={formatCell(totals[hover])} />}
        </ChartTooltip>
      )}
    </div>
  );
}
