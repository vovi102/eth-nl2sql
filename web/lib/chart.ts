// Which results can be drawn: decided from the shape of the result alone, never by the model.
//
// A result is drawn when it has one label column (the first column that is not numeric) whose
// values are all different, at least one numeric column and two rows or more:
//   - labels that are all dates or timestamps -> a line over time (the "theo ngày" templates);
//   - other labels (addresses, names), at most MAX_BARS rows -> horizontal bars in the order of
//     the SQL (the "top N" templates).
// Several numeric columns are drawn one at a time, the first by default (one axis, never two scales).

import { isAddress, isNumeric, shortHex } from "./format";
import type { Cell } from "./types";

export const MAX_BARS = 25;
const MAX_POINTS = 2000;
const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/;

export interface ChartPoint {
  row: number; // index in result.rows
  label: string; // short text for axes and bars
  title: string; // full text for the tooltip
  time: number | null; // ms since epoch (UTC wall time), for "time" charts
}

export interface ChartSpec {
  kind: "time" | "bars";
  x: number; // label column
  measures: number[]; // numeric columns that can be drawn
  points: ChartPoint[];
}

/** The time of a date or timestamp cell, read as UTC wall time (no time zone shift). */
function parseTime(v: Cell): number | null {
  if (typeof v !== "string") return null;
  const m = DATE_RE.exec(v);
  if (!m) return null;
  const [, y, mo, d, h = "0", mi = "0", s = "0"] = m;
  return Date.UTC(+y, +mo - 1, +d, +h, +mi, +s);
}

export function toNumber(v: Cell): number | null {
  if (v === null || !isNumeric(v)) return null;
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? n : null;
}

function pad2(n: number): string {
  return String(n).padStart(2, "0");
}

/** "8/9", or "8/9 14:00" when the series has times of day. */
export function formatTime(t: number, withClock: boolean): string {
  const d = new Date(t);
  const day = `${d.getUTCDate()}/${d.getUTCMonth() + 1}`;
  return withClock ? `${day} ${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}` : day;
}

function shortLabel(v: Cell): string {
  if (isAddress(v) || (typeof v === "string" && /^0x[0-9a-f]{20,}$/i.test(v))) return shortHex(v as string, 6, 4);
  const text = v === null ? "NULL" : typeof v === "string" ? v : String(v);
  return text.length > 26 ? text.slice(0, 25) + "…" : text;
}

export function inferChart(columns: string[], rows: Cell[][]): ChartSpec | null {
  if (rows.length < 2 || rows.length > MAX_POINTS || columns.length < 2) return null;

  const numeric = columns.map((_, j) => rows.every((r) => r[j] === null || isNumeric(r[j])));
  const x = numeric.indexOf(false);
  if (x < 0) return null;
  const measures = columns
    .map((_, j) => j)
    .filter((j) => numeric[j] && rows.some((r) => toNumber(r[j]) !== null));
  if (measures.length === 0) return null;

  const keys = rows.map((r) => JSON.stringify(r[x]));
  if (new Set(keys).size !== rows.length) return null;

  const times = rows.map((r) => parseTime(r[x]));
  if (times.every((t) => t !== null)) {
    const withClock = times.some((t) => t! % 86_400_000 !== 0);
    const points = rows
      .map((r, i) => ({ row: i, time: times[i]!, label: formatTime(times[i]!, withClock), title: formatTime(times[i]!, withClock) }))
      .sort((a, b) => a.time - b.time);
    return { kind: "time", x, measures, points };
  }

  if (rows.length > MAX_BARS) return null;
  const points = rows.map((r, i) => ({
    row: i,
    time: null,
    label: shortLabel(r[x]),
    title: r[x] === null ? "NULL" : String(r[x]),
  }));
  return { kind: "bars", x, measures, points };
}

/** Round axis ticks covering [lo, hi]; the domain is widened to the outer ticks. */
export function niceTicks(lo: number, hi: number, count = 5): number[] {
  if (lo === hi) {
    if (lo === 0) return [0, 1];
    lo = Math.min(0, lo);
    hi = Math.max(0, hi);
  }
  const raw = (hi - lo) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((f) => f * mag).find((s) => s >= raw) ?? 10 * mag;
  const start = Math.floor(lo / step) * step;
  const ticks: number[] = [];
  for (let v = start; v < hi + step * 0.999; v += step) ticks.push(Number(v.toPrecision(12)));
  return ticks;
}

const COMPACT = new Intl.NumberFormat("vi-VN", { notation: "compact", maximumFractionDigits: 1 });
const FULL = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 });

/** Axis ticks and value labels, one style per axis: in full under 10.000, compact from there (10 N, 1,2 Tr, 3 T). */
export function formatTick(v: number, maxAbs: number): string {
  return maxAbs >= 10_000 ? COMPACT.format(v) : FULL.format(v);
}
