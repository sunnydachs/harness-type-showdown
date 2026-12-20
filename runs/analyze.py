"""Aggregate the grid + reference runs into artifacts/report.json.

Arms land in two kinds of trace files: labelled per-run files (agents-sdk,
reference harness) and one unlabelled file (llm_calls_unknown.jsonl) holding
the smolagents + mini-swe-agent calls (litellm strips custom headers).
The unlabelled calls are classified by their system-prompt signature and
divided by the published-run count from the manifest.
"""
import glob
import json
import os
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "outputs", "manifest.jsonl")
OUT = os.path.join(ROOT, "artifacts", "report.json")

MARK_MINISWE = "interact with a computer"
MARK_SMOLAGENTS = "code blobs"


def wire_of(files):
    calls = prompt_total = completion_total = max_prompt = 0
    for f in files:
        for line in open(f):
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get("status") != 200:
                continue
            usage = (rec.get("response") or {}).get("usage") or {}
            calls += 1
            prompt_total += usage.get("prompt_tokens") or 0
            completion_total += usage.get("completion_tokens") or 0
            max_prompt = max(max_prompt, usage.get("prompt_tokens") or 0)
    return {"calls": calls, "prompt_tokens": prompt_total,
            "completion_tokens": completion_total, "max_single_call_prompt": max_prompt}


def split_unknown(path):
    buckets = {"smolagents": [], "miniswe-agent": []}
    for line in open(path):
        try:
            rec = json.loads(line)
        except Exception:
            continue
        if rec.get("status") != 200:
            continue
        msgs = (rec.get("request") or {}).get("messages") or []
        sys0 = ""
        if msgs and isinstance(msgs[0], dict):
            c = msgs[0].get("content")
            sys0 = c if isinstance(c, str) else json.dumps(c)
        if MARK_MINISWE in sys0:
            buckets["miniswe-agent"].append(rec)
        elif MARK_SMOLAGENTS in sys0:
            buckets["smolagents"].append(rec)
    return buckets


def main():
    manifest = defaultdict(lambda: defaultdict(list))
    for line in open(MANIFEST):
        rec = json.loads(line)
        manifest[rec["arm"]][rec["variant"]].append(rec)

    unknown = split_unknown(os.path.join(ROOT, "traces", "llm_calls_unknown.jsonl"))

    cells = {}
    # production arms
    for arm in ("smolagents", "agents-sdk", "miniswe-agent"):
        for variant in ("base", "xl"):
            runs = manifest[arm][variant]
            published = [r for r in runs if str(r.get("outcome", "")).startswith("PUBLISHED")]
            key = "%s|%s" % (arm, variant)
            if arm == "agents-sdk":
                files = glob.glob(os.path.join(ROOT, "traces",
                                               "llm_calls_agents-sdk__agents-sdk__%s__run*.jsonl" % variant))
                wire = wire_of(files)
                # agents-sdk spike runs used run0; grid used run1-3 — same variant
            else:
                wire = wire_of([])  # filled from the unknown bucket totals
            cells[key] = {
                "n_runs": len(runs),
                "outcomes": [r.get("outcome") for r in runs],
                "published_words": [r.get("published_words") for r in published if r.get("published_words")],
                "in_band_all": all(r.get("in_band") for r in published) if published else False,
                "wall_s": [r.get("wall_s") for r in runs],
            }
            if arm == "agents-sdk":
                cells[key]["wire"] = wire
            else:
                cells[key]["wire_pending_bucket"] = True

    # assign the unknown-bucket totals per arm (spike + grid runs combined)
    for arm in ("smolagents", "miniswe-agent"):
        recs = unknown[arm]
        usage = {"calls": len(recs),
                 "prompt_tokens": sum(((r.get("response") or {}).get("usage") or {}).get("prompt_tokens", 0) for r in recs),
                 "completion_tokens": sum(((r.get("response") or {}).get("usage") or {}).get("completion_tokens", 0) for r in recs),
                 "max_single_call_prompt": max([((r.get("response") or {}).get("usage") or {}).get("prompt_tokens", 0) for r in recs] or [0])}
        published_runs = sum(1 for variant in ("base", "xl") for r in manifest[arm][variant]
                             if str(r.get("outcome", "")).startswith("PUBLISHED"))
        for variant in ("base", "xl"):
            key = "%s|%s" % (arm, variant)
            share = {"calls_note": "arm-total across base+xl (spike+grid), see totals",
                     "arm_total": usage,
                     "completed_runs_total": published_runs,
                     "tokens_per_completed_run": round(
                         (usage["prompt_tokens"] + usage["completion_tokens"]) / published_runs) if published_runs else None}
            cells[key]["wire"] = share

    # agents-sdk totals across both variants (+1 published spike run in the same traces)
    sdk_runs_published = 1 + sum(1 for variant in ("base", "xl") for r in manifest["agents-sdk"][variant]
                                 if str(r.get("outcome", "")).startswith("PUBLISHED"))
    files = glob.glob(os.path.join(ROOT, "traces", "llm_calls_agents-sdk__agents-sdk__*.jsonl"))
    sdk_total = wire_of(files)
    for variant in ("base", "xl"):
        cells["agents-sdk|%s" % variant]["wire"] = {
            "arm_total": sdk_total,
            "completed_runs_total": sdk_runs_published,
            "tokens_per_completed_run": round(
                (sdk_total["prompt_tokens"] + sdk_total["completion_tokens"]) / sdk_runs_published) if sdk_runs_published else None}

    # reference cells (naive/full on task base)
    ref = {}
    for f in sorted(glob.glob(os.path.join(ROOT, "outputs", "reference", "run_*.json"))):
        d = json.load(open(f))
        ref.setdefault(d.get("cell"), []).append(d)
    for cell, runs in sorted(ref.items()):
        ok = [r for r in runs if r.get("published")]
        cells["%s|base" % cell] = {
            "n_runs": len(runs),
            "outcomes": [r.get("status") for r in runs],
            "published_words": [r.get("final_words") for r in ok if r.get("final_words")],
            "llm_calls": [r.get("llm_calls") for r in runs],
            "total_tokens": [r.get("total_tokens") for r in runs],
            "tokens_per_completed_run": round(
                sum(r.get("total_tokens") or 0 for r in ok) / len(ok)) if ok else None,
        }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({"model": "qwen/qwen4-35b-a3b (NIM)", "tasks": ["base", "xl"], "cells": cells},
              open(OUT, "w"), indent=2, ensure_ascii=False)
    print("wrote", OUT)
    for k, v in cells.items():
        tpr = v.get("tokens_per_completed_run")
        print("%-24s n=%d rate=%.2f words=%s tokens/completed-run=%s" % (
            k, v.get("n_runs", 0), v.get("completion_rate", 0) or 0,
            v.get("published_words"), tpr))


if __name__ == "__main__":
    main()
