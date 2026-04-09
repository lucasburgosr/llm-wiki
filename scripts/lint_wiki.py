from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
WIKI_DIR = ROOT / "wiki"
INDEX_PATH = WIKI_DIR / "index.md"
LOG_PATH = WIKI_DIR / "log.md"
ALLOWED_TOP_LEVEL = {"analyses", "concepts", "entities", "sources"}
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def iter_pages() -> list[Path]:
    return sorted(
        path
        for path in WIKI_DIR.rglob("*.md")
        if path not in {INDEX_PATH, LOG_PATH}
    )


def check_unexpected_placement(pages: list[Path]) -> list[str]:
    issues: list[str] = []
    for path in pages:
        rel = path.relative_to(WIKI_DIR)
        if len(rel.parts) < 2 or rel.parts[0] not in ALLOWED_TOP_LEVEL:
            issues.append(f"unexpected placement: {rel.as_posix()}")
    return issues


def check_broken_links(pages: list[Path]) -> list[str]:
    issues: list[str] = []
    for path in pages:
        text = path.read_text(encoding="utf-8")
        for target in MARKDOWN_LINK_RE.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if target.startswith("#"):
                continue
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                issues.append(f"link escapes repo: {path.relative_to(ROOT).as_posix()} -> {target}")
                continue
            if not resolved.exists():
                issues.append(f"broken link: {path.relative_to(ROOT).as_posix()} -> {target}")
    return issues


def check_missing_from_index(pages: list[Path]) -> list[str]:
    if not INDEX_PATH.exists():
        return ["missing file: wiki/index.md"]

    index_text = INDEX_PATH.read_text(encoding="utf-8")
    issues: list[str] = []
    for path in pages:
        rel = path.relative_to(WIKI_DIR).as_posix()
        if f"]({rel})" not in index_text:
            issues.append(f"missing from index: {rel}")
    return issues


def check_simple_orphans(pages: list[Path]) -> list[str]:
    inbound_counts = {path.relative_to(WIKI_DIR).as_posix(): 0 for path in pages}

    for path in pages:
        text = path.read_text(encoding="utf-8")
        for target in MARKDOWN_LINK_RE.findall(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            target_path = (path.parent / target).resolve()
            if target_path.exists():
                try:
                    rel = target_path.relative_to(WIKI_DIR).as_posix()
                except ValueError:
                    continue
                if rel in inbound_counts:
                    inbound_counts[rel] += 1

    issues: list[str] = []
    for rel, count in sorted(inbound_counts.items()):
        if count == 0:
            issues.append(f"orphan page: {rel}")
    return issues


def main() -> int:
    pages = iter_pages()
    issues = []
    issues.extend(check_unexpected_placement(pages))
    issues.extend(check_broken_links(pages))
    issues.extend(check_missing_from_index(pages))
    issues.extend(check_simple_orphans(pages))

    if issues:
        print("lint failed:")
        for issue in issues:
            print(f"- {issue}")
        return 1

    print(f"lint passed: checked {len(pages)} page(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
