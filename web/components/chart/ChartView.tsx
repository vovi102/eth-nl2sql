"use client";

import { useMemo, useState } from "react";
import { buildGrid, type ChartKind, type ChartSpec } from "@/lib/chart";
import { formatCount } from "@/lib/format";
import type { Cell } from "@/lib/types";
import { BarChart } from "./BarChart";
import { ColumnChart } from "./ColumnChart";
import { Legend } from "./common";
import { Histogram } from "./Histogram";
import { LineChart } from "./LineChart";
import { ScatterChart } from "./ScatterChart";
import { ShareBar } from "./ShareBar";

interface Props {
  spec: ChartSpec;
  kind: ChartKind;
  columns: string[];
  rows: Cell[][];
  rowCount: number; // rows of the result; `rows` may be only the first of them
}

/** The frame of a chart: which numeric column, legend, notes, then the chart of `kind`. */
export function ChartView({ spec, kind, columns, rows, rowCount }: Props) {
  const scatter = kind === "scatter";
  // A scatter puts the first numeric column across and lets the others be picked for up.
  const choices = scatter ? spec.measures.slice(1) : spec.measures;
  const [picked, setPicked] = useState(spec.measures[0]);
  const measure = choices.includes(picked) ? picked : choices[0];
  const label = columns[measure];

  const grid = useMemo(
    () => (spec.x === null || kind === "scatter" || kind === "histogram" ? null : buildGrid(spec, rows, measure, label)),
    [spec, rows, measure, label, kind],
  );
  const multi = grid !== null && grid.series.length > 1;

  const xName = spec.x === null ? "" : columns[spec.x];
  const groupName = spec.group === null ? "" : columns[spec.group];
  const caption: Record<ChartKind, string> = {
    line: `theo ${xName}${multi ? `, mỗi đường một ${groupName}` : ""}`,
    column: `theo ${xName}`,
    stacked: `theo ${xName}, chồng theo ${groupName}`,
    bar: `theo ${xName}, thứ tự như kết quả SQL`,
    share: `của từng ${xName} trên tổng`,
    scatter: `(trục dọc) theo ${columns[spec.measures[0]]} (trục ngang)`,
    histogram: "— số dòng trong từng khoảng giá trị",
  };

  let chart: React.ReactNode;
  if (kind === "scatter") {
    chart = <ScatterChart rows={rows} columns={columns} xCol={spec.measures[0]} yCol={measure} labelCol={spec.x} />;
  } else if (kind === "histogram") {
    chart = <Histogram rows={rows} measure={measure} label={label} />;
  } else if (grid) {
    const props = { grid, rows, measure, label };
    chart =
      kind === "line" ? (
        <LineChart {...props} />
      ) : kind === "share" ? (
        <ShareBar {...props} />
      ) : kind === "bar" || (kind === "stacked" && spec.xKind === "category") ? (
        <BarChart {...props} />
      ) : (
        <ColumnChart {...props} />
      );
  }

  return (
    <div className="rounded-lg border border-border bg-surface px-3 pt-3 pb-2">
      <div className="mb-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
        {choices.length > 1 ? (
          <div className="flex flex-wrap gap-1" role="radiogroup" aria-label="Cột số được vẽ">
            {choices.map((j) => (
              <button
                key={j}
                role="radio"
                aria-checked={j === measure}
                onClick={() => setPicked(j)}
                className={`rounded-md px-2 py-0.5 font-medium ${j === measure ? "bg-accent-soft text-text" : "hover:bg-surface-2"}`}
              >
                {columns[j]}
              </button>
            ))}
          </div>
        ) : (
          <span className="font-semibold text-text">{label}</span>
        )}
        <span>{caption[kind]}</span>
      </div>
      {multi && (kind === "line" || kind === "stacked") && (
        <Legend items={grid.series.map((s) => ({ name: s.name, title: s.title, slot: s.slot }))} line={kind === "line"} />
      )}
      {chart}
      {(rows.length < rowCount || (grid && grid.hidden > 0)) && (
        <div className="mt-1 space-y-0.5 text-[11px] text-faint">
          {rows.length < rowCount && (
            <div>
              Biểu đồ chỉ vẽ {formatCount(rows.length)} dòng đầu trên {formatCount(rowCount)} dòng của kết quả.
            </div>
          )}
          {grid && grid.hidden > 0 && (
            <div>
              Vẽ {grid.series.length} {groupName} lớn nhất; {grid.hidden} {groupName} còn lại chỉ có trong Bảng.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
