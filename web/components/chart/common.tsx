"use client";

import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { formatTick, niceTicks } from "@/lib/chart";

export const CHAR_W = 6.6; // width of one 11px character, to lay out tick labels
export const TICK = "fill-muted text-[11px] tabular-nums";

export function seriesColor(slot: number): string {
  return slot < 0 ? "var(--accent)" : `var(--series-${slot + 1})`;
}

/** Width of the chart's box, followed as the page resizes. */
export function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(640);
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const fit = (w: number) => setWidth(Math.max(280, Math.floor(w)));
    fit(el.getBoundingClientRect().width); // before the first paint, so the chart never shows at 640
    const ro = new ResizeObserver(([e]) => fit(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

/** A value axis: round ticks over the values (and zero, when `zero`). */
export function valueAxis(values: number[], zero: boolean, count = 5) {
  const lo = values.length ? Math.min(...values) : 0;
  const hi = values.length ? Math.max(...values) : 1;
  const ticks = niceTicks(zero ? Math.min(0, lo) : lo, zero ? Math.max(0, hi) : hi, count);
  const min = ticks[0];
  const max = ticks[ticks.length - 1];
  const maxAbs = Math.max(Math.abs(min), Math.abs(max));
  const width = Math.max(...ticks.map((t) => formatTick(t, maxAbs).length)) * CHAR_W;
  return { ticks, min, max, maxAbs, width, format: (v: number) => formatTick(v, maxAbs) };
}

/** Every k-th of n labels, so that they fit in `room` px at `each` px a label. */
export function labelStep(n: number, room: number, each: number): number {
  return Math.max(1, Math.ceil(n / Math.max(1, Math.floor(room / each))));
}

/** A path for a bar between v0 and v1 along one axis, 4px round at the data end only. */
export function barPath(
  dir: "up" | "down" | "right" | "left",
  base: number,
  end: number,
  start: number,
  thickness: number,
  round = true,
): string {
  const len = Math.abs(end - base);
  const r = round ? Math.min(4, len, thickness / 2) : 0;
  if (dir === "right" || dir === "left") {
    const s = dir === "right" ? 1 : -1;
    const y0 = start;
    const y1 = start + thickness;
    return `M${base},${y0}H${end - s * r}Q${end},${y0} ${end},${y0 + r}V${y1 - r}Q${end},${y1} ${end - s * r},${y1}H${base}Z`;
  }
  const s = dir === "up" ? -1 : 1;
  const x0 = start;
  const x1 = start + thickness;
  return `M${x0},${base}V${end - s * r}Q${x0},${end} ${x0 + r},${end}H${x1 - r}Q${x1},${end} ${x1},${end - s * r}V${base}Z`;
}

/** The tooltip box, next to (left, top) and kept inside the chart. */
export function ChartTooltip({ left, top, width, children }: { left: number; top: number; width: number; children: ReactNode }) {
  const right = left > width / 2;
  return (
    <div
      className="pointer-events-none absolute z-20 max-w-[min(22rem,80%)] rounded-lg border border-border bg-surface px-3 py-2 text-xs shadow-lg"
      style={{ top, left: right ? undefined : left + 14, right: right ? width - left + 14 : undefined, transform: "translateY(-50%)" }}
    >
      {children}
    </div>
  );
}

/** A tooltip row: the value first and strong, then the name, keyed by a short line. */
export function TipRow({ color, name, value, line = true }: { color?: string; name: string; value: string; line?: boolean }) {
  return (
    <div className="flex items-center gap-2 py-0.5">
      {color && <span className={line ? "h-0.5 w-3 shrink-0 rounded" : "size-2.5 shrink-0 rounded-sm"} style={{ background: color }} />}
      <span className="font-semibold tabular-nums text-text">{value}</span>
      <span className="min-w-0 truncate text-muted">{name}</span>
    </div>
  );
}

export function TipTitle({ children }: { children: ReactNode }) {
  return <div className="mb-1 break-all font-mono text-[11px] text-muted">{children}</div>;
}

/** The legend of two series or more: a line key for lines, a box for bars. */
export function Legend({ items, line }: { items: { name: string; title: string; slot: number }[]; line: boolean }) {
  return (
    <div className="mb-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
      {items.map((it) => (
        <span key={it.slot} className="inline-flex items-center gap-1.5" title={it.title}>
          <span className={line ? "h-0.5 w-3.5 rounded" : "size-2.5 rounded-sm"} style={{ background: seriesColor(it.slot) }} />
          <span className="font-mono text-[11px]">{it.name}</span>
        </span>
      ))}
    </div>
  );
}

export function ChartNote({ children }: { children: ReactNode }) {
  return <div className="rounded-md border border-dashed border-border-strong px-3 py-6 text-center text-sm text-muted">{children}</div>;
}
