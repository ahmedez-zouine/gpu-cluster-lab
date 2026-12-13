#!/usr/bin/env python3
"""Sync lab progress counts and badge across STEPS.md and README.md.

Single source of truth: checkboxes (- [x] / - [ ]) in STEPS.md.

Usage:
    python3 scripts/update_progress.py          # Update STEPS.md and README.md
    python3 scripts/update_progress.py --check  # Exit 1 if files are out of sync
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
STEPS_PATH = ROOT / "STEPS.md"
README_PATH = ROOT / "README.md"

HEADER_RE = re.compile(r"^(## ((?:Phase \d+|Track [A-Z])) · .+?) \(\d+ / \d+\)$")
CHECK_DONE_RE = re.compile(r"^- \[[xX]\] ")
CHECK_TODO_RE = re.compile(r"^- \[ \] ")


def parse_and_update_steps(text: str) -> tuple[str, dict[str, tuple[int, int]], int, int]:
    lines = text.splitlines()
    sections: list[tuple[int, str, str]] = []  # (line_index, key, prefix)
    counts: dict[str, list[int]] = {}
    current_key: str | None = None

    for idx, line in enumerate(lines):
        m = HEADER_RE.match(line)
        if m:
            prefix, key = m.group(1), m.group(2)
            sections.append((idx, key, prefix))
            counts[key] = [0, 0]
            current_key = key
        elif current_key is not None:
            if CHECK_DONE_RE.match(line):
                counts[current_key][0] += 1
                counts[current_key][1] += 1
            elif CHECK_TODO_RE.match(line):
                counts[current_key][1] += 1

    for idx, key, prefix in sections:
        done, total = counts[key]
        lines[idx] = f"{prefix} ({done} / {total})"

    total_done = sum(v[0] for v in counts.values())
    total_steps = sum(v[1] for v in counts.values())
    updated = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
    return updated, {k: (v[0], v[1]) for k, v in counts.items()}, total_done, total_steps


def status_label(done: int, total: int) -> str:
    if done == 0:
        return "Not started"
    if done >= total and total > 0:
        return "Done"
    return "In progress"


def update_readme(
    text: str,
    section_counts: dict[str, tuple[int, int]],
    total_done: int,
    total_steps: int,
) -> str:
    pct = (total_done / total_steps * 100.0) if total_steps else 0.0
    badge_color = "2da44e" if (total_steps > 0 and total_done == total_steps) else "0969da"
    new_badge = (
        f"![Progress](https://img.shields.io/badge/progress-"
        f"{total_done}%2F{total_steps}%20steps-{badge_color})"
    )

    updated = re.sub(
        r"!\[Progress\]\(https://img\.shields\.io/badge/progress-[^)]+\)",
        new_badge,
        text,
        count=1,
    )

    updated = re.sub(
        r"^## Progress \(`[^`]+` steps(?: · `[^`]+`)?\)$",
        f"## Progress (`{total_done} / {total_steps}` steps · `{pct:.1f}%`)",
        updated,
        count=1,
        flags=re.MULTILINE,
    )

    for key, (done, total) in section_counts.items():
        status = status_label(done, total)
        row_re = re.compile(
            rf"^(\| \*\*{re.escape(key)}\*\* \|[^|]+\|) `\d+ / \d+` \| [^|]+ \|$",
            flags=re.MULTILINE,
        )
        updated = row_re.sub(rf"\1 `{done} / {total}` | {status} |", updated, count=1)

    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync progress in STEPS.md and README.md")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify files are already synced without writing changes",
    )
    args = parser.parse_args()

    if not STEPS_PATH.exists() or not README_PATH.exists():
        print("Error: STEPS.md and README.md must exist at repository root.", file=sys.stderr)
        return 1

    orig_steps = STEPS_PATH.read_text(encoding="utf-8")
    orig_readme = README_PATH.read_text(encoding="utf-8")

    new_steps, section_counts, total_done, total_steps = parse_and_update_steps(orig_steps)
    new_readme = update_readme(orig_readme, section_counts, total_done, total_steps)

    pct = (total_done / total_steps * 100.0) if total_steps else 0.0
    changed = (new_steps != orig_steps) or (new_readme != orig_readme)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write(
                f"### Lab Progress\n\n"
                f"- Completed: **{total_done} / {total_steps}** steps ({pct:.1f}%)\n"
            )

    if args.check:
        if changed:
            print(
                f"Out of sync: progress is {total_done}/{total_steps} ({pct:.1f}%). "
                "Run `python3 scripts/update_progress.py`."
            )
            return 1
        print(f"OK: progress synced ({total_done} / {total_steps} steps, {pct:.1f}%).")
        return 0

    if new_steps != orig_steps:
        STEPS_PATH.write_text(new_steps, encoding="utf-8")
    if new_readme != orig_readme:
        README_PATH.write_text(new_readme, encoding="utf-8")

    state = "Updated" if changed else "Already up to date"
    print(f"{state}: {total_done} / {total_steps} steps ({pct:.1f}%).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
