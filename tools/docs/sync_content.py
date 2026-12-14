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
SKIP_PREFIXES = (".env.", "id_rsa", "id_ed25519")
SKIP_SUFFIXES = {".pem", ".key", ".p12", ".crt", ".pdf"}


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
        if any(
            part in SKIP_NAMES or part.startswith(".") or part.startswith(SKIP_PREFIXES)
            for part in rel.parts
        ):
            continue
        if path.suffix.lower() in SKIP_SUFFIXES:
            continue
        target = dst / ("index.md" if rel.as_posix() == "README.md" else rel)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def inject_page_progress(md_path: pathlib.Path, key: str, sec: dict) -> None:
    """Insert a compact live progress bar under the H1 on synced phase/track pages."""
    css, state_text = status(sec["done"], sec["total"])
    sec_pct = pct(sec["done"], sec["total"])
    strip = (
        '\n<div class="g-page-progress">'
        f'<small class="g-pill-state is-{css}">{state_text}</small>'
        f'<div class="g-bar"><span style="width:{sec_pct:.1f}%"></span></div>'
        f'<span class="g-sec-pct">{sec["done"]} / {sec["total"]} steps &middot; {sec_pct:.0f}%</span>'
        '<a class="g-sec-link" href="../../progress/">Checklist &rarr;</a>'
        "</div>\n"
    )
    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        if line.startswith("# "):
            updated = "\n".join(lines[: idx + 1]) + "\n" + strip + "\n".join(lines[idx + 1 :])
            if text.endswith("\n") and not updated.endswith("\n"):
                updated += "\n"
            md_path.write_text(updated, encoding="utf-8")
            return


def area_tag(sections: dict[str, dict], keys: list[str], label: str) -> str:
    done = sum(sections.get(k, {}).get("done", 0) for k in keys)
    total = sum(sections.get(k, {}).get("total", 0) for k in keys)
    if total and done >= total:
        return f"{label} &middot; Done"
    if done > 0:
        return f"{label} &middot; {done}/{total}"
    return label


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


def roadmap_html(sections: dict[str, dict], prefix: str, next_id: str = "", interactive: bool = True) -> str:
    """One row per phase, one capsule LED per step: green = done, accent = next, soft = to do."""
    out = ['<div data-roadmap-root>']
    if interactive:
        phase_count = sum(1 for k in sections if k.startswith("Phase"))
        track_count = sum(1 for k in sections if k.startswith("Track"))
        out.append(
            '<div class="g-section-head">'
            '<div><h2 class="g-h" id="roadmap">Roadmap</h2>'
            '<p class="g-sub">10 core phases and 4 side tracks. Hover any step indicator or click a row to open its notes.</p></div>'
            '<div class="g-seg" role="group" aria-label="Filter roadmap sections">'
            f'<button type="button" class="g-seg-btn is-active" data-roadmap-filter="all" aria-pressed="true">All <span>{len(sections)}</span></button>'
            f'<button type="button" class="g-seg-btn" data-roadmap-filter="phase" aria-pressed="false">Phases <span>{phase_count}</span></button>'
            f'<button type="button" class="g-seg-btn" data-roadmap-filter="track" aria-pressed="false">Tracks <span>{track_count}</span></button>'
            "</div></div>"
        )
    out.append('<div class="g-panel-wrap">')
    out.append(
        '<div class="g-panel-topbar">'
        '<span class="g-port-readout" data-port-readout>Hover any step dot to preview its title</span>'
        '<span class="g-panel-legend">'
        '<span><i class="g-port on"></i>Done</span>'
        '<span><i class="g-port next"></i>Next</span>'
        '<span><i class="g-port"></i>To do</span>'
        "</span></div>"
    )
    for key in ORDER:
        sec = sections.get(key)
        if not sec:
            continue
        folder, label = SECTIONS[key]
        group = "phase" if key.startswith("Phase") else "track"
        css, text = status(sec["done"], sec["total"])
        state = f'<small class="g-state-pill is-{css}">{text}</small>' if css != "todo" else ""
        port_tags = []
        for item in sec["items"]:
            if item["done"]:
                pcls = "g-port on"
            elif next_id and item["id"] == next_id:
                pcls = "g-port next"
            else:
                pcls = "g-port"
            port_tags.append(
                f'<i class="{pcls}" '
                f'data-step="{html.escape(item["id"])} · {html.escape(item["text"])}" '
                f'title="{html.escape(item["id"])} · {html.escape(item["text"])}"></i>'
            )
        ports = "".join(port_tags)
        out.append(
            f'<a class="g-row" href="{prefix}{folder}/" data-group="{group}" data-state="{css}">'
            f'<span class="g-key">{html.escape(key)}</span>'
            f'<span class="g-name">{html.escape(label)}{state}</span>'
            f'<span class="g-ports">{ports}</span>'
            f'<span class="g-count">{sec["done"]}/{sec["total"]}<i class="g-row-arrow" aria-hidden="true">&rarr;</i></span>'
            f"</a>"
        )
    out.append("</div>")
    out.append("</div>")
    return "\n".join(out)


def next_step_info(sections: dict[str, dict]) -> tuple[str, str, str, str]:
    """Return (label, step_id, folder, section_key) for the active or next incomplete step."""
    # Prefer a section currently in progress (0 < done < total), then follow STEPS.md order.
    in_progress = [
        k for k in sections if 0 < sections[k].get("done", 0) < sections[k].get("total", 0)
    ]
    search_order = in_progress + [k for k in sections if k not in in_progress]
    for key in search_order:
        for item in sections.get(key, {}).get("items", []):
            if not item["done"]:
                folder, _ = SECTIONS[key]
                return f"{item['id']} · {item['text']}", item["id"], folder, key
    return "All steps complete", "", "phases/phase-00-foundations", "Phase 0"


def next_step(sections: dict[str, dict]) -> str:
    return next_step_info(sections)[0]


def render_section_block(key: str, sec: dict, next_id: str) -> list[str]:
    folder, label = SECTIONS[key]
    group = "phase" if key.startswith("Phase") else "track"
    css, state_text = status(sec["done"], sec["total"])
    sec_pct = pct(sec["done"], sec["total"])
    lines = [
        f"### {key} · {label}",
        "",
        f'<div class="g-sec-block" data-sec-block data-group="{group}" data-state="{css}">',
        '<div class="g-sec-bar-row">',
        f'<small class="g-pill-state is-{css}">{state_text}</small>',
        f'<div class="g-bar"><span style="width:{sec_pct:.1f}%"></span></div>',
        f'<span class="g-sec-pct">{sec["done"]}/{sec["total"]} &middot; {sec_pct:.0f}%</span>',
        f'<a class="g-sec-link" href="{folder}/">Open notes &rarr;</a>',
        "</div>",
        '<div class="g-step-list">',
    ]
    for item in sec["items"]:
        is_next = (not item["done"]) and item["id"] == next_id
        step_cls = "g-step"
        if item["done"]:
            step_cls += " is-done"
        elif is_next:
            step_cls += " is-next"
        mark = "&#10003;" if item["done"] else ("&rarr;" if is_next else "")
        next_tag = '<span class="g-step-next">Next</span>' if is_next else ""
        lines.append(
            f'<div class="{step_cls}" data-step-item data-done="{"1" if item["done"] else "0"}">'
            f'<span class="g-step-box" aria-hidden="true">{mark}</span>'
            f'<span class="g-step-id">{html.escape(item["id"])}</span>'
            f'<span class="g-step-text">{html.escape(item["text"])}{next_tag}</span>'
            f"</div>"
        )
    lines.extend([
        "</div>",
        "</div>",
        "",
    ])
    return lines


def progress_page(sections: dict[str, dict], done: int, total: int) -> str:
    todo = total - done
    phase_keys = [k for k in ORDER if k.startswith("Phase") and k in sections]
    track_keys = [k for k in ORDER if k.startswith("Track") and k in sections]

    next_label, next_id, next_folder, _ = next_step_info(sections)
    overall_pct = pct(done, total)
    next_link = (
        f'<a class="g-prog-next" href="{next_folder}/">Next: {html.escape(next_label)} &rarr;</a>'
        if next_folder
        else f'<span class="g-prog-next">{html.escape(next_label)}</span>'
    )

    out = [
        "---",
        "title: Progress",
        "---",
        "",
        "# Lab Progress",
        "",
        '<div class="g-prog-strip" data-progress-page>',
        '<div class="g-prog-row">',
        f'<span class="g-prog-metric"><strong>{done} / {total}</strong> steps &middot; {overall_pct:.1f}%</span>',
        next_link,
        "</div>",
        f'<div class="g-bar"><span style="width:{overall_pct:.1f}%"></span></div>',
        '<div class="g-prog-filters" role="group" aria-label="Filter by status">',
        f'<button type="button" class="g-filter-btn is-active" data-progress-filter="all" aria-pressed="true">All ({total})</button>',
        f'<button type="button" class="g-filter-btn" data-progress-filter="done" aria-pressed="false">Done ({done})</button>',
        f'<button type="button" class="g-filter-btn" data-progress-filter="todo" aria-pressed="false">Left ({todo})</button>',
        "</div>",
        "</div>",
        "",
        "## Core Phases",
        "",
    ]

    for key in phase_keys:
        out.extend(render_section_block(key, sections[key], next_id))

    out.extend([
        "## Side Tracks",
        "",
    ])

    for key in track_keys:
        out.extend(render_section_block(key, sections[key], next_id))

    out.extend([
        '<div class="g-empty" data-progress-empty hidden>No steps in this view. Switch back to All.</div>',
        "",
    ])
    return "\n".join(out)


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
            inject_page_progress(dst / "index.md", key, sec)
        else:
            (dst / "index.md").write_text(stub_page(key, sec), encoding="utf-8")

    (DOCS / "assets").mkdir(parents=True, exist_ok=True)
    for hero_name in ("cluster-room-light.png", "cluster-room.jpg"):
        hero = ROOT / "assets" / hero_name
        if hero.exists():
            shutil.copy2(hero, DOCS / "assets" / hero_name)

    (DOCS / "progress.md").write_text(progress_page(sections, done, total), encoding="utf-8")

    next_label, next_id, next_folder, next_key = next_step_info(sections)
    next_sec_done = sections.get(next_key, {}).get("done", 0)
    if not next_id:
        next_cta = "Browse notes"
    elif next_sec_done == 0:
        next_cta = f"Start {next_key}"
    else:
        next_cta = f"Continue {next_key}"

    pxe_link = (
        "phases/phase-02-pxe-maas/"
        if (ROOT / "phases/phase-02-pxe-maas/README.md").exists()
        else "phases/phase-00-foundations/"
    )

    page = TEMPLATE.read_text(encoding="utf-8")
    tokens = {
        "{{STEPS_DONE}}": str(done),
        "{{STEPS_TOTAL}}": str(total),
        "{{STEPS_PCT}}": f"{pct(done, total):.1f}",
        "{{SECTIONS_DONE}}": str(phases_done),
        "{{SECTIONS_TOTAL}}": str(len(sections)),
        "{{NEXT_STEP}}": html.escape(next_label),
        "{{NEXT_FOLDER}}": next_folder,
        "{{NEXT_CTA}}": html.escape(next_cta),
        "{{ROADMAP}}": roadmap_html(sections, "", next_id=next_id),
        "{{AREA_PHASE_1}}": area_tag(sections, ["Phase 1"], "Phase 1"),
        "{{AREA_PXE_LINK}}": pxe_link,
        "{{AREA_PXE_TAG}}": area_tag(sections, ["Phase 0", "Phase 2"], "Phase 0 &middot; 2"),
        "{{AREA_PHASE_3}}": area_tag(sections, ["Phase 3"], "Phase 3"),
        "{{AREA_PHASE_4}}": area_tag(sections, ["Phase 4"], "Phase 4"),
        "{{AREA_TRACK_F}}": area_tag(sections, ["Track F"], "Track F"),
        "{{AREA_TRACK_D}}": area_tag(sections, ["Track D"], "Track D"),
    }
    for token, value in tokens.items():
        page = page.replace(token, value)
    (DOCS / "index.md").write_text(page, encoding="utf-8")

    print(f"docs synced: {done} / {total} steps ({pct(done, total):.1f}%), next: {next_step(sections)}")


if __name__ == "__main__":
    main()
