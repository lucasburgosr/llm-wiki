from __future__ import annotations

import argparse

from source_utils import extract_source, write_extraction_artifacts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extrae texto y metadatos basicos de una fuente en raw/")
    parser.add_argument("input", help="Ruta de la fuente, por ejemplo raw/archivo.pdf")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    result = extract_source(args.input)
    json_path, text_path = write_extraction_artifacts(result)

    print(f"extract_source complete: {result.source_path}")
    print(f"title: {result.title}")
    print(f"slug: {result.slug}")
    print(f"type: {result.source_type}")
    print(f"pages: {result.page_count if result.page_count is not None else 'n/a'}")
    print(f"chars: {result.char_count}")
    print(f"json: {json_path}")
    print(f"text: {text_path}")
    if result.extraction_notes:
        print("notes:")
        for note in result.extraction_notes:
            print(f"- {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
