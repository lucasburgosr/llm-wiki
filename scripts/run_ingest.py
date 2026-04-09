from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from source_utils import ROOT, extract_source


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Ejecuta la ingesta completa: extraccion, draft e integracion con Codex."
    )
    parser.add_argument("input", help="Ruta de la fuente, por ejemplo raw/archivo.pdf")
    parser.add_argument("--overwrite", action="store_true", help="Sobrescribe la source page si ya existe")
    parser.add_argument("--prepare-only", action="store_true", help="Corre solo extraccion y draft, sin invocar Codex")
    parser.add_argument("--model", default="", help="Modelo opcional para codex exec")
    return parser


def run_step(command: list[str], label: str) -> None:
    print(f"[run_ingest] {label}")
    completed = subprocess.run(command, cwd=ROOT)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def build_codex_prompt(source_path: str, draft_path: str, slug: str) -> str:
    return f"""Ingeri la fuente `{source_path}` siguiendo `AGENTS.md`.

Contexto ya preparado por scripts:
- source page draft: `{draft_path}`
- artefactos de extraccion y sugerencias: `ops/ingest/{slug}.json`, `ops/ingest/{slug}.txt`, `ops/ingest/{slug}-suggestions.json`

Tareas:
1. Revisar `wiki/index.md` y las paginas relacionadas sugeridas.
2. Curar la source page draft y dejarla en estado utilizable para la wiki.
3. Actualizar conceptos, entidades o analyses afectados si corresponde.
4. Crear paginas nuevas solo si hace falta y sin duplicar contenido existente.
5. Correr `python scripts/rebuild_index.py`.
6. Agregar una entrada de tipo `ingest` a `wiki/log.md` con `python scripts/append_log.py`.
7. Cerrar con un resumen breve de cambios y dudas abiertas.

Reglas:
- `raw/` es read-only.
- No dejes la fuente aislada: integrala en la wiki existente.
- No inventes certeza si la fuente es ambigua o limitada.
- Manten la documentacion operativa en castellano.
"""


def main() -> int:
    args = build_parser().parse_args()

    result = extract_source(args.input)
    draft_path = ROOT / "wiki" / "sources" / f"{result.slug}.md"
    summary_path = ROOT / "ops" / "ingest" / f"{result.slug}-codex-summary.txt"

    run_step([sys.executable, "scripts/extract_source.py", args.input], "Extrayendo texto y metadatos")

    ingest_command = [sys.executable, "scripts/ingest_source.py", args.input]
    if args.overwrite:
        ingest_command.append("--overwrite")
    run_step(ingest_command, "Generando borrador de source page")

    if args.prepare_only:
        print("[run_ingest] Preparacion completa. No se invoco Codex.")
        print(f"[run_ingest] Draft listo en {draft_path.relative_to(ROOT)}")
        return 0

    codex_binary = shutil.which("codex")
    if not codex_binary:
        raise SystemExit("run_ingest aborted: no se encontro 'codex' en PATH")

    codex_command = [
        codex_binary,
        "exec",
        "--cd",
        str(ROOT),
        "--skip-git-repo-check",
        "--sandbox",
        "workspace-write",
        "--output-last-message",
        str(summary_path),
    ]
    if args.model:
        codex_command.extend(["--model", args.model])
    codex_command.append(build_codex_prompt(args.input, draft_path.relative_to(ROOT).as_posix(), result.slug))

    run_step(codex_command, "Invocando Codex para integrar la fuente")
    print(f"[run_ingest] Ingesta completa. Resumen final en {summary_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
