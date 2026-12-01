"use client";

import { useState } from "react";
import type { Grid } from "@/lib/chart";
import { formatCell } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { barPath, ChartNote, ChartTooltip, CHAR_W, seriesColor, TICK, TipRow, TipTitle, useWidth, valueAxis } from "./common";

const TIP_LABELS = 12; // bars get their value at the tip up to this many bars
const GAP = 2;

/** Horizontal bars in the order of the result; the series of a row stacked from the baseline. */
export function BarChart({ grid, rows, measure, label }: { grid: Grid; rows: Cell[][]; measure: number; label: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const stacked = grid.series.length > 1;
  const negative = grid.series.some((s) => s.values.some((v) => v !== null && v < 0));
  const totals = grid.xs.map((_, i) => grid.series.reduce((sum, s) => sum + (s.values[i] ?? 0), 0));
  const shownTotals = stacked ? totals : grid.series[0].values.map((v) => v);
  const axis = valueAxis(shownTotals.filter((v): v is number => v !== null), true, 4);
  if (stacked && negative) return <ChartNote>Không chồng được các giá trị âm; hãy xem dạng Bảng.</ChartNote>;

  const tipLabels = grid.xs.length <= TIP_LABELS;
  const rowH = 30;
  const barH = 16;
  const labelW = Math.min(190, Math.max(...grid.xs.map((p) => p.label.length)) * CHAR_W + 12);
  const tipW = tipLabels ? Math.max(...shownTotals.map((v) => (v === null ? 1 : axis.format(v).length))) * CHAR_W + 12 : 12;
  const m = { top: 4, right: tipW, bottom: 22, left: labelW };
  const innerW = Math.max(40, width - m.left - m.right);
  const height = m.top + grid.xs.length * rowH + m.bottom;
  const x = (v: number) => m.left + ((v - axis.min) / (axis.max - axis.min)) * innerW;
  const zero = x(0);

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Biểu đồ cột ngang ${label}, ${grid.xs.length} cột${stacked ? `, ${grid.series.length} nhóm chồng` : ""}`}
        className="block"
        onPointerLeave={() => setHover(null)}
      >
        {axis.ticks.map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={m.top} y2={height - m.bottom} stroke="var(--border)" strokeWidth={1} />
            <text x={x(t)} y={height - 6} textAnchor="middle" className={TICK}>
              {axis.format(t)}
            </text>
          </g>
        ))}
        {grid.xs.map((p, i) => {
          const top = m.top + i * rowH;
          const yBar = top + (rowH - barH) / 2;
          const total = shownTotals[i];
          const show = () => setHover(i);
          const last = grid.series.reduce((l, s, si) => (s.values[i] ? si : l), -1);
          let acc = 0;
          return (
            <g
              key={p.key}
              tabIndex={0}
              role="img"
              aria-label={`${p.title}: ${total === null ? "NULL" : formatCell(total)}`}
              className="outline-none"
              onPointerMove={show}
              onFocus={show}
              onBlur={() => setHover(null)}
            >
              <rect x={0} y={top} width={width} height={rowH} fill={hover === i ? "var(--accent-soft)" : "transparent"} fillOpacity={0.6} />
              <text x={m.left - 8} y={top + rowH / 2} dy="0.32em" textAnchor="end" className="fill-text font-mono text-[11px]">
                {p.label}
              </text>
              {grid.series.map((s, si) => {
                const v = s.values[i];
                if (!v) return null;
                if (!stacked) return <path key={s.key} d={barPath(v >= 0 ? "right" : "left", zero, x(v), yBar, barH)} fill={seriesColor(s.slot)} />;
                const a = x(acc);
                acc += v;
                const b = x(acc);
                const gapBefore = acc - v > 0 ? GAP / 2 : 0;
                const gapAfter = si === last ? 0 : GAP / 2;
                return (
                  <path
                    key={s.key}
                    d={barPath("right", a + gapBefore, Math.max(a + gapBefore, b - gapAfter), yBar, barH, si === last)}
                    fill={seriesColor(s.slot)}
                  />
                );
              })}
              {tipLabels && total !== null && (
                <text
                  x={x(total) + (total < 0 ? -6 : 6)}
                  y={top + rowH / 2}
                  dy="0.32em"
                  textAnchor={total < 0 ? "end" : "start"}
                  className={TICK}
                >
                  {axis.format(total)}
                </text>
              )}
            </g>
          );
        })}
        <line x1={zero} x2={zero} y1={m.top} y2={height - m.bottom} stroke="var(--border-strong)" strokeWidth={1} />
      </svg>
      {hover !== null && (
        <ChartTooltip left={x(shownTotals[hover] ?? 0)} top={m.top + hover * rowH + rowH / 2} width={width}>
          <TipTitle>{grid.xs[hover].title}</TipTitle>
          {grid.series.map((s) => {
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
