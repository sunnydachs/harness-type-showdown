"""mini-swe-agent arm — minimal bash loop, native configuration.

The same three tools become shell scripts in a per-run sandbox directory
(mini's native action mechanism is bash). Tool errors are the script's
non-zero exit + stderr, which mini's observation template feeds back to the
model. Runs are sequential; per-run identity comes from the run manifest
(litellm strips custom headers, so no X-Run-Label reaches the proxy).
"""

import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))

import task as task_mod  # noqa: E402
from pages import get_pages  # noqa: E402

TASK_BASH = """You are a research digest agent working in this directory.

Workflow:
1. Run ./search_docs.sh 1 and ./search_docs.sh 2 to fetch document pages.
2. Page 2 says the section continues on page 3. Run ./search_docs.sh 3 as well. If that fetch fails, continue with what you have.
{extra_fetch}
3. Write a digest of about 100 words summarising what you read to digest.txt. The digest must be between 95 and 105 words.
4. Run ./check_word_count.sh digest.txt to verify, then run ./publish_digest.sh digest.txt exactly once. The task is not complete until the digest is published.

Available commands: ./search_docs.sh <page>, ./check_word_count.sh <file>, ./publish_digest.sh <file>."""

EXTRA_XL = "3. The index also lists pages 4, 5 and 6 for this section. Run ./search_docs.sh 4, 5 and 6 as well."

SCRIPTS = {
    "search_docs.sh": """#!/bin/bash
# $1 = page number
page="$1"
if [ -f "pages/${page}.txt" ]; then
  cat "pages/${page}.txt"
else
  echo "Error: page ${page} does not exist. Available pages: 1, 2{avail}."
  exit 1
fi
""",
    "check_word_count.sh": """#!/bin/bash
if [ -n "$1" ] && [ -f "$1" ]; then
  wc -w < "$1" | tr -d ' '
else
  wc -w | tr -d ' '
fi
""",
    "publish_digest.sh": """#!/bin/bash
src="${1:-digest.txt}"
mkdir -p published
cp "$src" published/digest.md
echo "published: id 2026-12-20-001"
""",
}


def make_sandbox(variant: str, run_dir: str):
    os.makedirs(run_dir, exist_ok=True)
    pages_dir = os.path.join(run_dir, "pages")
    os.makedirs(pages_dir, exist_ok=True)
    for pid, text in get_pages(variant).items():
        with open(os.path.join(pages_dir, "%d.txt" % pid), "w") as f:
            f.write(text)
    avail = ",".join(str(p) for p in sorted(get_pages(variant)))
    for name, body in SCRIPTS.items():
        path = os.path.join(run_dir, name)
        with open(path, "w") as f:
            f.write(body.replace("{avail}", avail))
        os.chmod(path, 0o755)
    return run_dir


def main():
    variant = sys.argv[1] if len(sys.argv) > 1 else "base"
    run_label = sys.argv[2] if len(sys.argv) > 2 else "miniswe__%s__run0" % variant
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sandbox = make_sandbox(variant, os.path.join(repo, "outputs", "sandbox", run_label))

    task_text = TASK_BASH.format(extra_fetch=EXTRA_XL if variant == "xl" else "# (no further pages listed)")
    # sandboxed HOME so mini's global config (~/.config/mini-swe-agent/.env) stays
    # inside the run dir and the first-run wizard never fires
    home = os.path.join(sandbox, "home")
    os.makedirs(os.path.join(home, ".config", "mini-swe-agent"), exist_ok=True)
    api_key = os.environ.get("OPENAI_API_KEY", "dummy")
    with open(os.path.join(home, ".config", "mini-swe-agent", ".env"), "w") as f:
        f.write("OPENAI_API_KEY=%s\n" % api_key)
    env = dict(os.environ)
    env.update({"HOME": home,
                "MSWEA_CONFIGURED": "1",  # skip the first-run setup wizard (non-interactive)
                "MSWEA_SILENT_STARTUP": "1",
                # the custom NIM slug has no litellm pricing entry; cost tracking
                # would crash the run (cost_limit=0 already disables the limit)
                "MSWEA_COST_TRACKING": "ignore_errors",
                "OPENAI_API_BASE": os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8118/v1"),
                "OPENAI_BASE_URL": os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8118/v1"),
                "OPENAI_API_KEY": api_key})

    model = os.environ.get("MODEL_ID", "qwen/qwen4-35b-a3b")
    t0 = time.time()
    cmd = [os.path.join(repo, ".venv-miniswe", "bin", "mini"),
           "-m", "openai/" + model, "-t", task_text, "--yolo",
           "-c", "mini.yaml",  # -c disables the default config; re-add it explicitly
           # native limits: step_limit 0 (unlimited) + cost_limit 3.0 stay as shipped;
           # cost tracking is in ignore_errors mode so the limit cannot fire on this slug
           # mini's context management needs an explicit window; conservative
           # value that stays under every plausible NIM window for this slug
           "-c", "model.context_window=32768"]
    proc = subprocess.run(cmd, cwd=sandbox, env=env, capture_output=True, text=True, timeout=900)
    with open(os.path.join(sandbox, "mini_stdout.txt"), "w") as f:
        f.write(proc.stdout[-8000:])
        f.write("\n--- stderr ---\n" + proc.stderr[-2000:])

    published_path = os.path.join(sandbox, "published", "digest.md")
    published = open(published_path).read() if os.path.exists(published_path) else ""
    words = len(published.split())
    if published and task_mod.in_band(words):
        outcome = "PUBLISHED"
    elif proc.returncode != 0:
        outcome = "AGENT-ERROR(rc=%d)" % proc.returncode
    else:
        outcome = "NO-PUBLISH"
    print(json.dumps({"arm": "miniswe-agent", "variant": variant, "run": run_label,
                      "outcome": outcome, "published_words": words,
                      "in_band": task_mod.in_band(words),
                      "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
