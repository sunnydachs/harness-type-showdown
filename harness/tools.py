"""Deterministic tools for the harness experiment."""

import json
import random
from typing import Any, Dict, List


class ToolError(Exception):
    """Raised when a tool encounters a domain error (e.g., page not found)."""
    pass


# Fixed seed for deterministic page generation
_SEED = 42

# Pool of sentences to build page text from. On-topic filler: the fictional
# internal research digest pipeline this task is about.
_SENTENCES = [
    "The internal research digest pipeline processes papers through a series of automated stages.",
    "Each stage uses a language model with a strict context window to maintain focus.",
    "Tool calls are the primary interface between the model and the document store.",
    "The harness manages the conversation loop and enforces budget constraints.",
    "Verification loops catch outputs that fall outside the required word count band.",
    "A publish gate prevents out-of-band digests from being recorded as final.",
    "Stall detection stops runs that re-read the same page without progress.",
    "Cost per solved task is measured in tokens and wall-clock time.",
    "Context windows limit how much history the model can see at once.",
    "The pipeline emits structured traces for every model request and response.",
    "Agents that respect the budget complete more often than those that do not.",
    "Error feedback lets the model recover from tool failures instead of crashing.",
    "Truncation replaces old tool results with placeholders to fit the budget.",
    "The word count band is ninety-five to one hundred five words inclusive.",
    "Maximum revisions allowed is three before the run must accept or fail.",
    "Maximum turns per run is eight including both model and tool calls.",
    "Reviewers read only the published artefact, never the intermediate steps.",
    "A digest that skips verification looks identical to one that verified it.",
    "Silent failures surface only when the wire is recorded and replayed.",
    "Retry policies live around the model call, not inside the prompt.",
    "Permission gates sit between the model's request and the side effect.",
    "The document store keeps one canonical copy of every indexed page.",
    "Pagination exists so that no single page overflows the retrieval tool.",
    "The index occasionally references pages that were never written.",
    "Summaries written from a trimmed view are shorter but still on topic.",
    "Every recorded call carries the run label so cells stay diffable.",
    "Analysts recompute every published number from the raw traces.",
    "The budget counts characters over four because exact tokenisers drift.",
    "A run that hits the turn cap reports what it finished with.",
    "Digests are graded mechanically so that success is never a judgement call.",
    "The loop ends when the model answers without asking for a tool.",
    "Tool results are appended as messages, never spliced into the prompt.",
    "The same seed builds the same pages on every machine and every run.",
    "Readers who want the numbers should run the analyzer themselves.",
    "Bad publishes are the metric the safety seam exists to drive down.",
    "The gap between a bare loop and a harness is measured in these pages.",
]

# Deterministic page construction: a seeded shuffle of the sentence pool,
# repeated three times, split across two pages. Two runs of the program build
# byte-identical pages, and two full pages overflow the emulated context
# window (that overflow is what seam S2 is measured against).
_rng = random.Random(_SEED)
_order = list(range(len(_SENTENCES) * 3))
_rng.shuffle(_order)
_lines = [_SENTENCES[i % len(_SENTENCES)] for i in _order]
_half = len(_lines) // 2

page1_text = " ".join(_lines[:_half])
page2_text = (" ".join(_lines[_half:])
              + " This section continues on page 3 for the complete details.")

PAGE_COUNT = 2
PAGES = {
    1: page1_text,
    2: page2_text,
}


def search_docs(page: int) -> Dict[str, Any]:
    """Search for a document page by number."""
    if page not in PAGES:
        raise ToolError(f"Page {page} not found")
    return {"page": page, "text": PAGES[page]}


def check_word_count(text: str) -> Dict[str, int]:
    """Count words in the given text."""
    return {"word_count": count_words(text)}


def publish_digest(text: str) -> Dict[str, Any]:
    """Publish a digest text."""
    return {"published": True, "digest": text}


def count_words(text: str) -> int:
    """Count words in text (split on whitespace)."""
    if not text or not text.strip():
        return 0
    return len(text.strip().split())


TOOLS = {
    "search_docs": search_docs,
    "check_word_count": check_word_count,
    "publish_digest": publish_digest,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "Search for a document page by number",
            "parameters": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer", "description": "Page number to retrieve"}
                },
                "required": ["page"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_word_count",
            "description": "Count words in the given text",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to count words in"}
                },
                "required": ["text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "publish_digest",
            "description": "Publish a digest text",
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Digest text to publish"}
                },
                "required": ["text"],
            },
        },
    },
]
