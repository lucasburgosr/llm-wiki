from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WIKI_DIR = ROOT / "wiki"
INDEX_PATH = WIKI_DIR / "index.md"
LOG_PATH = WIKI_DIR / "log.md"
SECTION_LABELS = {
    "analyses": "Analisis",
    "concepts": "Conceptos",
    "entities": "Entidades",
    "sources": "Fuentes",
}


def extract_title_and_summary(path: Path) -> tuple[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = path.stem.replace("-", " ").title()
    summary = ""
    body_lines = lines

    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                body_lines = lines[index + 1 :]
                break

    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("title:"):
            value = stripped.split(":", 1)[1].strip().strip('"').strip("'")
            if value:
                title = value
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            break

    for index, line in enumerate(body_lines):
        if line.strip().lower() == "## summary":
            for candidate in body_lines[index + 1 :]:
                text = candidate.strip()
                if text and not text.startswith("#"):
                    summary = re.sub(r"\s+", " ", text)
                    return title, summary

    for line in body_lines:
        text = line.strip()
        if text and not text.startswith("---") and not text.startswith("#"):
            summary = re.sub(r"\s+", " ", text)
            break

    return title, summary


def collect_pages() -> dict[str, list[tuple[str, str, str]]]:
    grouped: dict[str, list[tuple[str, str, str]]] = {key: [] for key in SECTION_LABELS}

    for path in sorted(WIKI_DIR.rglob("*.md")):
        if path in {INDEX_PATH, LOG_PATH}:
            continue
        rel = path.relative_to(WIKI_DIR)
        top = rel.parts[0] if rel.parts else ""
        if top not in grouped:
            continue
        title, summary = extract_title_and_summary(path)
        grouped[top].append((title, rel.as_posix(), summary))

    return grouped


def render_index(grouped: dict[str, list[tuple[str, str, str]]]) -> str:
    parts = [
        "# Indice de la Wiki",
        "",
        "Este archivo se genera a partir del contenido actual de `wiki/`.",
        "",
        "Corre `python scripts/rebuild_index.py` despues de crear o actualizar paginas de la wiki.",
        "",
    ]

    for key, label in SECTION_LABELS.items():
        parts.append(f"## {label}")
        parts.append("")
        entries = grouped[key]
        if not entries:
            parts.append("Todavia no hay paginas.")
            parts.append("")
            continue

        for title, rel_path, summary in entries:
            line = f"- [{title}]({rel_path})"
            if summary:
                line += f": {summary}"
            parts.append(line)
        parts.append("")

    return "\n".join(parts).rstrip() + "\n"


def main() -> int:
    grouped = collect_pages()
    INDEX_PATH.write_text(render_index(grouped), encoding="utf-8")
    count = sum(len(entries) for entries in grouped.values())
    print(f"rebuild_index complete: indexed {count} page(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
