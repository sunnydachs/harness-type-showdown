"""smolagents CodeAgent arm — code-as-action harness, native configuration.

The model writes Python that calls the three tools. Tool errors are raised as
Python exceptions inside the code executor; smolagents surfaces the error
message back to the model as the observation (its native behaviour).
Every LLM call goes through the recorder proxy (OPENAI_API_BASE).
"""

import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))

import task as task_mod  # noqa: E402
from pages import get_pages  # noqa: E402

from smolagents import CodeAgent, OpenAIServerModel, tool

PUBLISHED = []


@tool
def search_docs(page: int) -> str:
    """Fetch a document page by page number.

    Args:
        page: Page number to fetch.
    """
    pages = get_pages(VARIANT)
    if page not in pages:
        raise ValueError("Page %d not found" % page)
    return pages[page]


@tool
def check_word_count(text: str) -> str:
    """Count words in the given text.

    Args:
        text: Text to count words in.
    """
    return "%d words" % len(text.split())


@tool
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
    run_label = sys.argv[2] if len(sys.argv) > 2 else "smolagents-%s-%d" % (variant, int(time.time()))
    VARIANT = variant

    model = OpenAIServerModel(
        model_id=os.environ.get("MODEL_ID", "qwen/qwen4-35b-a3b"),
        api_base=os.environ.get("OPENAI_API_BASE", "http://127.0.0.1:8118/v1"),
        api_key=os.environ.get("OPENAI_API_KEY", "dummy"),
    )
    agent = CodeAgent(tools=[search_docs, check_word_count, publish_digest],
                      model=model)  # native default max_steps (20)

    t0 = time.time()
    try:
        final = agent.run(task_mod.SYSTEM_PROMPTS[variant])
        outcome_final = (final or "").strip()
    except Exception as e:  # noqa: BLE001 - record the failure shape as the outcome
        print(json.dumps({"arm": "smolagents", "variant": variant, "run": run_label,
                          "outcome": "AGENT-ERROR", "detail": str(e)[:200]}))
        return

    published = PUBLISHED[-1] if PUBLISHED else ""
    words = len(published.split())
    outcome = "PUBLISHED" if published and task_mod.in_band(words) else (
        "OUT-OF-BAND-FINAL" if outcome_final and not published else
        "SILENT-FINISH" if not published else "BAD-PUBLISH")
    print(json.dumps({"arm": "smolagents", "variant": variant, "run": run_label,
                      "outcome": outcome, "published_words": words,
                      "in_band": task_mod.in_band(words),
                      "wall_s": round(time.time() - t0, 1)}))


if __name__ == "__main__":
    main()
