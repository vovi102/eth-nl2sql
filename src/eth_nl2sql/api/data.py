"""The data the app serves: a database together with the question set and the frozen runs made
on it, so that the page never scores a question of one database against another.

- `2026-09_2026-10` (default): the two-month database and its question set
  (docs/multi-month-plan.md, M5). Class members are ranked by calls in the question's time
  range (`--class-rank question`), the rule of the M5 runs.
- `2026-09`: the September database and the phase-1/phase-2 runs (thesis-v1). Class members
  are ranked by calls in all the data (`--class-rank data`, D3).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from eth_nl2sql import paths
from eth_nl2sql.ingest.bigquery import Window


@dataclass(frozen=True)
class DataSet:
    id: str
    db: Path
    benchmark_dir: Path
    linking_dir: Path  # the linker's records the frozen runs were made with
    prompts_dir: Path
    predictions_dir: Path
    runs_by_phase: bool  # runs in <predictions>/phase<n>/<split>/, else <predictions>/ flat
    class_rank: str

    @property
    def prefix_prompts(self) -> Path:
        """The fixed prefix is computed from this file, as generate-sql computes it for dev."""
        return self.prompts_dir / "dev.predictions.prompts.jsonl"


DATASETS = {
    "2026-09_2026-10": DataSet(
        id="2026-09_2026-10",
        db=paths.DATA / "db" / "ethereum_2026-09_2026-10.duckdb",
        benchmark_dir=paths.DATA / "benchmark-multi",
        linking_dir=paths.DATA / "linking-multi",
        prompts_dir=paths.DATA / "prompts-multi",
        predictions_dir=paths.PREDICTIONS_DIR / "multi",
        runs_by_phase=False,
        class_rank="question",
    ),
    "2026-09": DataSet(
        id="2026-09",
        db=paths.DB,
        benchmark_dir=paths.BENCHMARK_DIR,
        linking_dir=paths.LINKING_DIR,
        prompts_dir=paths.PROMPTS_DIR,
        predictions_dir=paths.PREDICTIONS_DIR,
        runs_by_phase=True,
        class_rank="data",
    ),
}
DEFAULT_DATA = "2026-09_2026-10"


def vi_period(window: Window) -> str:
    """The months of the window in Vietnamese: 'tháng 9/2026', 'tháng 9–10/2026',
    'tháng 12/2026–1/2027'."""
    months = window.months
    first, last = months[0], months[-1]
    if first == last:
        return f"tháng {first.month}/{first.year}"
    if first.year == last.year:
        return f"tháng {first.month}–{last.month}/{last.year}"
    return f"tháng {first.month}/{first.year}–{last.month}/{last.year}"
