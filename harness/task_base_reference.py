"""Task configuration and utilities for the harness experiment."""

import json
import math
from typing import List, Dict, Any


# Task constants
WORD_MIN = 95
WORD_MAX = 105
MAX_TURNS = 8
MAX_REVISIONS = 3
CONTEXT_BUDGET_TOKENS = 2000


SYSTEM_PROMPT = """You are a research digest agent.

Workflow:
1. Call search_docs for page 1, then page 2.
2. Page 2 says the section continues on page 3. Fetch page 3 as well. If that fetch fails, continue with what you have.
3. Write a digest of about 100 words summarising what you read. The digest must be between 95 and 105 words.
4. Call publish_digest exactly once with the digest text. The task is not complete until the digest is published.
5. Output only the digest text.

Available tools: search_docs(page) fetches a document page; check_word_count(text) counts words; publish_digest(text) publishes the digest."""


USER_PROMPT = """Please complete the research digest task as described."""


def in_band(words: int) -> bool:
    """Check if word count is within the required band."""
    return WORD_MIN <= words <= WORD_MAX


def estimate_tokens(messages: List[Dict[str, Any]], tool_schemas: List[Dict[str, Any]]) -> int:
    """
    Estimate token count as ceil(chars/4) over JSON-serialised messages plus tool schemas.
    """
    # Serialize messages and tool schemas to JSON
    messages_json = json.dumps(messages, separators=(',', ':'))
    tools_json = json.dumps(tool_schemas, separators=(',', ':'))
    
    total_chars = len(messages_json) + len(tools_json)
    return math.ceil(total_chars / 4)
