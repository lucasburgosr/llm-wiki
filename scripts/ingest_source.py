from __future__ import annotations

import argparse

from source_utils import (
    ROOT,
    build_source_draft,
    build_suggestions,
    extract_source,
    write_extraction_artifacts,
    write_suggestion_artifact,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Genera un borrador de source page a partir de una fuente en raw/")
    parser.add_argument("input", help="Ruta de la fuente, por ejemplo raw/archivo.pdf")
    parser.add_argument("--overwrite", action="store_true", help="Sobrescribe la source page si ya existe")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    result = extract_source(args.input)
    json_path, text_path = write_extraction_artifacts(result)
    suggestions = build_suggestions(result)
    suggestion_path = write_suggestion_artifact(result, suggestions)

    target = ROOT / "wiki" / "sources" / f"{result.slug}.md"
    if target.exists() and not args.overwrite:
        raise SystemExit(
            f"ingest_source aborted: {target.relative_to(ROOT)} already exists. "
            "Use --overwrite to replace the draft."
        )

    target.write_text(
        build_source_draft(result, json_path, text_path, suggestion_path, suggestions),
        encoding="utf-8",
    )

    print(f"ingest_source complete: draft created at {target.relative_to(ROOT)}")
    print(f"artifact json: {json_path.relative_to(ROOT)}")
    print(f"artifact text: {text_path.relative_to(ROOT)}")
    print(f"artifact suggestions: {suggestion_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
