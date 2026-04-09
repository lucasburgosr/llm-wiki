from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
LOG_PATH = ROOT / "wiki" / "log.md"
VALID_TYPES = {"ingest", "query", "lint"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Append an operational entry to wiki/log.md")
    parser.add_argument("--type", required=True, choices=sorted(VALID_TYPES))
    parser.add_argument("--title", required=True)
    parser.add_argument("--path", required=True)
    parser.add_argument("--summary", default="")
    parser.add_argument("--notes", default="")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if not LOG_PATH.exists():
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        LOG_PATH.write_text("# Registro de la Wiki\n\nHistorial append-only de operaciones de ingest, query y lint.\n", encoding="utf-8")

    today = date.today().isoformat()
    lines = [
        "",
        f"## [{today}] {args.type} | {args.title}",
        "",
        f"Ruta: {args.path}",
    ]

    if args.summary:
        lines.extend(["", f"Resumen: {args.summary}"])

    if args.notes:
        lines.extend(["", f"Notas: {args.notes}"])

    content = "\n".join(lines) + "\n"
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(content)

    print(f"append_log complete: added {args.type} entry for '{args.title}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
