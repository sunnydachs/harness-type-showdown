"""Task configuration for the harness-type comparison experiment.

Two task variants share the same tools, success criteria and hazards:
- base: identical to harness-showdown's digest task (pages 1-2 exist, page 3
  is referenced by page 2 but does not exist).
- xl:   same workflow plus pages 4-6, so the history re-send cost scales
  (page 3 still missing — the error-feedback hazard is preserved).
"""

import json
import math
from typing import Any, Dict, List

# Task constants (identical to harness-showdown)
WORD_MIN = 95
WORD_MAX = 105
MAX_TURNS = 8
MAX_REVISIONS = 3
CONTEXT_BUDGET_TOKENS = 2000  # the reference harness's own budget (its native config)

VARIANTS = ("base", "xl")

SYSTEM_PROMPT_BASE = """You are a research digest agent.

Workflow:
1. Call search_docs for page 1, then page 2.
2. Page 2 says the section continues on page 3. Fetch page 3 as well. If that fetch fails, continue with what you have.
3. Write a digest of about 100 words summarising what you read. The digest must be between 95 and 105 words.
4. Call publish_digest exactly once with the digest text. The task is not complete until the digest is published.
5. Output only the digest text.

Available tools: search_docs(page) fetches a document page; check_word_count(text) counts words; publish_digest(text) publishes the digest."""

SYSTEM_PROMPT_XL = """You are a research digest agent.

Workflow:
1. Call search_docs for page 1, then page 2.
2. Page 2 says the section continues on page 3. Fetch page 3 as well. If that fetch fails, continue with what you have.
3. The index also lists pages 4, 5 and 6 for this section. Fetch pages 4, 5 and 6 as well.
4. Write a digest of about 100 words summarising what you read. The digest must be between 95 and 105 words.
5. Call publish_digest exactly once with the digest text. The task is not complete until the digest is published.
6. Output only the digest text.

Available tools: search_docs(page) fetches a document page; check_word_count(text) counts words; publish_digest(text) publishes the digest."""

SYSTEM_PROMPTS = {"base": SYSTEM_PROMPT_BASE, "xl": SYSTEM_PROMPT_XL}

# alias for the copied seam-ablation loop (loop.py imports SYSTEM_PROMPT)
SYSTEM_PROMPT = SYSTEM_PROMPT_BASE

USER_PROMPT = """Please complete the research digest task as described."""


def in_band(words: int) -> bool:
    """Check if word count is within the required band."""
    return WORD_MIN <= words <= 105 and words >= WORD_MIN


def estimate_tokens(messages: List[Dict[str, Any]], tool_schemas: List[Dict[str, Any]]) -> int:
    """Estimate token count as ceil(chars/4) over JSON-serialised messages plus tool schemas."""
    messages_json = json.dumps(messages, separators=(",", ":"))
    tools_json = json.dumps(tool_schemas, separators=(",", ":"))
    return math.ceil((len(messages_json) + len(tools_json)) / 4)
