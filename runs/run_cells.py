"""Run the seam grid: N runs per cell, every LLM call through the recorder.

Requires the recorder proxy to be running (proxy/rec_proxy.py --port 8119)
and the environment to carry the upstream credentials (LLM_BASE_URL,
LLM_API_KEY) plus the model id (MODEL).

A failed run is data: the runner exits 0 even when runs fail.
"""
import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.client import ChatClient  # noqa: E402
from harness.loop import SeamConfig, run_task  # noqa: E402
from harness.task import in_band  # noqa: E402
from harness.tools import count_words  # noqa: E402

SEAMS = {
    "naive": SeamConfig(
        error_feedback=False,
        context_budget=False,
        verify_loop=False,
        publish_gate=False,
        stop_condition=False,
    ),
    "full": SeamConfig(),
    "no_s1": SeamConfig(error_feedback=False),
    "no_s2": SeamConfig(context_budget=False),
    "no_s3": SeamConfig(verify_loop=False),
    "no_s4": SeamConfig(publish_gate=False),
    "no_s5": SeamConfig(stop_condition=False),
}
CELL_ORDER = ["naive", "full", "no_s1", "no_s2", "no_s3", "no_s4", "no_s5"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cells", default=",".join(CELL_ORDER),
                    help="comma-separated subset of: " + ",".join(CELL_ORDER))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--model", default=os.environ.get("MODEL", ""),
                    help="model id sent to the proxy (env MODEL)")
    ap.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL",
                                                         "http://127.0.0.1:8119/v1"),
                    help="recorder proxy base URL (env OPENAI_BASE_URL)")
    ap.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "dummy"),
                    help="bearer the proxy sees; the proxy swaps in the real key")
    ap.add_argument("--out", default=str(ROOT / "outputs"))
    args = ap.parse_args(argv)

    if not args.model:
        print("ERROR: no model id. Pass --model or export MODEL.", file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    published_path = out_dir / "published.jsonl"

    cells = [c.strip() for c in args.cells.split(",") if c.strip()]
    unknown = [c for c in cells if c not in SEAMS]
    if unknown:
        print(f"ERROR: unknown cells: {unknown}", file=sys.stderr)
        return 2

    for cell in cells:
        seams = SEAMS[cell]
        for run in range(1, args.runs + 1):
            label = f"{cell}__run{run}"
            client = ChatClient(args.base_url, args.model, api_key=args.api_key,
                                run_label=label)

            def sink(text, _cell=cell, _run=run):
                with published_path.open("a") as f:
                    f.write(json.dumps({
                        "cell": _cell, "run": _run, "text": text,
                        "words": count_words(text),
                        "in_band": in_band(count_words(text)),
                    }, ensure_ascii=False) + "\n")

            result = run_task(client, seams, cell=cell, run=run, published_sink=sink)
            payload = asdict(result)
            payload["model"] = args.model
            (out_dir / f"run_{label}.json").write_text(
                json.dumps(payload, indent=1, ensure_ascii=False))

            print(f"{label:<16} {result.status:<11} calls={result.llm_calls:<3} "
                  f"tokens={result.total_tokens:<6} words={result.final_words:<4} "
                  f"published={str(result.published):<5} bad={result.bad_publish}",
                  flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
