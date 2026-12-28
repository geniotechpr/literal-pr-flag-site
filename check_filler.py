#!/usr/bin/env python3
"""List the template's made-up content that is still in content/, so none of it goes online by accident.

    python check_filler.py

It knows the words and pictures this template came with. It can't tell whether new text is true.
"""

import re
import sys
from pathlib import Path

CONTENT = Path(__file__).resolve().parent / "content"
WORDS = re.compile(
    r"cotorra|ejemplo|inventad[oa]|ficticio|filler|made[- ]up|imaginary|placeholder|template|"
    r"example person|sample (?:project|contact)|(?:doesn|don)[’']t exist|never happened|"
    r"example\.(?:com|org|net)|go(?:es)? here|(?:first|second) tool\b", re.I)
SAMPLES = {"sample-project"}
PICTURES = {"cotorra.png", "cotorra-large.png"}


def leftovers():
    for path in sorted(CONTENT.rglob("*")):
        name = path.relative_to(CONTENT.parent).as_posix()
        if path.name in PICTURES:
            yield f"{name}: a sample picture"
        if path.suffix not in (".md", ".yaml"):
            continue
        if path.parent.name == "projects" and path.stem in SAMPLES:
            yield f"{name}: a sample project. Delete it, or rename it once it tells a real story"
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            line = re.sub(r"(^|\s)# .*", "", line)  # notes to the editor are never published
            if found := WORDS.search(line):
                yield f"{name}, line {number}: “{found[0]}” in: {line.strip()[:90]}"


if __name__ == "__main__":
    found = list(leftovers())
    print("\n".join(found) if found else "No sample content left.")
    if found:
        sys.exit(f"\n{len(found)} things to look at. A few may be fine.")
