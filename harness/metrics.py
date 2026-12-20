"""Pure aggregation over RunResult rows — no files, no network."""
from typing import Any, Dict, List

from harness.loop import RunResult


def _mean(values: List[float], n: int) -> float:
    return round(sum(values) / n, 1) if n else 0.0


def aggregate(results: List[RunResult]) -> Dict[str, Dict[str, Any]]:
    """Per-cell aggregates. See SPEC.md section 4 for the metric list."""
    cells: Dict[str, List[RunResult]] = {}
    for r in results:
        cells.setdefault(r.cell, []).append(r)

    out: Dict[str, Dict[str, Any]] = {}
    for cell in sorted(cells):
        rows = cells[cell]
        n = len(rows)
        statuses: Dict[str, int] = {}
        for r in rows:
            statuses[r.status] = statuses.get(r.status, 0) + 1
        out[cell] = {
            "n": n,
            "statuses": statuses,
            "completion_rate": statuses.get("ok", 0) / n,
            "llm_calls": _mean([r.llm_calls for r in rows], n),
            "total_tokens": _mean([r.total_tokens for r in rows], n),
            "tool_calls": _mean([r.tool_calls for r in rows], n),
            "tool_errors": sum(r.tool_errors for r in rows),
            "stall_events": sum(r.stall_events for r in rows),
            "out_of_band_finals": sum(1 for r in rows if not r.in_band),
            "bad_publishes": sum(1 for r in rows if r.bad_publish),
            "published": sum(1 for r in rows if r.published),
            "mean_final_words": _mean([r.final_words for r in rows], n),
            "elapsed_s": _mean([r.elapsed_s for r in rows], n),
        }
    return out
