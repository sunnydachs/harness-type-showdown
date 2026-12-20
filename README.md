# harness-type-showdown

**Three public agent harnesses of different types, one recorded wire: do the
load-bearing seams move?**

An agent is a model plus a harness. harness-showdown measured the seams inside
one hand-written harness (five switches, 21 runs). This repo asks the next
question: take public harnesses of *different types* — a minimal bash loop
(mini-swe-agent), a code-as-action harness (smolagents), a typed-tools SDK
(OpenAI Agents SDK) — run them in their native configuration on the same task,
the same model and the same recorder, and classify each by where its seams sit.

The pre-registered prediction, the arm table, the metrics and the limits are in
[SPEC.md](SPEC.md). Run everything yourself:

```bash
uv venv .venv-smolagents --python 3.12 && uv pip install --python .venv-smolagents/bin/python smolagents openai
uv venv .venv-agents --python 3.12 && uv pip install --python .venv-agents/bin/python openai-agents
uv venv .venv-miniswe --python 3.12 && uv pip install --python .venv-miniswe/bin/python mini-swe-agent
python3 proxy/rec_proxy.py --port 8118 &   # needs .env: LLM_BASE_URL, LLM_API_KEY
# spike (one run per arm):
.venv-smolagents/bin/python arms/smolagents_arm.py base smolagents__base__run0
.venv-agents/bin/python    arms/agents_sdk_arm.py   base agents-sdk__base__run0
OPENAI_API_KEY=$LLM_API_KEY .venv-miniswe/bin/python arms/miniswe_arm.py base miniswe__base__run0
# reference arms (harness-showdown's loop, re-run on the same model):
MODEL=<model-id> OPENAI_BASE_URL=http://127.0.0.1:8118/v1 python3 runs/run_cells.py --cells naive,full --runs 3
```

- `articles/` per-article evidence
- `traces/` the raw wire, one JSONL per framework/label
- `outputs/` run manifests and per-run artefacts
- results land in `artifacts/` (gitignored; rebuilt by `runs/analyze.py`)

MIT — see [LICENSE](LICENSE).
