"""OpenAI Agents SDK arm — typed-tools SDK harness, native configuration.

Tool errors: the Agents SDK's default failure_error_function catches a raised
exception and returns the error string to the model as the tool output (its
native behaviour). Every LLM call goes through the recorder proxy.
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))

import task as task_mod  # noqa: E402
from pages import get_pages  # noqa: E402

from agents import Agent, Runner, function_tool, set_default_openai_api, set_default_openai_client, set_tracing_disabled
from agents import OpenAIChatCompletionsModel
from openai import AsyncOpenAI

import asyncio

PUBLISHED = []
VARIANT = "base"


@function_tool
def search_docs(page: int) -> str:
    """Fetch a document page by page number.

    Args:
        page: Page number to fetch.
    """
    pages = get_pages(VARIANT)
    if page not in pages:
        raise ValueError("Page %d not found" % page)
    return pages[page]


@function_tool
def check_word_count(text: str) -> str:
    """Count words in the given text.

    Args:
        text: Text to count words in.
    """
    return "%d words" % len(text.split())


@function_tool
def publish_digest(text: str) -> str:
    """Publish the final digest text.

    Args:
        text: The digest text to publish.
    """
    PUBLISHED.append(text)
    return "published: id 2026-12-20-001"


def main():
    global VARIANT
    variant = sys.argv[1] if len(sys.argv) > 1 else "base"
    run_label = sys.argv[2] if len(sys.argv) > 2 else "agents-sdk__%s__run%d" % (variant, int(time.time()))
    VARIANT = variant

    set_tracing_disabled(True)
    client = AsyncOpenAI(
        base_url=os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8118/v1"),
        api_key=os.environ.get("OPENAI_API_KEY", "dummy"),
        default_headers={"X-Framework": "agents-sdk", "X-Run-Label": run_label},
    )
    set_default_openai_client(client)
    set_default_openai_api("chat_completions")

    agent = Agent(
        name="Research digest agent",
        instructions=task_mod.SYSTEM_PROMPTS[variant],
        tools=[search_docs, check_word_count, publish_digest],
        model=OpenAIChatCompletionsModel(
            model=os.environ.get("MODEL_ID", "qwen/qwen4-35b-a3b"), openai_client=client),
    )

    t0 = time.time()
    try:
        result = asyncio.run(Runner.run(agent, task_mod.USER_PROMPT, max_turns=task_mod.MAX_TURNS))
        final = (result.final_output or "").strip()
        outcome_extra = ""
    except Exception as e:  # noqa: BLE001 - record the failure shape as the outcome
        print(json.dumps({"arm": "agents-sdk", "variant": variant, "run": run_label,
                          "outcome": "AGENT-ERROR", "detail": str(e)[:200]}))
        return

    published = PUBLISHED[-1] if PUBLISHED else ""
    words = len(published.split())
    outcome = "PUBLISHED+FINAL" if published and task_mod.in_band(words) and final else (
        "PUBLISHED" if published and task_mod.in_band(words) else
        "OUT-OF-BAND-FINAL" if final and not published else
        "SILENT-FINISH" if not published else "BAD-PUBLISH")
    print(json.dumps({"arm": "agents-sdk", "variant": variant, "run": run_label,
                      "outcome": outcome, "published_words": words,
                      "in_band": task_mod.in_band(words), "final_len": len(final),
                      "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
