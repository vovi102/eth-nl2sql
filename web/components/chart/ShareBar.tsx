"use client";

import { useState } from "react";
import { formatPercentShare, MAX_SHARE_PARTS, type Grid } from "@/lib/chart";
import { formatCell } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { ChartNote, ChartTooltip, seriesColor, TipRow, TipTitle, useWidth } from "./common";

const HEIGHT = 28;
const GAP = 2;
const OTHER = "var(--faint)";

interface Part {
  name: string;
  title: string;
  value: number;
  cell: Cell | null; // the exact value, when the part is one row
  color: string;
  count: number; // rows in the part
}

/** One whole split into its parts: the largest 7 and "Khác", in a tall segmented bar. */
export function ShareBar({ grid, rows, measure, label }: { grid: Grid; rows: Cell[][]; measure: number; label: string }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const s = grid.series[0];
  const items = grid.xs
    .map((p, i) => ({ p, v: s.values[i], row: s.rows[i] }))
    .filter((it): it is { p: typeof it.p; v: number; row: number } => it.v !== null && it.row !== null);
  if (items.some((it) => it.v < 0)) return <ChartNote>Có giá trị âm nên không chia được thành tỷ lệ.</ChartNote>;
  const total = items.reduce((sum, it) => sum + it.v, 0);
  if (total <= 0) return <ChartNote>Tổng bằng 0 nên không chia được thành tỷ lệ.</ChartNote>;

  const sorted = [...items].sort((a, b) => b.v - a.v);
  const keep = sorted.length > MAX_SHARE_PARTS ? MAX_SHARE_PARTS - 1 : sorted.length;
  const parts: Part[] = sorted.slice(0, keep).map((it, i) => ({
    name: it.p.label,
    title: it.p.title,
    value: it.v,
    cell: rows[it.row][measure],
    color: seriesColor(i),
    count: 1,
  }));
  const rest = sorted.slice(keep);
  if (rest.length) {
    parts.push({ name: `Khác (${rest.length})`, title: `${rest.length} dòng còn lại`, value: rest.reduce((sum, it) => sum + it.v, 0), cell: null, color: OTHER, count: rest.length });
  }

  const drawn = parts.filter((p) => p.value > 0);
  const room = width - GAP * (drawn.length - 1);
  let x = 0;
  const blocks = parts.map((p) => {
    if (p.value <= 0) return null;
    const w = Math.max(1, (p.value / total) * room);
    const b = { x, w };
    x += w + GAP;
    return b;
  });

  return (
    <div ref={ref} className="relative">
      <svg width={width} height={HEIGHT} role="img" aria-label={`Tỷ lệ ${label} trên tổng, ${parts.length} phần`} className="block" onPointerLeave={() => setHover(null)}>
        {parts.map((p, i) => {
          const b = blocks[i];
          if (!b) return null;
          const show = () => setHover(i);
          return (
            <rect
              key={i}
              x={b.x}
              y={0}
              width={b.w}
              height={HEIGHT}
              rx={Math.min(4, b.w / 2)}
              fill={p.color}
              fillOpacity={hover === null || hover === i ? 1 : 0.55}
              tabIndex={0}
              role="img"
              aria-label={`${p.title}: ${formatValue(p)}, ${formatPercentShare(p.value / total)}`}
              className="outline-none"
              onPointerMove={show}
              onFocus={show}
              onBlur={() => setHover(null)}
            />
          );
        })}
      </svg>
      {hover !== null && blocks[hover] && (
        <ChartTooltip left={blocks[hover]!.x + blocks[hover]!.w / 2} top={HEIGHT + 30} width={width}>
          <TipTitle>{parts[hover].title}</TipTitle>
          <TipRow name={label} value={formatValue(parts[hover])} />
          <TipRow name="trên tổng" value={formatPercentShare(parts[hover].value / total)} />
        </ChartTooltip>
      )}
      <table className="mt-3 w-full text-xs">
        <tbody>
          {parts.map((p, i) => (
            <tr
              key={i}
              className={`border-b border-border/60 last:border-0 ${hover === i ? "bg-accent-soft/60" : ""}`}
              onPointerEnter={() => setHover(i)}
              onPointerLeave={() => setHover(null)}
            >
              <td className="w-4 py-1 pr-2">
                <span className="block size-2.5 rounded-sm" style={{ background: p.color }} />
              </td>
              <td className="py-1 font-mono text-[11px] text-text" title={p.title}>
                {p.name}
              </td>
              <td className="py-1 text-right tabular-nums text-muted">{formatValue(p)}</td>
              <td className="w-16 py-1 text-right font-medium tabular-nums text-text">{formatPercentShare(p.value / total)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td />
            <td className="pt-1 text-muted">Tổng</td>
            <td className="pt-1 text-right tabular-nums text-muted">{formatCell(total)}</td>
            <td className="pt-1 text-right tabular-nums text-muted">100%</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

function formatValue(p: Part): string {
  return p.cell !== null ? formatCell(p.cell) : formatCell(p.value);
}
