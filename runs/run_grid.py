"""Run the full grid: 3 public arms x 2 task variants x n runs, sequential.

Every run appends its outcome line to outputs/manifest.jsonl. Traces land in
traces/ (the proxy writes one file per framework+label). Reference arms
(naive/full on task base) are driven separately by runs/run_cells.py.

A failed run is data: the runner continues when an arm fails.
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARMS = {
    "smolagents": [os.path.join(ROOT, ".venv-smolagents", "bin", "python"),
                   os.path.join(ROOT, "arms", "smolagents_arm.py")],
    "agents-sdk": [os.path.join(ROOT, ".venv-agents", "bin", "python"),
                   os.path.join(ROOT, "arms", "agents_sdk_arm.py")],
    "miniswe-agent": [os.path.join(ROOT, ".venv-miniswe", "bin", "python"),
                      os.path.join(ROOT, "arms", "miniswe_arm.py")],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--variants", default="base,xl")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--manifest", default=os.path.join(ROOT, "outputs", "manifest.jsonl"))
    args = ap.parse_args()

    env = dict(os.environ)
    if not env.get("OPENAI_API_KEY"):
        for line in open(os.path.join(ROOT, ".env")):
            if line.startswith("LLM_API_KEY="):
                env["OPENAI_API_KEY"] = line.split("=", 1)[1].strip()
                break
    env.setdefault("OPENAI_API_BASE", "http://127.0.0.1:8118/v1")
    env.setdefault("MODEL_ID", os.environ.get("MODEL_ID", "qwen/qwen4-35b-a3b"))

    manifest = open(args.manifest, "a")
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    for arm in arms:
        for variant in variants:
            for run in range(1, args.runs + 1):
                label = "%s__%s__run%d" % (arm, variant, run)
                t0 = time.time()
                try:
                    proc = subprocess.run(ARMS[arm] + [variant, label],
                                          env=env, capture_output=True, text=True,
                                          timeout=1200)
                    line = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "{}"
                    rec = json.loads(line) if line.startswith("{") else {"raw": line[:200]}
                except subprocess.TimeoutExpired:
                    rec = {"outcome": "WALL-CLOCK-TIMEOUT", "detail": "killed at 1200s"}
                except Exception as e:  # noqa: BLE001 - a failed run is data
                    rec = {"outcome": "RUNNER-ERROR", "detail": str(e)[:200]}
                rec.setdefault("arm", arm)
                rec.setdefault("variant", variant)
                rec.setdefault("run", label)
                rec["wall_s"] = rec.get("wall_s") or round(time.time() - t0, 1)
                manifest.write(json.dumps(rec, ensure_ascii=False) + "\n")
                manifest.flush()
                print(json.dumps(rec, ensure_ascii=False))
    manifest.close()


if __name__ == "__main__":
    sys.exit(main())
