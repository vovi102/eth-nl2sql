"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { formatTick, niceTicks, toNumber, type ChartPoint, type ChartSpec } from "@/lib/chart";
import { formatCell } from "@/lib/format";
import type { Cell } from "@/lib/types";

const CHAR_W = 6.6; // width of one 11px character, for laying out tick labels
const TIP_LABELS = 12; // bars get their value at the tip up to this many bars

function useWidth<T extends HTMLElement>(): [React.RefObject<T | null>, number] {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.max(280, Math.floor(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  return [ref, width];
}

interface Hover {
  i: number; // index in spec.points
  left: number;
  top: number;
}

function Tooltip({
  hover,
  width,
  point,
  columns,
  row,
  measure,
  measures,
}: {
  hover: Hover;
  width: number;
  point: ChartPoint;
  columns: string[];
  row: Cell[];
  measure: number;
  measures: number[];
}) {
  const right = hover.left > width / 2;
  return (
    <div
      className="pointer-events-none absolute z-20 max-w-[min(22rem,80%)] rounded-lg border border-border bg-surface px-3 py-2 text-xs shadow-lg"
      style={{
        top: hover.top,
        left: right ? undefined : hover.left + 12,
        right: right ? width - hover.left + 12 : undefined,
        transform: "translateY(-50%)",
      }}
    >
      <div className="text-base font-semibold tabular-nums text-text">{formatCell(row[measure])}</div>
      <div className="text-muted">{columns[measure]}</div>
      <div className="mt-1 break-all font-mono text-[11px] text-muted">{point.title}</div>
      {measures
        .filter((j) => j !== measure)
        .map((j) => (
          <div key={j} className="mt-0.5 flex justify-between gap-3 text-muted">
            <span>{columns[j]}</span>
            <span className="tabular-nums text-text">{formatCell(row[j])}</span>
          </div>
        ))}
    </div>
  );
}

function LineChart({ spec, columns, rows, measure }: Props & { measure: number }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<Hover | null>(null);
  const values = spec.points.map((p) => toNumber(rows[p.row][measure]));
  const present = values.filter((v): v is number => v !== null);
  const lo = Math.min(0, ...present);
  const hi = Math.max(0, ...present);
  const ticks = niceTicks(lo, hi);
  const y0 = ticks[0];
  const y1 = ticks[ticks.length - 1];
  const maxAbs = Math.max(Math.abs(y0), Math.abs(y1));

  const height = 240;
  const left = Math.max(...ticks.map((t) => formatTick(t, maxAbs).length)) * CHAR_W + 12;
  const m = { top: 18, right: 18, bottom: 26, left };
  const innerW = width - m.left - m.right;
  const innerH = height - m.top - m.bottom;
  const t0 = spec.points[0].time!;
  const t1 = spec.points[spec.points.length - 1].time!;
  const xs = spec.points.map((p) => m.left + ((p.time! - t0) / (t1 - t0)) * innerW);
  const y = (v: number) => m.top + (1 - (v - y0) / (y1 - y0)) * innerH;
  const base = y(Math.max(y0, Math.min(0, y1)));

  // One path per run of non-null values.
  const runs: number[][] = [];
  values.forEach((v, i) => {
    if (v === null) return;
    if (i === 0 || values[i - 1] === null) runs.push([]);
    runs[runs.length - 1].push(i);
  });
  const line = runs.map((r) => r.map((i, k) => `${k ? "L" : "M"}${xs[i]},${y(values[i]!)}`).join("")).join("");
  const area = runs
    .map((r) => `M${xs[r[0]]},${base}` + r.map((i) => `L${xs[i]},${y(values[i]!)}`).join("") + `L${xs[r[r.length - 1]]},${base}Z`)
    .join("");

  const every = Math.max(1, Math.ceil(spec.points.length / Math.max(2, Math.floor(innerW / 64))));
  const last = runs.length ? runs[runs.length - 1][runs[runs.length - 1].length - 1] : -1;

  function nearest(px: number): number {
    let best = 0;
    xs.forEach((x, i) => {
      if (Math.abs(x - px) < Math.abs(xs[best] - px)) best = i;
    });
    return best;
  }
  function show(i: number) {
    const v = values[i];
    setHover({ i, left: xs[i], top: v === null ? m.top + innerH / 2 : y(v) });
  }

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Biểu đồ đường ${columns[measure]} theo ${columns[spec.x]}, ${spec.points.length} điểm`}
        tabIndex={0}
        className="block outline-none focus-visible:ring-2 focus-visible:ring-accent/40 rounded"
        onPointerMove={(e) => show(nearest(e.clientX - e.currentTarget.getBoundingClientRect().left))}
        onPointerLeave={() => setHover(null)}
        onBlur={() => setHover(null)}
        onKeyDown={(e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          const step = e.key === "ArrowLeft" ? -1 : 1;
          show(Math.min(spec.points.length - 1, Math.max(0, (hover?.i ?? (step > 0 ? -1 : spec.points.length)) + step)));
        }}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={m.left} x2={width - m.right} y1={y(t)} y2={y(t)} stroke="var(--border)" strokeWidth={1} />
            <text x={m.left - 8} y={y(t)} dy="0.32em" textAnchor="end" className="fill-muted text-[11px] tabular-nums">
              {formatTick(t, maxAbs)}
            </text>
          </g>
        ))}
        {spec.points.map((p, i) =>
          i % every === 0 ? (
            <text key={i} x={xs[i]} y={height - 8} textAnchor="middle" className="fill-muted text-[11px] tabular-nums">
              {p.label}
            </text>
          ) : null,
        )}
        <path d={area} fill="var(--accent)" fillOpacity={0.1} />
        <path d={line} fill="none" stroke="var(--accent)" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {hover && <line x1={xs[hover.i]} x2={xs[hover.i]} y1={m.top} y2={m.top + innerH} stroke="var(--border-strong)" strokeWidth={1} />}
        {last >= 0 && !hover && (
          <>
            <circle cx={xs[last]} cy={y(values[last]!)} r={4} fill="var(--accent)" stroke="var(--surface)" strokeWidth={2} />
            <text
              x={xs[last] - 8}
              y={y(values[last]!) < m.top + 12 ? y(values[last]!) + 16 : y(values[last]!) - 10}
              textAnchor="end"
              className="fill-text text-[11px] font-medium tabular-nums"
            >
              {formatTick(values[last]!, maxAbs)}
            </text>
          </>
        )}
        {hover && values[hover.i] !== null && (
          <circle cx={xs[hover.i]} cy={y(values[hover.i]!)} r={4.5} fill="var(--accent)" stroke="var(--surface)" strokeWidth={2} />
        )}
      </svg>
      {hover && (
        <Tooltip
          hover={hover}
          width={width}
          point={spec.points[hover.i]}
          columns={columns}
          row={rows[spec.points[hover.i].row]}
          measure={measure}
          measures={spec.measures}
        />
      )}
    </div>
  );
}

/** A bar from the baseline x0 to x1, 4px round at the data end, square at the baseline. */
function barPath(x0: number, x1: number, yTop: number, h: number): string {
  const w = Math.abs(x1 - x0);
  const r = Math.min(4, w, h / 2);
  const s = x1 >= x0 ? 1 : -1;
  return [
    `M${x0},${yTop}`,
    `H${x1 - s * r}`,
    `Q${x1},${yTop} ${x1},${yTop + r}`,
    `V${yTop + h - r}`,
    `Q${x1},${yTop + h} ${x1 - s * r},${yTop + h}`,
    `H${x0}Z`,
  ].join("");
}

function BarChart({ spec, columns, rows, measure }: Props & { measure: number }) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<Hover | null>(null);
  const values = spec.points.map((p) => toNumber(rows[p.row][measure]));
  const present = values.filter((v): v is number => v !== null);
  const ticks = niceTicks(Math.min(0, ...present), Math.max(0, ...present), 4);
  const v0 = ticks[0];
  const v1 = ticks[ticks.length - 1];
  const maxAbs = Math.max(Math.abs(v0), Math.abs(v1));
  const tipLabels = spec.points.length <= TIP_LABELS;

  const rowH = 30;
  const barH = 16;
  const labelW = Math.min(190, Math.max(...spec.points.map((p) => p.label.length)) * CHAR_W + 12);
  const tipW = tipLabels ? Math.max(...present.map((v) => formatTick(v, maxAbs).length)) * CHAR_W + 12 : 12;
  const m = { top: 4, right: tipW, bottom: 22, left: labelW };
  const innerW = Math.max(40, width - m.left - m.right);
  const height = m.top + spec.points.length * rowH + m.bottom;
  const x = (v: number) => m.left + ((v - v0) / (v1 - v0)) * innerW;
  const zero = x(0);

  return (
    <div ref={ref} className="relative">
      <svg
        width={width}
        height={height}
        role="img"
        aria-label={`Biểu đồ cột ngang ${columns[measure]} theo ${columns[spec.x]}, ${spec.points.length} cột`}
        className="block"
        onPointerLeave={() => setHover(null)}
      >
        {ticks.map((t) => (
          <g key={t}>
            <line x1={x(t)} x2={x(t)} y1={m.top} y2={height - m.bottom} stroke="var(--border)" strokeWidth={1} />
            <text x={x(t)} y={height - 6} textAnchor="middle" className="fill-muted text-[11px] tabular-nums">
              {formatTick(t, maxAbs)}
            </text>
          </g>
        ))}
        {spec.points.map((p, i) => {
          const v = values[i];
          const top = m.top + i * rowH;
          const yBar = top + (rowH - barH) / 2;
          const active = hover?.i === i;
          const show = () => setHover({ i, left: v === null ? zero : x(v), top: top + rowH / 2 });
          return (
            <g
              key={i}
              tabIndex={0}
              role="img"
              aria-label={`${p.title}: ${formatCell(rows[p.row][measure])}`}
              className="outline-none"
              onPointerMove={show}
              onFocus={show}
              onBlur={() => setHover(null)}
            >
              <rect x={0} y={top} width={width} height={rowH} fill={active ? "var(--accent-soft)" : "transparent"} fillOpacity={0.6} />
              <text x={m.left - 8} y={top + rowH / 2} dy="0.32em" textAnchor="end" className="fill-text font-mono text-[11px]">
                {p.label}
              </text>
              {v !== null && v !== 0 && (
                <path d={barPath(zero, x(v), yBar, barH)} fill="var(--accent)" fillOpacity={active ? 1 : 0.85} />
              )}
              {tipLabels && v !== null && (
                <text
                  x={x(v) + (v < 0 ? -6 : 6)}
                  y={top + rowH / 2}
                  dy="0.32em"
                  textAnchor={v < 0 ? "end" : "start"}
                  className="fill-muted text-[11px] tabular-nums"
                >
                  {formatTick(v, maxAbs)}
                </text>
              )}
            </g>
          );
        })}
        <line x1={zero} x2={zero} y1={m.top} y2={height - m.bottom} stroke="var(--border-strong)" strokeWidth={1} />
      </svg>
      {hover && (
        <Tooltip
          hover={hover}
          width={width}
          point={spec.points[hover.i]}
          columns={columns}
          row={rows[spec.points[hover.i].row]}
          measure={measure}
          measures={spec.measures}
        />
      )}
    </div>
  );
}

interface Props {
  spec: ChartSpec;
  columns: string[];
  rows: Cell[][];
}

export function ChartView({ spec, columns, rows }: Props) {
  const [measure, setMeasure] = useState(spec.measures[0]);
  const current = spec.measures.includes(measure) ? measure : spec.measures[0];
  const caption = useMemo(
    () => (spec.kind === "time" ? `theo ${columns[spec.x]}` : `theo ${columns[spec.x]}, thứ tự như kết quả SQL`),
    [spec, columns],
  );
  return (
    <div className="rounded-lg border border-border bg-surface px-3 pt-3 pb-2">
      <div className="mb-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
        {spec.measures.length > 1 ? (
          <div className="flex flex-wrap gap-1" role="radiogroup" aria-label="Cột số được vẽ">
            {spec.measures.map((j) => (
              <button
                key={j}
                role="radio"
                aria-checked={j === current}
                onClick={() => setMeasure(j)}
                className={`rounded-md px-2 py-0.5 font-medium ${j === current ? "bg-accent-soft text-text" : "hover:bg-surface-2"}`}
              >
                {columns[j]}
              </button>
            ))}
          </div>
        ) : (
          <span className="font-semibold text-text">{columns[current]}</span>
        )}
        <span>{caption}</span>
      </div>
      {spec.kind === "time" ? (
        <LineChart spec={spec} columns={columns} rows={rows} measure={current} />
      ) : (
        <BarChart spec={spec} columns={columns} rows={rows} measure={current} />
      )}
    </div>
  );
}
