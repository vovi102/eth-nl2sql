// Which charts a result can be drawn as: decided from the shape of the result alone, never by
// the model. Columns are typed as time (all dates or timestamps), number or text; the label
// columns are the time and text ones.
//
//   single  one label column whose values are all different, or a first column of distinct
//           integers (an hour, a bucket) next to another number:
//             time      -> line, column
//             number    -> column, line
//             text      -> horizontal bars, share of the total (at most MAX_BARS rows);
//                          distribution beyond that
//   long    two label columns (x and group) whose pairs are all different, e.g. (day, token,
//           count): one series per group, at most MAX_SERIES drawn
//             time, number x -> lines, stacked columns
//             text x         -> stacked horizontal bars
//   values  only numbers, or labels that repeat (or long results too wide to draw)
//           -> distribution, and scatter with two numbers
//
// Any chart with two numbers or more can also be a scatter. Several numeric columns are drawn
// one at a time, the first by default (one axis, never two scales).

import { isAddress, isNumeric, shortHex } from "./format";
import type { Cell } from "./types";

export type ChartKind = "line" | "column" | "stacked" | "bar" | "share" | "scatter" | "histogram";
export type XKind = "time" | "number" | "category";

export const CHART_LABELS: Record<ChartKind, string> = {
  line: "Đường",
  column: "Cột",
  stacked: "Cột chồng",
  bar: "Cột ngang",
  share: "Tỷ lệ",
  scatter: "Phân tán",
  histogram: "Phân phối",
};

export const MAX_BARS = 25;
export const MAX_COLUMNS = 60;
export const MAX_SERIES = 8; // the categorical palette has 8 slots, never cycled
export const MAX_SHARE_PARTS = 8; // the 7 largest + "Khác"
const MAX_ROWS = 5000;

const DATE_RE = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?)?/;

export interface ChartSpec {
  kinds: ChartKind[]; // the ones that fit, the first is the default
  shape: "single" | "long" | "values";
  x: number | null;
  xKind: XKind | null;
  group: number | null; // long: the column whose values are the series
  groups: string[]; // long: keys of the groups, largest total of the first measure first
  measures: number[];
}

export interface XPoint {
  key: string;
  label: string; // short text for axes and bars
  title: string; // full text for the tooltip
  pos: number | null; // ms since epoch (time) or the value (number)
}

export interface Series {
  key: string;
  name: string;
  title: string;
  slot: number; // -1: the accent colour of a single series; 0..7: categorical slot
  values: (number | null)[]; // one per x
  rows: (number | null)[]; // the result row behind each value
}

export interface Grid {
  xs: XPoint[];
  series: Series[];
  hidden: number; // groups left out past MAX_SERIES
}

// ---- cells ---------------------------------------------------------------------------------

/** The time of a date or timestamp cell, read as UTC wall time (no time zone shift). */
export function parseTime(v: Cell): number | null {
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

export function shortLabel(v: Cell): string {
  if (isAddress(v) || (typeof v === "string" && /^0x[0-9a-f]{20,}$/i.test(v))) return shortHex(v as string, 6, 4);
  const text = v === null ? "NULL" : typeof v === "string" ? v : String(v);
  return text.length > 26 ? text.slice(0, 25) + "…" : text;
}

function fullText(v: Cell): string {
  return v === null ? "NULL" : typeof v === "string" ? v : JSON.stringify(v);
}

const key = (v: Cell) => JSON.stringify(v);

type ColType = "time" | "number" | "text";

function columnType(rows: Cell[][], j: number): ColType | null {
  const present = rows.map((r) => r[j]).filter((v) => v !== null);
  if (present.length === 0) return null;
  if (present.every(isNumeric)) return "number";
  if (present.every((v) => parseTime(v) !== null)) return "time";
  return "text";
}

// ---- which charts --------------------------------------------------------------------------

export function inferChart(columns: string[], rows: Cell[][]): ChartSpec | null {
  const n = rows.length;
  if (n < 2 || n > MAX_ROWS || columns.length === 0) return null;
  const types = columns.map((_, j) => columnType(rows, j));
  const measures = columns.map((_, j) => j).filter((j) => types[j] === "number");
  if (measures.length === 0) return null;
  const labels = columns.map((_, j) => j).filter((j) => types[j] === "time" || types[j] === "text");
  const unique = (cols: number[]) => new Set(rows.map((r) => key(cols.map((c) => r[c])))).size === n;
  const kindOf = (j: number): XKind => (types[j] === "time" ? "time" : types[j] === "number" ? "number" : "category");
  // An hour of the day, a bucket: a first column of integers, next to another number.
  const intX =
    types[0] === "number" &&
    measures.length >= 2 &&
    rows.every((r) => {
      const v = toNumber(r[0]);
      return v !== null && Number.isInteger(v);
    });

  if (labels.length > 0) {
    const x = labels.find((j) => types[j] === "time") ?? labels[0];
    if (unique([x])) return single(x, kindOf(x), measures, n);
    const g = labels.find((j) => j !== x);
    if (g !== undefined && unique([x, g])) return long(x, kindOf(x), g, measures, rows);
    if (intX && unique([0, labels[0]])) return long(0, "number", labels[0], measures.slice(1), rows);
    return values(measures, n);
  }
  if (intX && unique([0])) return single(0, "number", measures.slice(1), n);
  return values(measures, n);
}

function single(x: number, xKind: XKind, measures: number[], n: number): ChartSpec | null {
  const kinds: ChartKind[] = [];
  if (xKind === "time") kinds.push("line", ...(n <= MAX_COLUMNS ? (["column"] as const) : []));
  else if (xKind === "number") kinds.push(...(n <= MAX_COLUMNS ? (["column", "line"] as const) : (["line"] as const)));
  else kinds.push(...(n <= MAX_BARS ? (["bar", "share"] as const) : (["histogram"] as const)));
  if (measures.length >= 2 && n >= 3) kinds.push("scatter");
  return { kinds, shape: "single", x, xKind, group: null, groups: [], measures };
}

function long(x: number, xKind: XKind, group: number, measures: number[], rows: Cell[][]): ChartSpec | null {
  const totals = new Map<string, number>();
  for (const r of rows) {
    const g = key(r[group]);
    totals.set(g, (totals.get(g) ?? 0) + Math.abs(toNumber(r[measures[0]]) ?? 0));
  }
  if (totals.size < 2) return values(measures, rows.length);
  const groups = [...totals.keys()].sort((a, b) => totals.get(b)! - totals.get(a)!); // stable: ties keep row order
  const xCount = new Set(rows.map((r) => key(r[x]))).size;
  const kinds: ChartKind[] = [];
  if (xKind === "category") {
    if (xCount <= MAX_BARS) kinds.push("stacked");
  } else {
    kinds.push("line", ...(xCount <= MAX_COLUMNS ? (["stacked"] as const) : []));
  }
  if (measures.length >= 2 && rows.length >= 3) kinds.push("scatter");
  if (kinds.length === 0) return values(measures, rows.length);
  return { kinds, shape: "long", x, xKind, group, groups, measures };
}

function values(measures: number[], n: number): ChartSpec | null {
  const kinds: ChartKind[] = [];
  if (measures.length >= 2 && n >= 3) kinds.push("scatter");
  if (n >= 5) kinds.push("histogram");
  if (kinds.length === 0) return null;
  return { kinds, shape: "values", x: null, xKind: null, group: null, groups: [], measures };
}

// ---- data of a chart -----------------------------------------------------------------------

/** The x positions and one series per group (or the one series) of a measure. */
export function buildGrid(spec: ChartSpec, rows: Cell[][], measure: number, seriesName: string): Grid {
  const x = spec.x!;
  const times = spec.xKind === "time" ? rows.map((r) => parseTime(r[x])) : null;
  const withClock = times ? times.some((t) => t !== null && t % 86_400_000 !== 0) : false;
  const point = (i: number): XPoint => {
    const v = rows[i][x];
    if (spec.xKind === "time") {
      const t = times![i]!;
      return { key: key(v), label: formatTime(t, withClock), title: formatTime(t, withClock), pos: t };
    }
    if (spec.xKind === "number") {
      const p = toNumber(v);
      return { key: key(v), label: shortLabel(v), title: fullText(v), pos: p };
    }
    return { key: key(v), label: shortLabel(v), title: fullText(v), pos: null };
  };

  const xs: XPoint[] = [];
  const index = new Map<string, number>();
  rows.forEach((r, i) => {
    const k = key(r[x]);
    if (!index.has(k)) {
      index.set(k, xs.length);
      xs.push(point(i));
    }
  });
  let order = xs.map((_, i) => i);
  if (spec.xKind !== "category") order = order.sort((a, b) => (xs[a].pos ?? 0) - (xs[b].pos ?? 0));
  const rank = new Map(order.map((old, i) => [old, i]));
  const sortedXs = order.map((i) => xs[i]);

  const make = (k: string, name: string, title: string, slot: number): Series => ({
    key: k,
    name,
    title,
    slot,
    values: sortedXs.map(() => null),
    rows: sortedXs.map(() => null),
  });

  if (spec.group === null) {
    const s = make("", seriesName, seriesName, -1);
    rows.forEach((r, i) => {
      const xi = rank.get(index.get(key(r[x]))!)!;
      s.values[xi] = toNumber(r[measure]);
      s.rows[xi] = i;
    });
    return { xs: sortedXs, series: [s], hidden: 0 };
  }

  const shown = spec.groups.slice(0, MAX_SERIES);
  const series = shown.map((g, slot) => {
    const cell = JSON.parse(g) as Cell;
    return make(g, shortLabel(cell), fullText(cell), slot);
  });
  const bySeries = new Map(shown.map((g, i) => [g, series[i]]));
  rows.forEach((r, i) => {
    const s = bySeries.get(key(r[spec.group!]));
    if (!s) return;
    const xi = rank.get(index.get(key(r[x]))!)!;
    s.values[xi] = toNumber(r[measure]);
    s.rows[xi] = i;
  });
  return { xs: sortedXs, series, hidden: spec.groups.length - shown.length };
}

export interface Bin {
  lo: number;
  hi: number; // excluded, except in the last bin of numbers that are not whole
  count: number;
  whole: boolean; // whole numbers: the bin holds lo .. hi - 1
}

/** Equal-width bins on round edges, 5 to 20 of them; bins of whole numbers for whole numbers. */
export function histogram(values: number[]): Bin[] {
  if (values.length === 0) return [];
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  const whole = values.every(Number.isInteger);
  if (lo === hi) return [{ lo, hi: hi + (whole ? 1 : 0), count: values.length, whole }];
  const k = Math.min(20, Math.max(5, Math.ceil(Math.log2(values.length)) + 1));
  let edges = niceTicks(lo, hi, k);
  if (whole && edges[1] - edges[0] < 1) {
    edges = [];
    for (let e = lo; e <= hi + 1; e++) edges.push(e);
  } else if (whole && edges[edges.length - 1] === hi) {
    edges.push(hi + edges[1] - edges[0]); // hi gets a bin of its own, never shares lo's
  }
  const step = edges[1] - edges[0];
  const bins = edges.slice(0, -1).map((e, i) => ({ lo: e, hi: edges[i + 1], count: 0, whole }));
  for (const v of values) bins[Math.min(bins.length - 1, Math.floor((v - edges[0]) / step))].count++;
  return bins;
}

// ---- axes ----------------------------------------------------------------------------------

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
const SMALL = new Intl.NumberFormat("vi-VN", { maximumSignificantDigits: 3 });

/** Axis ticks and value labels, one style per axis: in full under 10.000, compact from there
 *  (10 N, 1,2 Tr, 3 T); three significant digits on an axis that stays under 0,01. */
export function formatTick(v: number, maxAbs: number): string {
  if (maxAbs >= 10_000) return COMPACT.format(v);
  if (maxAbs < 0.01) return SMALL.format(v);
  return FULL.format(v);
}

export function formatPercentShare(x: number): string {
  return `${(x * 100).toFixed(x < 0.1 ? 1 : 0).replace(".", ",")}%`;
}
