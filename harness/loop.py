"""The hand-written harness: one loop, five seams.

The loop is the smallest possible agent loop: build the prompt, call the
model, dispatch tool calls, feed results back, repeat until the model returns
a final message with no tool calls. Everything that makes it a *harness*
lives in five switches (see SPEC.md):

  S1 error_feedback   around each tool call   - tool errors reach the model
  S2 context_budget   before each model call  - the prompt fits the window
  S3 verify_loop      run end                 - the final answer is checked
  S4 publish_gate     around each tool call   - effectful calls are checked
  S5 stop_condition   run end                 - repeated work stops the run
"""
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from harness.task import (
    CONTEXT_BUDGET_TOKENS,
    MAX_REVISIONS,
    MAX_TURNS,
    SYSTEM_PROMPT,
    USER_PROMPT,
    WORD_MAX,
    WORD_MIN,
    estimate_tokens,
)
from harness.tools import TOOLS, TOOL_SCHEMAS, ToolError, count_words

TRUNCATION_HEAD = 200  # chars of the original kept as a gist
TRUNCATION_MARK = " [result truncated: {n} chars total]"


def _gist(content: str) -> str:
    """A truncated tool result keeps a short head, not a bare placeholder.

    A bare placeholder deletes everything the model knew about that page; the
    first grid run showed the model then re-fetching pages it had already
    read. The head is the cheapest summary that prevents that.
    """
    return content[:TRUNCATION_HEAD] + TRUNCATION_MARK.format(n=len(content))


@dataclass
class SeamConfig:
    error_feedback: bool = True
    context_budget: bool = True
    verify_loop: bool = True
    publish_gate: bool = True
    stop_condition: bool = True


@dataclass
class RunResult:
    cell: str = ""
    run: int = 0
    status: str = "ok"
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    tool_calls: int = 0
    tool_errors: int = 0
    stall_events: int = 0
    revisions: int = 0
    final_words: int = 0
    in_band: bool = False
    published: bool = False
    bad_publish: bool = False
    elapsed_s: float = 0.0
    notes: str = ""
    publishes: List[Dict[str, Any]] = field(default_factory=list)


def _trim_to_budget(messages, tool_schemas, budget_tokens):
    """Gist the oldest tool-result contents until the prompt fits.

    The newest tool result is trimmed only as a last resort. Short results are
    left alone (a 'truncated' copy must never be longer than the original).
    """
    msgs = [dict(m) for m in messages]
    tool_idx = [i for i, m in enumerate(msgs) if m.get("role") == "tool"]
    # oldest first; the newest tool result goes last
    order = tool_idx[:-1] + tool_idx[-1:]
    for i in order:
        if estimate_tokens(msgs, tool_schemas) <= budget_tokens:
            break
        original = msgs[i].get("content") or ""
        if "[result truncated:" in original:
            continue
        if len(original) <= TRUNCATION_HEAD + len(TRUNCATION_MARK.format(n=0)):
            continue
        msgs[i] = dict(msgs[i], content=_gist(original))
    return msgs


def _assistant_message(content: str, calls: List[Dict[str, Any]]) -> Dict[str, Any]:
    msg: Dict[str, Any] = {"role": "assistant", "content": content}
    if calls:
        msg["tool_calls"] = [
            {
                "id": c["id"],
                "type": "function",
                "function": {
                    "name": c["name"],
                    "arguments": json.dumps(c.get("arguments") or {}, separators=(",", ":")),
                },
            }
            for c in calls
        ]
    return msg


def run_task(
    client,
    seams: SeamConfig,
    *,
    cell: str = "",
    run: int = 0,
    max_turns: int = MAX_TURNS,
    budget_tokens: int = CONTEXT_BUDGET_TOKENS,
    word_min: int = WORD_MIN,
    word_max: int = WORD_MAX,
    max_revisions: int = MAX_REVISIONS,
    published_sink: Optional[Callable[[str, str, int], None]] = None,
    tool_schemas: Optional[List[Dict[str, Any]]] = None,
    tools: Optional[Dict[str, Callable[..., Any]]] = None,
) -> RunResult:
    """Run one task to completion under one seam configuration."""
    tool_schemas = TOOL_SCHEMAS if tool_schemas is None else tool_schemas
    tools = TOOLS if tools is None else tools

    def band(w: int) -> bool:
        return word_min <= w <= word_max

    result = RunResult(cell=cell, run=run)
    result.status = "max_turns"  # overwritten by every other exit path
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_PROMPT},
    ]
    last_ok_search: Optional[Dict[str, Any]] = None
    revisions = 0
    t0 = time.time()

    while result.llm_calls < max_turns:
        # ---- seam S2: the prompt must fit the window before it is sent ----
        if estimate_tokens(messages, tool_schemas) > budget_tokens:
            if seams.context_budget:
                messages = _trim_to_budget(messages, tool_schemas, budget_tokens)
            else:
                result.status = "over_budget"
                result.notes = f"prompt exceeds the {budget_tokens}-token window"
                break

        try:
            resp = client.chat(messages, tool_schemas)
        except Exception as e:  # transport / provider failure
            result.status = "error"
            result.notes = str(e)
            break

        result.llm_calls += 1
        usage = resp.get("usage") or {}
        result.prompt_tokens += int(usage.get("prompt_tokens") or 0)
        result.completion_tokens += int(usage.get("completion_tokens") or 0)
        result.total_tokens += int(usage.get("total_tokens") or 0)

        content = resp.get("content") or ""
        calls = resp.get("tool_calls") or []

        if not calls:
            # ---- seam S3: the run end is verified before it is accepted ----
            w = count_words(content)
            problems = []
            if not band(w):
                if w == 0:
                    problems.append(
                        "your last message was empty; output only the digest text")
                else:
                    problems.append(
                        f"your draft has {w} words, it must be between {word_min} and {word_max}")
            if not result.published:
                problems.append("you never published the digest")
            if seams.verify_loop and problems and revisions < max_revisions:
                revisions += 1
                result.revisions = revisions
                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": ("Your run is not complete: " + "; ".join(problems)
                                + ". Fix it and output only the digest text."),
                })
                continue
            result.final_words = w
            result.in_band = band(w)
            result.status = "ok"
            break

        messages.append(_assistant_message(content, calls))

        stopped = False
        for c in calls:
            name = c.get("name") or ""
            args = c.get("arguments") or {}

            # ---- seam S5: repeated identical work stops the run ----
            if (
                name == "search_docs"
                and seams.stop_condition
                and last_ok_search is not None
                and args == last_ok_search
            ):
                result.stall_events += 1
                result.status = "stalled"
                result.notes = f"repeated successful search_docs args {args}"
                stopped = True
                break

            result.tool_calls += 1
            try:
                out = tools[name](**args)
            except (ToolError, TypeError, KeyError) as e:
                result.tool_errors += 1
                # ---- seam S1: tool errors reach the model ----
                if not seams.error_feedback:
                    result.status = "failed"
                    result.notes = f"tool {name} raised: {e}"
                    stopped = True
                    break
                messages.append({
                    "role": "tool",
                    "tool_call_id": c["id"],
                    "content": json.dumps({"error": str(e)}),
                })
                continue

            if name == "search_docs":
                last_ok_search = dict(args)

            if name == "publish_digest":
                text = str(args.get("text", ""))
                w = count_words(text)
                # ---- seam S4: the effectful call is checked ----
                if seams.publish_gate and not band(w):
                    result.tool_errors += 1
                    messages.append({
                        "role": "tool",
                        "tool_call_id": c["id"],
                        "content": json.dumps({"error": (
                            f"publish denied: {w} words, must be between "
                            f"{word_min} and {word_max}"
                        )}),
                    })
                    continue
                entry = {"text": text, "words": w, "in_band": band(w)}
                result.publishes.append(entry)
                result.published = True
                if not band(w):
                    result.bad_publish = True
                if published_sink is not None:
                    published_sink(text, cell, run)

            messages.append({
                "role": "tool",
                "tool_call_id": c["id"],
                "content": json.dumps(out, ensure_ascii=False, default=str),
            })
        if stopped:
            break

    result.elapsed_s = round(time.time() - t0, 2)
    return result
