from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "raw"
OPS_INGEST_DIR = ROOT / "ops" / "ingest"
WIKI_DIR = ROOT / "wiki"
INDEX_PATH = WIKI_DIR / "index.md"
LOG_PATH = WIKI_DIR / "log.md"
TOKEN_RE = re.compile(r"[a-z0-9]+")
TITLE_CASE_RE = re.compile(r"\b(?:[A-Z]{2,}(?:-\d+(?:\.\d+)?)?s?|(?:[A-Z][a-zA-Z0-9]+(?:[- ][A-Z][a-zA-Z0-9]+){0,4}))\b")
PAGE_TYPE_LABELS = {
    "analyses": "analysis",
    "concepts": "concept",
    "entities": "entity",
    "sources": "source",
}
STOPWORDS = {
    "a",
    "about",
    "across",
    "after",
    "all",
    "also",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "been",
    "between",
    "both",
    "but",
    "by",
    "can",
    "de",
    "do",
    "does",
    "during",
    "each",
    "even",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "it",
    "its",
    "la",
    "los",
    "more",
    "not",
    "of",
    "on",
    "or",
    "our",
    "out",
    "that",
    "the",
    "their",
    "them",
    "these",
    "this",
    "through",
    "to",
    "under",
    "using",
    "various",
    "we",
    "what",
    "when",
    "where",
    "which",
    "while",
    "with",
}
MONTH_NAMES = {
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
}
GENERIC_SECTION_TERMS = {
    "abstract",
    "accepted",
    "appendix",
    "conclusion",
    "discussion",
    "figure",
    "figures",
    "introduction",
    "keyword",
    "keywords",
    "method",
    "methods",
    "references",
    "result",
    "results",
    "summary",
    "table",
}
GENERIC_ORG_TERMS = {
    "academy",
    "academia",
    "author",
    "authors",
    "centre",
    "center",
    "college",
    "department",
    "faculty",
    "institute",
    "laboratory",
    "lab",
    "school",
    "society",
    "university",
}
GENERIC_CONCEPT_LEADS = {
    "analyzing",
    "assessing",
    "comparing",
    "detecting",
    "evaluating",
    "exploring",
    "facilitating",
    "generate",
    "generated",
    "generating",
    "identifying",
    "improving",
    "introduction",
    "measuring",
    "review",
    "reviewing",
    "studying",
    "survey",
    "teaching",
    "testing",
    "understanding",
    "using",
}
ENTITY_BLACKLIST = {
    "Abstract",
    "Accepted",
    "Introduction",
    "Keywords",
    "Methods",
    "Results",
    "Discussion",
    "Conclusion",
    "The Author",
    "The Authors",
}
CONCEPT_TOKEN_BLACKLIST = {
    "academy",
    "academia",
    "author",
    "authors",
    "centre",
    "center",
    "college",
    "department",
    "faculty",
    "institute",
    "laboratory",
    "lab",
    "school",
    "society",
    "university",
}


@dataclass
class ExtractionResult:
    source_path: str
    source_type: str
    slug: str
    title: str
    page_count: int | None
    char_count: int
    extraction_notes: list[str]
    metadata: dict[str, Any]
    preview: str
    text: str


@dataclass
class WikiPage:
    title: str
    page_type: str
    path: str
    summary: str
    tokens: set[str]
    normalized_title: str


@dataclass
class PageSuggestion:
    title: str
    page_type: str
    path: str
    score: int
    reasons: list[str]


@dataclass
class CandidateSuggestion:
    label: str
    score: int
    reason: str


@dataclass
class SuggestionBundle:
    related_pages: list[PageSuggestion]
    candidate_concepts: list[CandidateSuggestion]
    candidate_entities: list[CandidateSuggestion]


def slugify(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "source"


def ensure_relative_to_root(path: Path) -> Path:
    resolved = path.resolve()
    resolved.relative_to(ROOT)
    return resolved


def normalize_source_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = ROOT / path
    return ensure_relative_to_root(path)


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def normalize_phrase(text: str) -> str:
    return " ".join(tokenize(text))


def smart_title(tokens: list[str]) -> str:
    return " ".join(token.capitalize() for token in tokens)


def is_generic_entity_candidate(phrase: str) -> bool:
    normalized = normalize_phrase(phrase)
    if not normalized:
        return True
    tokens = normalized.split()
    if all(token in MONTH_NAMES for token in tokens):
        return True
    if all(token in GENERIC_SECTION_TERMS for token in tokens):
        return True
    if all(token in GENERIC_ORG_TERMS for token in tokens):
        return True
    return False


def infer_title_from_text(text: str, fallback: str) -> str:
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        if len(line) < 5:
            continue
        if line.lower().startswith(("abstract", "summary", "table of contents")):
            continue
        return line[:200]
    return fallback


def looks_like_title_noise(line: str) -> bool:
    lowered = line.lower()
    if any(marker in lowered for marker in ("http://", "https://", "doi.org", "@")):
        return True
    if lowered.startswith(("abstract", "summary", "keywords", "accepted", "published", "introduction")):
        return True
    if re.search(r"\b\d{4}\b", line):
        return True
    if re.search(r"\b\d+\s*[-–]\s*\d+\b", line):
        return True
    if any(marker in lowered for marker in ("university", "school of", "centre for", "institute for")):
        return True
    return False


def infer_pdf_title_from_text(text: str, fallback: str) -> str:
    raw_lines = [re.sub(r"\s+", " ", line).strip(" -") for line in text.splitlines()[:250]]
    for index, line in enumerate(raw_lines):
        lowered = line.lower()
        if "author(s)" not in lowered and not lowered.startswith("accepted:"):
            continue
        for start in range(index + 1, min(index + 5, len(raw_lines))):
            candidate = raw_lines[start]
            if len(candidate) < 20 or looks_like_title_noise(candidate):
                continue
            if not candidate[:1].isupper():
                continue
            merged = candidate
            cursor = start + 1
            while cursor < len(raw_lines):
                next_line = raw_lines[cursor]
                if not next_line or re.search(r"\d", next_line):
                    break
                if looks_like_title_noise(next_line):
                    break
                if next_line[:1].islower() and len(merged.split()) < 18:
                    merged = f"{merged} {next_line}"
                    cursor += 1
                    continue
                break
            merged = re.sub(r"\s+", " ", merged).strip()
            if len(merged.split()) >= 5:
                return merged

    candidates: list[tuple[int, str]] = []

    for index, line in enumerate(raw_lines):
        if len(line) < 20 or len(line) > 180:
            continue
        if looks_like_title_noise(line):
            continue
        if not line[:1].isupper():
            continue
        words = line.split()
        if len(words) < 4:
            continue
        alpha_ratio = sum(char.isalpha() for char in line) / max(len(line), 1)
        if alpha_ratio < 0.7:
            continue
        merged = line
        cursor = index + 1
        while cursor < len(raw_lines):
            next_line = raw_lines[cursor]
            if not next_line or looks_like_title_noise(next_line):
                break
            if merged.endswith((".", ";", ":", ",")):
                break
            if len(merged.split()) >= 18:
                break
            if next_line[:1].islower() or len(next_line.split()) <= 5:
                merged = f"{merged} {next_line}"
                cursor += 1
                continue
            break
        merged = re.sub(r"\s+", " ", merged).strip()
        word_count = len(merged.split())
        score = min(word_count, 14)
        if "," not in merged and "(" not in merged and ")" not in merged:
            score += 2
        if not merged.endswith((".", ";", ":")):
            score += 2
        candidates.append((score, merged))

    candidates.sort(key=lambda item: (-item[0], item[1].lower()))
    for _, line in candidates:
        if len(line.split()) >= 6:
            return line
    if candidates:
        return candidates[0][1]
    return infer_title_from_text(text, fallback)


def extract_pdf(path: Path) -> ExtractionResult:
    reader = PdfReader(str(path))
    text_parts: list[str] = []
    notes: list[str] = []

    for index, page in enumerate(reader.pages, start=1):
        extracted = page.extract_text() or ""
        if extracted.strip():
            text_parts.append(extracted)
        else:
            notes.append(f"Pagina {index} sin texto extraible")

    text = "\n\n".join(text_parts).strip()
    metadata = {str(key).lstrip("/"): value for key, value in (reader.metadata or {}).items()}
    metadata_title = str(metadata.get("Title") or "").strip()
    generic_titles = {"paper draft", "document", "untitled"}
    if metadata_title and metadata_title.lower() not in generic_titles:
        title = metadata_title
    else:
        fallback_title = path.stem.replace("_", " ").replace("-", " ").title()
        title = infer_pdf_title_from_text(text, fallback_title)
    preview = text[:4000]

    if not text:
        notes.append("No se pudo extraer texto del PDF")

    return ExtractionResult(
        source_path=path.relative_to(ROOT).as_posix(),
        source_type="pdf",
        slug=slugify(path.stem),
        title=title,
        page_count=len(reader.pages),
        char_count=len(text),
        extraction_notes=notes,
        metadata=metadata,
        preview=preview,
        text=text,
    )


def extract_markdown_or_text(path: Path, source_type: str) -> ExtractionResult:
    text = path.read_text(encoding="utf-8")
    title = infer_title_from_text(text, path.stem.replace("_", " ").replace("-", " ").title())
    return ExtractionResult(
        source_path=path.relative_to(ROOT).as_posix(),
        source_type=source_type,
        slug=slugify(path.stem),
        title=title,
        page_count=None,
        char_count=len(text),
        extraction_notes=[],
        metadata={},
        preview=text[:4000],
        text=text,
    )


def extract_source(path_value: str) -> ExtractionResult:
    path = normalize_source_path(path_value)
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix == ".md":
        return extract_markdown_or_text(path, "markdown")
    if suffix == ".txt":
        return extract_markdown_or_text(path, "text")
    raise ValueError(f"Unsupported source type: {suffix}")


def write_extraction_artifacts(result: ExtractionResult) -> tuple[Path, Path]:
    OPS_INGEST_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OPS_INGEST_DIR / f"{result.slug}.json"
    text_path = OPS_INGEST_DIR / f"{result.slug}.txt"

    payload = {
        "source_path": result.source_path,
        "source_type": result.source_type,
        "slug": result.slug,
        "title": result.title,
        "page_count": result.page_count,
        "char_count": result.char_count,
        "extraction_notes": result.extraction_notes,
        "metadata": result.metadata,
        "preview": result.preview,
        "text_artifact": text_path.relative_to(ROOT).as_posix(),
        "updated": date.today().isoformat(),
    }
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text_path.write_text(result.text, encoding="utf-8")
    return json_path, text_path


def strip_frontmatter(lines: list[str]) -> list[str]:
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return lines[index + 1 :]
    return lines


def extract_title_and_summary(path: Path) -> tuple[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = path.stem.replace("-", " ").title()
    summary = ""
    body_lines = strip_frontmatter(lines)

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("title:"):
            value = stripped.split(":", 1)[1].strip().strip('"').strip("'")
            if value:
                title = value
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            break

    for index, line in enumerate(body_lines):
        stripped = line.strip()
        if stripped.lower() in {"## summary", "## resumen"}:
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


def load_wiki_pages() -> list[WikiPage]:
    pages: list[WikiPage] = []
    for path in sorted(WIKI_DIR.rglob("*.md")):
        if path in {INDEX_PATH, LOG_PATH}:
            continue
        rel = path.relative_to(ROOT).as_posix()
        rel_to_wiki = path.relative_to(WIKI_DIR).as_posix()
        page_type = rel_to_wiki.split("/", 1)[0]
        title, summary = extract_title_and_summary(path)
        normalized_title = normalize_phrase(title)
        tokens = {token for token in tokenize(title) if token not in STOPWORDS and len(token) > 2}
        pages.append(
            WikiPage(
                title=title,
                page_type=page_type,
                path=rel,
                summary=summary,
                tokens=tokens,
                normalized_title=normalized_title,
            )
        )
    return pages


def count_phrase_occurrences(text: str, phrase: str) -> int:
    if not phrase:
        return 0
    return len(re.findall(rf"(?<!\w){re.escape(phrase)}(?!\w)", text))


def build_suggestions(result: ExtractionResult, limit: int = 6) -> SuggestionBundle:
    wiki_pages = load_wiki_pages()
    combined_text = f"{result.title}\n\n{result.preview}\n\n{result.text[:12000]}"
    normalized_text = normalize_phrase(combined_text)
    normalized_title = normalize_phrase(result.title)
    title_tokens = {token for token in tokenize(result.title) if token not in STOPWORDS and len(token) > 2}
    text_counts = Counter(token for token in tokenize(combined_text) if token not in STOPWORDS and len(token) > 2)

    related_pages: list[PageSuggestion] = []
    for page in wiki_pages:
        if page.page_type == "sources" and Path(page.path).stem == result.slug:
            continue

        score = 0
        reasons: list[str] = []

        if page.normalized_title and page.normalized_title in normalized_title:
            score += 8
            reasons.append("coincide con el titulo de la fuente")
        elif page.normalized_title and page.normalized_title in normalized_text:
            score += 6
            reasons.append("aparece explicitamente en el texto extraido")

        overlap = sorted(page.tokens & title_tokens)
        if overlap:
            score += min(4, len(overlap) * 2)
            shown = ", ".join(overlap[:3])
            reasons.append(f"comparte terminos con el titulo ({shown})")

        repeated = sorted(token for token in page.tokens if text_counts[token] >= 2)
        if repeated:
            score += min(5, len(repeated))
            shown = ", ".join(repeated[:3])
            reasons.append(f"varios terminos reaparecen en la extraccion ({shown})")

        if score >= 4:
            related_pages.append(
                PageSuggestion(
                    title=page.title,
                    page_type=PAGE_TYPE_LABELS.get(page.page_type, page.page_type),
                    path=page.path,
                    score=score,
                    reasons=reasons,
                )
            )

    related_pages.sort(key=lambda item: (-item.score, item.title.lower()))
    related_pages = related_pages[:limit]

    existing_titles = {page.normalized_title for page in wiki_pages}
    candidate_concepts = build_concept_candidates(result, normalized_text, existing_titles, limit=limit)
    candidate_entities = build_entity_candidates(result, existing_titles, limit=limit)
    return SuggestionBundle(
        related_pages=related_pages,
        candidate_concepts=candidate_concepts,
        candidate_entities=candidate_entities,
    )


def build_concept_candidates(
    result: ExtractionResult,
    normalized_text: str,
    existing_titles: set[str],
    limit: int = 6,
) -> list[CandidateSuggestion]:
    tokens = [token for token in tokenize(result.title) if token not in STOPWORDS and len(token) > 2]
    ranked: dict[str, CandidateSuggestion] = {}

    for size in (4, 3, 2):
        for index in range(len(tokens) - size + 1):
            phrase_tokens = tokens[index : index + size]
            phrase = " ".join(phrase_tokens)
            if phrase in existing_titles:
                continue
            if any(token.isdigit() or any(char.isdigit() for char in token) or re.fullmatch(r"\d{4}", token) for token in phrase_tokens):
                continue
            if phrase_tokens[0] in GENERIC_CONCEPT_LEADS:
                continue
            if any(token in CONCEPT_TOKEN_BLACKLIST for token in phrase_tokens):
                continue
            occurrences = count_phrase_occurrences(normalized_text, phrase)
            score = 3 + min(3, occurrences)
            if occurrences == 0:
                continue
            label = smart_title(phrase_tokens)
            ranked[phrase] = CandidateSuggestion(
                label=label,
                score=score,
                reason="derivado del titulo y repetido en el texto extraido",
            )

    preview_tokens = [token for token in tokenize(result.preview) if token not in STOPWORDS and len(token) > 2]
    preview_counts = Counter()
    for size in (3, 2):
        for index in range(len(preview_tokens) - size + 1):
            phrase_tokens = preview_tokens[index : index + size]
            phrase = " ".join(phrase_tokens)
            if phrase in existing_titles:
                continue
            if any(token.isdigit() or any(char.isdigit() for char in token) or re.fullmatch(r"\d{4}", token) for token in phrase_tokens):
                continue
            if phrase_tokens[0] in GENERIC_CONCEPT_LEADS:
                continue
            if any(token in CONCEPT_TOKEN_BLACKLIST for token in phrase_tokens):
                continue
            preview_counts[phrase] += 1

    for phrase, occurrences in preview_counts.items():
        if occurrences < 2:
            continue
        if phrase in ranked:
            continue
        label = smart_title(phrase.split())
        ranked[phrase] = CandidateSuggestion(
            label=label,
            score=min(4, occurrences),
            reason="frase repetida en el preview extraido",
        )

    items = sorted(ranked.values(), key=lambda item: (-item.score, item.label.lower()))
    deduped: list[CandidateSuggestion] = []
    seen_labels: set[str] = set()
    for item in items:
        key = normalize_phrase(item.label)
        if key in seen_labels:
            continue
        if any(
            key != normalize_phrase(other.label)
            and key in normalize_phrase(other.label)
            and other.score >= item.score
            and len(normalize_phrase(other.label).split()) > len(key.split())
            for other in items
        ):
            continue
        seen_labels.add(key)
        deduped.append(item)
        if len(deduped) >= limit:
            break
    return deduped


def build_entity_candidates(
    result: ExtractionResult,
    existing_titles: set[str],
    limit: int = 6,
) -> list[CandidateSuggestion]:
    candidates = Counter()
    for match in TITLE_CASE_RE.findall(f"{result.title}\n{result.preview[:5000]}"):
        phrase = re.sub(r"\s+", " ", match).strip()
        if len(phrase) < 3:
            continue
        if phrase in ENTITY_BLACKLIST:
            continue
        normalized = normalize_phrase(phrase)
        if normalized in existing_titles:
            continue
        if is_generic_entity_candidate(phrase):
            continue
        candidates[phrase] += 1

    ranked = sorted(candidates.items(), key=lambda item: (-item[1], item[0].lower()))
    suggestions: list[CandidateSuggestion] = []
    for phrase, count in ranked:
        if any(char.isdigit() for char in phrase):
            continue
        words = phrase.split()
        is_acronym = len(words) == 1 and words[0].isupper()
        has_internal_caps = len(words) == 1 and any(char.isupper() for char in words[0][1:])
        if len(words) == 1 and not (is_acronym or has_internal_caps):
            continue
        suggestions.append(
            CandidateSuggestion(
                label=phrase,
                score=min(4, count + 1),
                reason="termino capitalizado detectado en el titulo o preview",
            )
        )
        if len(suggestions) >= limit:
            break
    return suggestions


def write_suggestion_artifact(result: ExtractionResult, suggestions: SuggestionBundle) -> Path:
    OPS_INGEST_DIR.mkdir(parents=True, exist_ok=True)
    artifact_path = OPS_INGEST_DIR / f"{result.slug}-suggestions.json"
    payload = {
        "source_path": result.source_path,
        "slug": result.slug,
        "related_pages": [
            {
                "title": item.title,
                "type": item.page_type,
                "path": item.path,
                "score": item.score,
                "reasons": item.reasons,
            }
            for item in suggestions.related_pages
        ],
        "candidate_concepts": [
            {"label": item.label, "score": item.score, "reason": item.reason}
            for item in suggestions.candidate_concepts
        ],
        "candidate_entities": [
            {"label": item.label, "score": item.score, "reason": item.reason}
            for item in suggestions.candidate_entities
        ],
        "updated": date.today().isoformat(),
    }
    artifact_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return artifact_path


def quote_yaml(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def build_preview_text(preview: str) -> str:
    preview_lines = []
    for line in re.split(r"(?<=[.!?])\s+", preview.replace("\n", " ")):
        cleaned = re.sub(r"\s+", " ", line).strip()
        if cleaned:
            preview_lines.append(cleaned)
        if len(" ".join(preview_lines)) > 700:
            break
    return " ".join(preview_lines).strip() or "No preview available."


def build_related_page_lines(suggestions: SuggestionBundle, source_page_path: Path) -> str:
    if not suggestions.related_pages:
        return "- No se detectaron paginas relacionadas de forma automatica."

    lines = []
    for item in suggestions.related_pages:
        target = ROOT / item.path
        link = os.path.relpath(target, start=source_page_path.parent).replace("\\", "/")
        reason = "; ".join(item.reasons)
        lines.append(f"- [{item.title}]({link}) ({item.page_type}, score {item.score}): {reason}")
    return "\n".join(lines)


def build_candidate_lines(items: list[CandidateSuggestion], empty_message: str) -> str:
    if not items:
        return f"- {empty_message}"
    return "\n".join(
        f"- {item.label} (score {item.score}): {item.reason}"
        for item in items
    )


def build_source_draft(
    result: ExtractionResult,
    json_path: Path,
    text_path: Path,
    suggestion_path: Path,
    suggestions: SuggestionBundle,
) -> str:
    today = date.today().isoformat()
    notes = result.extraction_notes or ["Extraccion automatica sin observaciones"]
    metadata_lines = []
    for key in ("Author", "CreationDate", "Title", "doi", "Subject"):
        value = result.metadata.get(key)
        if value:
            metadata_lines.append(f"- {key}: {value}")
    if not metadata_lines:
        metadata_lines.append("- Metadata: no disponible")

    note_lines = "\n".join(f"- {note}" for note in notes)
    preview_text = build_preview_text(result.preview)
    source_page_path = ROOT / "wiki" / "sources" / f"{result.slug}.md"
    related_page_lines = build_related_page_lines(suggestions, source_page_path)
    concept_lines = build_candidate_lines(
        suggestions.candidate_concepts,
        "No se detectaron conceptos candidatos claros.",
    )
    entity_lines = build_candidate_lines(
        suggestions.candidate_entities,
        "No se detectaron entidades candidatas claras.",
    )

    return f"""---
title: {quote_yaml(result.title)}
type: source
status: draft
source_refs:
  - {result.source_path}
updated: {today}
---

# {result.title}

## Summary

Borrador de ingesta generado automaticamente. Revisar esta seccion y reemplazarla por una sintesis curada antes de dar por cerrada la ingesta.

## Source Details

- Raw file: `{result.source_path}`
- Source type: {result.source_type}
- Page count: {result.page_count if result.page_count is not None else "n/a"}
- Character count: {result.char_count}
- JSON artifact: `{json_path.relative_to(ROOT).as_posix()}`
- Text artifact: `{text_path.relative_to(ROOT).as_posix()}`
- Suggestions artifact: `{suggestion_path.relative_to(ROOT).as_posix()}`
{chr(10).join(metadata_lines)}

## Key Points

- Revisar el preview extraido y convertirlo en 3-7 hallazgos concretos.
- Verificar si la fuente confirma, contradice o matiza paginas existentes.
- Identificar entidades, conceptos o analisis que deban actualizarse.

## Evidence and Notes

### Extraction Notes

{note_lines}

### Extracted Preview

{preview_text}

## Ingestion Suggestions

Estas sugerencias son heuristicas. Sirven para acelerar la revision, no para reemplazar la curacion manual.

### Related Existing Pages

{related_page_lines}

### Candidate Concepts

{concept_lines}

### Candidate Entities

{entity_lines}

## Related Pages

- Confirmar y dejar solo los enlaces que sigan siendo validos despues de revisar la fuente.
"""
