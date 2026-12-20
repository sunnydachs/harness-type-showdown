"""Deterministic pages for both task variants.

base: identical to harness-showdown (imported from its tools.py copy) — pages
      {1, 2} exist, page 3 is referenced by page 2 but absent.
xl:   the same seeded sentence pool repeated six times, split across pages
      {1, 2, 4, 5, 6}; page 3 is still absent so the error-feedback hazard is
      preserved, and the extra pages scale the history re-send cost.
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # noqa: E402
from tools import _SENTENCES, _SEED, page1_text, page2_text  # noqa: E402,F401  (re-export)

PAGES_BASE = {1: page1_text, 2: page2_text}

# Build XL pages deterministically: pool * 6, seeded shuffle, split across
# five pages. Page 2 carries the same dangling reference to page 3.
_rng = random.Random(_SEED + 1)
_order = list(range(len(_SENTENCES) * 6))
_rng.shuffle(_order)
_lines = [_SENTENCES[i % len(_SENTENCES)] for i in _order]
_chunks = [_lines[i::5] for i in range(5)]  # round-robin split keeps pages equal

_page_ids = [1, 2, 4, 5, 6]
PAGES_XL = {pid: " ".join(_chunks[i]) for i, pid in enumerate(_page_ids)}
PAGES_XL[2] = PAGES_XL[2] + " This section continues on page 3 for the complete details."


def get_pages(variant: str) -> dict:
    if variant == "base":
        return dict(PAGES_BASE)
    if variant == "xl":
        return dict(PAGES_XL)
    raise ValueError("unknown variant: %s" % variant)
