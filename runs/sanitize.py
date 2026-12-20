"""Scrub personal paths from traces/ and outputs/ so nothing personal ships.

The harnesses themselves print absolute paths into prompts and observations
(smolagents puts the working directory into its system prompt; mini's
trajectory carries every path it touched). Run this before committing
anything under traces/ or outputs/.
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRUB = [(os.path.expanduser("~"), "<home>")]
TEXT_EXT = {".json", ".jsonl", ".txt", ".md", ".sh", ".py", ".yaml", ".yml"}
DIRS = ["traces", "outputs"]


def main():
    changed = 0
    for d in DIRS:
        for root, _dirs, files in os.walk(os.path.join(REPO, d)):
            for fn in files:
                path = os.path.join(root, fn)
                if os.path.splitext(fn)[1] not in TEXT_EXT:
                    continue
                try:
                    text = open(path, encoding="utf-8", errors="replace").read()
                except Exception:
                    continue
                new = text
                for old, new_val in SCRUB[:1]:
                    new = new.replace(old, new_val)
                if new != text:
                    open(path, "w", encoding="utf-8").write(new)
                    changed += 1
    print("sanitized %d files (personal paths -> <home>)" % changed)


if __name__ == "__main__":
    sys.exit(main())
