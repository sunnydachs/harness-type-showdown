---
title: Same model, three harness types: the bill moves
description: Three public agent harnesses, one recorded wire: 18/18 runs completed. The success rate didn't move — the token bill moved up to 7.6x.
tags: ai, agents, testing, git
series: problem-to-oss
---

The code and raw outputs are public:

{% embed https://github.com/sunnydachs/harness-type-showdown %}

What happens when you swap the agent's harness — the loop and its scaffolding — while keeping the model, the task, the tools, and the transport identical?

## Three harnesses on the exact same wire

My previous article ([Cut two things out of an agent loop and it stops working](https://dev.to/sunnydachs/cut-two-things-out-of-an-agent-loop-and-it-stops-working-5dko)) measured what happens inside *one* harness when you toggle its seams.

---

This time, the question is whether public harnesses of *different types* carry those same load-bearing seams.

Every harness was run as shipped, with its native action mechanism. Only the tool semantics were matched to the task: fetching document pages, counting words, and publishing the final digest (95–105 words).

```text
same model, same task, same recorder
          |
          +-- mini-swe-agent (bash)  --> 3/3 completed / 29,504 tok
          +-- smolagents (code)      --> 3/3 completed / 74,774 tok
          +-- Agents SDK (typed)     --> 3/3 completed / 20,033 tok
          +-- reference: naive loop  --> 0/3 (over_budget)
```

## Success rate was 18/18

All 18 production runs (3 arms × 2 task variants × 3 runs) completed successfully.

- The word count of every published digest landed strictly inside the required 95–105 band.

- Tool errors reach the model, and history is re-sent on every call.

This confirms pre-registered prediction P1: every production harness carries the two load-bearing seams.

> The naive reference loop (no error feedback, no context budget) scored 0/3, failing with `over_budget` on every run, replicating the earlier harness-showdown finding on the new model.

The harness type doesn't change whether the task gets solved. It changes how much you pay.

## The bill is where the difference lives

While completion was identical, the token cost per completed run varied substantially:

- **OpenAI Agents SDK:** 20,033 tokens

- **mini-swe-agent:** 29,504 tokens

- **smolagents:** 74,774 tokens

The spread between the production arms is 3.2×. Compared against the lean 5-seam reference harness (9,901 tokens), the multiplier reaches 7.6×.

> December's *HarnessTax* study reports a similar direction across coding agents: for a fixed model, the harness has little effect on success rate but a major effect on cost.

The numbers here are my own measurements on one model and one task family, not an extrapolation to all benchmarks.

## Where does the extra cost go?

Inspection of the recorded wire shows where the tokens accumulate.

The maximum prompt token count sent in a single model call during a run:

- **OpenAI Agents SDK:** 4,381 tokens

- **mini-swe-agent:** 6,065 tokens

- **smolagents:** 9,098 tokens

`smolagents` re-sends a lengthy system prompt and the growing trace of Python code blocks on every turn.

The tool-calling style matters less than what the harness policy re-sends with every request.

## How to measure your own harness tax

1. Pin your model, temperature, and task. Keep the task mechanical (e.g. word count band + single publish call).

2. Route every model call through a local recording proxy.

3. Measure tokens per *successful* completion, not per turn. A fast agent that loops is more expensive than a slow one that exits.

4. Check what your harness re-sends on turn N versus turn 1.

The code and raw outputs are public: https://github.com/sunnydachs/harness-type-showdown

*This is a personal OSS project - no warranty; issues and improvement ideas are welcome.*
