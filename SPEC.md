# Experiment spec — harness types, one recorded wire

**Question.** With the model, the task spec, the tool semantics, the transport
and the recorder fixed, do the load-bearing seams found inside one harness
(error feedback, context re-send policy) exist in public harnesses of
*different types* — and if every type carries them, does the type choice move
success rate or only cost?

This repo does **not** redo the seam ablation (that is harness-showdown, one
harness vs itself) and does **not** compare agent frameworks. It compares
*public harness implementations* — each in its native configuration — on one
recorded wire, and classifies each by where its seams sit.

## 0. Pre-registered prediction (written before any arm ran)

- P1: every production arm completes task A 3/3 and task B 3/3 (they all carry
  the two load-bearing seams: tool errors go back to the model; history is
  re-sent every call).
- P2: cost per completed run differs across arms by roughly 1.5-3x (system
  prompt, tool definitions and re-sent history), with no success-rate gap.
- P3: out-of-band finals (run ends, nothing published) appear only in the
  reference bare loop (no run-end verification), never in production arms.
- P4: the naive reference loop (no error feedback, no context budget) fails
  task A 0/3, replicating harness-showdown on the new model.

A result that breaks a prediction becomes the finding (e.g. a type whose
completion rate moves: characterise what its harness does differently).

## 1. Fixed parts (identical in every arm)

| Part | Value |
| --- | --- |
| Model | `qwen/qwen4-35b-a3b` (NVIDIA NIM hosted endpoint), temperature 0, max_tokens 4096 |
| Transport | OpenAI-compatible `/v1/chat/completions`, non-streaming, through the recorder proxy on :8118 |
| Task A | harness-showdown's digest task, unchanged: search_docs page 1, page 2; page 2 references page 3 which does not exist; digest 95-105 words; publish_digest exactly once |
| Task B | digest-xl: same tools and hazards, pages 1, 2, 4, 5, 6 exist (~2.5k words total), page 3 still missing — the error-feedback hazard is preserved and the history re-send cost scales |
| Success criterion | mechanical: publish_digest called with a digest whose word count is in [95, 105]; everything else (out-of-band final, silent finish, turn cap) is a failure shape |
| Runs | n = 3 per arm per task, temperature 0, fresh trace file per run (X-Run-Label) |
| Recorder | `proxy/rec_proxy.py` (copied from harness-showdown): JSONL per call — messages, tool schemas, tool calls, usage, latency, upstream |

## 2. Arms (public harnesses, one per type, native configuration)

| Arm | Type | How it acts | Tools in this task |
| --- | --- | --- | --- |
| `miniswe-agent` | minimal bash loop | one bash command per step, parsed from plain text | the same three tools as shell scripts in a per-run sandbox dir |
| `smolagents` | code-as-action | the model writes Python that calls tools | the same three tools as Python callables |
| `agents-sdk` | typed-tools SDK | typed tools through function calling | the same three tools as typed functions |
| `ownharness` (reference) | the harness-showdown 5-seam harness, full | typed tools, budget 2000 tokens | identical to its published config |
| `naive-loop` (reference) | no seams | plain tool-calling loop | identical |

Reference arms are re-run on the same model as the production arms so that
harness-showdown's numbers (measured on an OpenRouter slug) do not confound
the model with the harness. Reference arms are used to classify seams, not to
rank harness types.

## 3. What is measured (from the wire)

- outcome per run: PUBLISHED / PUBLISHED+FINAL / OUT-OF-BAND-FINAL /
  SILENT-FINISH (empty content, nothing published) / MAX-TURNS / API-ERROR
- published words and in-band check
- llm_calls, prompt tokens, completion tokens, wall clock
- max single-call prompt tokens (history re-send growth)
- whether tool errors reached the model (error feedback present)
- seam classification per arm: S1 error feedback, S2 context policy,
  S3 run-end verification, S4 permission gate, S5 stop condition — mapped onto
  the seven-subsystem anatomy of the Harness Engineering survey (loop, LLM
  integration, tools, memory & context, safety & permissions, orchestration,
  extensibility)

## 4. Known limits (stated up front)

- Author-designed toy task (established benchmarks are the external standard;
  Docker/cost put them out of scale here — deviation disclosed).
- Native action mechanisms differ across arms (bash scripts vs typed tools vs
  code-as-action); page content, hazards and success criteria are identical.
- The own-harness reference was designed alongside this task family; it is used
  as a seam-classification baseline, never as a ranked contender.
- n = 3 per cell: variance is reported, not eliminated.
- One model, one day: nothing here extrapolates to other models or weeks.
