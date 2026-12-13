#!/usr/bin/env python3
"""Build the docs/ tree for the Zensical site from the lab notes.

Single source of truth stays where it is:
  STEPS.md                     -> progress numbers, roadmap and checklists
  phases/<dir>/, tracks/<dir>/ -> per-phase notes, configs, scripts, images
  assets/cluster-room.jpg      -> hero image

Generated (git-ignored) output:
  docs/index.md, docs/progress.md, docs/phases/**, docs/tracks/**,
  docs/assets/cluster-room.jpg

Usage:
  python3 tools/docs/sync_content.py
  zensical serve        # or: zensical build
"""

from __future__ import annotations

import html
import pathlib
import re
import shutil

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
TEMPLATE = pathlib.Path(__file__).resolve().parent / "index.template.md"

# Section key in STEPS.md -> (source/output folder, short label)
SECTIONS: dict[str, tuple[str, str]] = {
    "Phase 0": ("phases/phase-00-foundations", "Foundations & Design"),
    "Phase 1": ("phases/phase-01-network-bmc", "Network & BMC"),
    "Phase 2": ("phases/phase-02-pxe-maas", "PXE / MAAS / Ubuntu"),
    "Phase 3": ("phases/phase-03-ansible-baseline", "Ansible Baseline"),
    "Phase 4": ("phases/phase-04-gpu-slurm-storage", "GPU, Slurm, Storage"),
    "Phase 5": ("phases/phase-05-verification", "Infrastructure Verification"),
    "Phase 6": ("phases/phase-06-security-handover", "Security & Handover"),
    "Phase 7": ("phases/phase-07-onboarding-access", "Onboarding & Access"),
    "Phase 8": ("phases/phase-08-research-workloads", "Research Workloads"),
    "Phase 9": ("phases/phase-09-audit", "Audit"),
    "Track M": ("tracks/track-m-offline", "Software Without Internet"),
    "Track F": ("tracks/track-f-gpu-fabric", "GPU Fabric & Multi-Node"),
    "Track S": ("tracks/track-s-single-node", "One Machine, For Real"),
    "Track D": ("tracks/track-d-incidents", "Day-Two Incidents"),
}
ORDER = list(SECTIONS)

HEADER_RE = re.compile(r"^## ((?:Phase \d+|Track [A-Z])) · (.+?) \(\d+ / \d+\)$")
ITEM_RE = re.compile(r"^- \[([ xX])\] \*\*(.+?)\*\* (.+)$")

# Never publish these, even if they sit inside a phase folder.
SKIP_NAMES = {".env", ".DS_Store"}
SKIP_SUFFIXES = {".pem", ".key", ".p12", ".crt"}


def parse_steps() -> dict[str, dict]:
    sections: dict[str, dict] = {}
    current = None
    for line in (ROOT / "STEPS.md").read_text(encoding="utf-8").splitlines():
        m = HEADER_RE.match(line)
        if m:
            current = m.group(1)
            sections[current] = {"title": m.group(2), "items": []}
            continue
        m = ITEM_RE.match(line)
        if m and current:
            sections[current]["items"].append(
                {"done": m.group(1).lower() == "x", "id": m.group(2), "text": m.group(3)}
            )
    for sec in sections.values():
        sec["done"] = sum(i["done"] for i in sec["items"])
        sec["total"] = len(sec["items"])
    return sections


def status(done: int, total: int) -> tuple[str, str]:
    if total and done >= total:
        return "done", "Done"
    if done:
        return "active", "In progress"
    return "todo", "Not started"


def pct(done: int, total: int) -> float:
    return (done / total * 100.0) if total else 0.0


def copy_tree(src: pathlib.Path, dst: pathlib.Path) -> None:
    for path in src.rglob("*"):
        rel = path.relative_to(src)
        if any(part in SKIP_NAMES or part.startswith(".") for part in rel.parts):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        target = dst / ("index.md" if rel.as_posix() == "README.md" else rel)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def stub_page(key: str, sec: dict) -> str:
    folder, label = SECTIONS[key]
    lines = [
        f"# {key}: {label}",
        "",
        '!!! note "Not started yet"',
        f"    The notes, configs and logs for this part go in `{folder}/` "
        f"once I get here. The steps below are the plan.",
        "",
        f"## Steps ({sec['done']} / {sec['total']})",
        "",
    ]
    for item in sec["items"]:
        mark = "x" if item["done"] else " "
        lines.append(f"- [{mark}] **{item['id']}** {item['text']}")
    lines.append("")
    return "\n".join(lines)


def roadmap_html(sections: dict[str, dict], prefix: str) -> str:
    """One row per phase, one port per step: filled = done, hollow = to do."""
    out = ['<div class="g-panel">']
    for key in ORDER:
        sec = sections.get(key)
        if not sec:
            continue
        folder, label = SECTIONS[key]
        css, text = status(sec["done"], sec["total"])
        state = f'<small class="is-{css}">{text}</small>' if css != "todo" else ""
        ports = "".join(
            f'<i class="g-port{" on" if item["done"] else ""}" '
            f'title="{html.escape(item["id"])} {html.escape(item["text"])}"></i>'
            for item in sec["items"]
        )
        out.append(
            f'  <a class="g-row" href="{prefix}{folder}/">'
            f'<span class="g-key">{html.escape(key)}</span>'
            f'<span class="g-name">{html.escape(label)}{state}</span>'
            f'<span class="g-ports">{ports}</span>'
            f'<span class="g-count">{sec["done"]}/{sec["total"]}</span>'
            f"</a>"
        )
    out.append("</div>")
    out.append(
        '<p class="g-legend"><i class="g-port on"></i>Step done'
        '<i class="g-port"></i>Not done yet · hover a port to see the step</p>'
    )
    return "\n".join(out)


def progress_page(sections: dict[str, dict], done: int, total: int) -> str:
    lines = [
        "---",
        "title: Progress",
        "---",
        "",
        "# Progress",
        "",
        f"{done} of {total} steps done ({pct(done, total):.1f}%). Next up: {next_step(sections)}.",
        "",
        '<div class="g-progress g-page-progress">',
        f'  <div class="g-bar"><span style="width:{pct(done, total):.1f}%"></span></div>',
        "</div>",
        "",
        roadmap_html(sections, "../"),
        "",
    ]
    for key in ORDER:
        sec = sections.get(key)
        if not sec:
            continue
        folder, label = SECTIONS[key]
        lines += [
            f"## {key} · {label} ({sec['done']} / {sec['total']})",
            "",
            f"[Open notes]({folder}/index.md)",
            "",
        ]
        for item in sec["items"]:
            mark = "x" if item["done"] else " "
            lines.append(f"- [{mark}] **{item['id']}** {item['text']}")
        lines.append("")
    return "\n".join(lines)


def next_step(sections: dict[str, dict]) -> str:
    for key in ORDER:
        for item in sections.get(key, {}).get("items", []):
            if not item["done"]:
                return f"{item['id']} · {item['text']}"
    return "All steps complete"


def main() -> None:
    sections = parse_steps()
    done = sum(s["done"] for s in sections.values())
    total = sum(s["total"] for s in sections.values())
    phases_done = sum(1 for s in sections.values() if s["total"] and s["done"] >= s["total"])

    # Fresh generated folders
    for sub in ("phases", "tracks"):
        shutil.rmtree(DOCS / sub, ignore_errors=True)

    for key in ORDER:
        sec = sections.get(key)
        if not sec:
            continue
        folder, _ = SECTIONS[key]
        src = ROOT / folder
        dst = DOCS / folder
        dst.mkdir(parents=True, exist_ok=True)
        if (src / "README.md").exists():
            copy_tree(src, dst)
        else:
            (dst / "index.md").write_text(stub_page(key, sec), encoding="utf-8")

    (DOCS / "assets").mkdir(parents=True, exist_ok=True)
    hero = ROOT / "assets" / "cluster-room.jpg"
    if hero.exists():
        shutil.copy2(hero, DOCS / "assets" / "cluster-room.jpg")

    (DOCS / "progress.md").write_text(progress_page(sections, done, total), encoding="utf-8")

    page = TEMPLATE.read_text(encoding="utf-8")
    tokens = {
        "{{STEPS_DONE}}": str(done),
        "{{STEPS_TOTAL}}": str(total),
        "{{STEPS_PCT}}": f"{pct(done, total):.1f}",
        "{{SECTIONS_DONE}}": str(phases_done),
        "{{SECTIONS_TOTAL}}": str(len(sections)),
        "{{NEXT_STEP}}": html.escape(next_step(sections)),
        "{{ROADMAP}}": roadmap_html(sections, ""),
    }
    for token, value in tokens.items():
        page = page.replace(token, value)
    (DOCS / "index.md").write_text(page, encoding="utf-8")

    print(f"docs synced: {done} / {total} steps ({pct(done, total):.1f}%), next: {next_step(sections)}")


if __name__ == "__main__":
    main()
