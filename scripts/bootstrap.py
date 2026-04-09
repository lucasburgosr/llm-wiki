from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


DIRECTORIES = [
    ROOT / "raw",
    ROOT / "raw" / "assets",
    ROOT / "ops",
    ROOT / "ops" / "ingest",
    ROOT / "wiki",
    ROOT / "wiki" / "analyses",
    ROOT / "wiki" / "concepts",
    ROOT / "wiki" / "entities",
    ROOT / "wiki" / "sources",
    ROOT / "templates",
    ROOT / "scripts",
]


SEED_FILES = {
    ROOT / "wiki" / "index.md": """# Indice de la Wiki

Este archivo se genera a partir del contenido actual de `wiki/`.

Corre `python scripts/rebuild_index.py` despues de crear o actualizar paginas de la wiki.

## Analisis

Todavia no hay paginas.

## Conceptos

Todavia no hay paginas.

## Entidades

Todavia no hay paginas.

## Fuentes

Todavia no hay paginas.
""",
    ROOT / "wiki" / "log.md": """# Registro de la Wiki

Historial append-only de operaciones de ingest, query y lint.
""",
}


def main() -> int:
    created_dirs = 0
    created_files = 0

    for directory in DIRECTORIES:
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
            created_dirs += 1

    for path, content in SEED_FILES.items():
        if not path.exists():
            path.write_text(content, encoding="utf-8")
            created_files += 1

    print(f"bootstrap complete: created {created_dirs} directories and {created_files} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
