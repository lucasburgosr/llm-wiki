# LLM Wiki

Codex-first starter kit for building and maintaining a persistent markdown wiki from raw sources.

This repository is designed for a human-in-the-loop workflow:
- The human curates sources, asks questions, and reviews changes.
- The agent reads `raw/`, writes and maintains `wiki/`, and follows the rules in this file.
- Utility scripts handle repetitive bookkeeping such as rebuilding the index, appending log entries, and linting the wiki.
- System configuration, navigation notes, and operational documentation should be written in Spanish unless the user requests otherwise.
- `wiki/index.md` and `wiki/log.md` are operational files and should be maintained in Spanish by default.

## Language Policy

The repo uses two language layers:

1. Operational layer
   `AGENTS.md`, `README.md`, `HOME.md`, `wiki/index.md`, `wiki/log.md`, and other system-facing notes should be written in Spanish by default unless the user requests otherwise.
2. Knowledge layer
   `wiki/sources/`, `wiki/concepts/`, `wiki/entities/`, and `wiki/analyses/` should preserve the dominant language of the source material or source set by default unless the user requests translation or normalization to another language.

Rules:
- Do not automatically translate source-derived content just because the operational layer is in Spanish.
- Do not automatically translate titles of papers, quoted phrases, or technical terms if translation would reduce precision.
- If a page already exists in one language, preserve that language unless the user asks to rewrite or translate it.
- For mixed-source synthesis, prefer the dominant language already established in the relevant wiki pages unless the user requests a change.

## Operating Model

This repo has three layers:

1. `raw/`
   Immutable source material. The agent may read these files but must not edit, rename, move, or delete them.
2. `wiki/`
   LLM-maintained markdown knowledge base. The agent owns this layer and may create or update files here.
3. Repository schema and ops files
   `AGENTS.md`, `README.md`, `templates/`, and `scripts/` define how the wiki should be maintained.

The system is intentionally simple. It does not use retrieval infrastructure by default. The primary navigation path is:

1. Read [wiki/index.md](wiki/index.md)
2. Open relevant wiki pages
3. Synthesize or update content
4. Rebuild index and append a log entry

## Repository Layout

The canonical directory structure is:

```text
raw/
  assets/
wiki/
  analyses/
  concepts/
  entities/
  sources/
  index.md
  log.md
templates/
  analysis.md
  concept.md
  entity.md
  source.md
ops/
  ingest/
scripts/
  bootstrap.py
  extract_source.py
  ingest_source.py
  run_ingest.py
  rebuild_index.py
  append_log.py
  lint_wiki.py
README.md
AGENTS.md
```

Rules:
- All wiki pages live under `wiki/`.
- `wiki/index.md` and `wiki/log.md` are reserved operational files.
- New content pages must go into one of the category folders unless a new category is explicitly introduced and documented.
- `raw/assets/` is the default location for downloaded images and attachments.

## Page Types

The starter kit defines four page types.

### Source pages
Path: `wiki/sources/<slug>.md`

Purpose:
- Summarize one raw source
- Capture key claims, evidence, caveats, and open questions
- Link to related entities, concepts, and analyses

Expected sections:
- Summary
- Source Details
- Key Points
- Evidence and Notes
- Related Pages

### Entity pages
Path: `wiki/entities/<slug>.md`

Purpose:
- Track a person, organization, place, product, work, or other concrete entity across sources
- Accumulate traits, roles, timelines, disputes, and relationships

Expected sections:
- Summary
- Attributes
- Relationships
- Evidence
- Open Questions
- Related Pages

### Concept pages
Path: `wiki/concepts/<slug>.md`

Purpose:
- Track recurring ideas, themes, mechanisms, or frameworks across sources
- Hold the evolving synthesis, not just one-source summaries

Expected sections:
- Summary
- Definition
- Why It Matters
- Supporting Evidence
- Tensions and Counterpoints
- Related Pages

### Analysis pages
Path: `wiki/analyses/<slug>.md`

Purpose:
- Capture answers to user queries, comparisons, timelines, synthesis notes, and other derivative work worth preserving
- Turn chat output into reusable wiki knowledge

Expected sections:
- Question or Goal
- Answer
- Evidence Trail
- Follow-up Questions
- Related Pages

## Frontmatter

Wiki pages should use compact YAML frontmatter:

```yaml
---
title: Example Title
type: source
status: active
source_refs:
  - raw/example.md
updated: 2026-04-08
---
```

Rules:
- `title` is required.
- `type` is required and must be one of `source`, `entity`, `concept`, `analysis`.
- `status` defaults to `active` unless there is a strong reason to use another value.
- `source_refs` lists supporting raw files or source pages when relevant.
- `updated` must use `YYYY-MM-DD`.

Do not introduce large or unstable metadata schemas in v1.

## Naming and Linking

Rules:
- Use lowercase kebab-case filenames.
- Keep titles human-readable; filenames do not need to match title casing.
- Prefer Obsidian-style relative markdown links such as `[[entities/example-entity]]` only if the vault is consistently using them.
- Default v1 link format is standard markdown relative links, for example `[Example Entity](../entities/example-entity.md)`.
- When editing existing pages, preserve the linking style already used in that page unless there is a strong reason to normalize it.
- Cite the specific source page or raw file whenever a claim could be disputed.

## Required Workflows

### Ingest workflow

When the user asks to ingest a source:

1. Read the relevant raw file(s) in `raw/`.
2. Check [wiki/index.md](wiki/index.md) to find existing related pages.
3. Create or update the corresponding source page in `wiki/sources/`.
4. Update any affected entity, concept, or analysis pages.
5. Rebuild `wiki/index.md`.
6. Append an ingest entry to `wiki/log.md`.
7. Summarize what changed and flag unresolved questions or contradictions.

Before curating a new source page from scratch, prefer the assisted ingestion path:
- run `python scripts/extract_source.py raw/<file>`
- run `python scripts/ingest_source.py raw/<file>`
- review the generated draft plus the suggestions artifact in `ops/ingest/`

For the normal end-to-end path, prefer:
- run `python scripts/run_ingest.py raw/<file>`
- let the workflow prepare artifacts and invoke Codex for integration
- review the resulting wiki changes and summary artifact if needed

Ingest goals:
- Preserve provenance
- Fold the source into the existing wiki instead of creating isolated notes
- Surface contradictions, uncertainty, and missing data
- Preserve the source language in source-derived wiki content unless the user asks otherwise

### Query workflow

When the user asks a question against the wiki:

1. Read [wiki/index.md](wiki/index.md) first.
2. Open the most relevant wiki pages.
3. Answer with citations to wiki pages and, when useful, raw sources.
4. If the answer is durable and useful, offer or create an analysis page in `wiki/analyses/`.
5. If a new analysis page is created, rebuild the index and append a query log entry.

### Lint workflow

When the user asks for a health check:

1. Inspect `wiki/` for broken links, missing index entries, orphan pages, or stale synthesis.
2. Run `python scripts/lint_wiki.py`.
3. Report issues in order of severity.
4. If the user wants fixes, apply them and then rebuild the index and append a lint log entry.

## Script Contracts

The scripts in `scripts/` are part of the operating contract:

- `python scripts/bootstrap.py`
  Create the starter structure and seed files if they are missing.
- `python scripts/extract_source.py raw/<file>`
  Extract raw text and basic metadata into `ops/ingest/` artifacts for agent review.
- `python scripts/ingest_source.py raw/<file>`
  Generate a draft source page in `wiki/sources/` from the extracted artifacts and produce heuristic suggestions for related pages, concepts, and entities in `ops/ingest/`.
- `python scripts/run_ingest.py raw/<file>`
  Run the full ingest workflow in one command: extraction, draft generation, and Codex-driven integration.
- `python scripts/rebuild_index.py`
  Regenerate `wiki/index.md` from the current wiki pages.
- `python scripts/append_log.py --type <ingest|query|lint> --title "<title>" --path "<wiki/path>"`
  Append a structured entry to `wiki/log.md`.
- `python scripts/lint_wiki.py`
  Report broken internal links, simple orphan pages, unexpected file placement, and pages missing from the index.

If a workflow changes page content under `wiki/`, the agent should usually run `rebuild_index.py` before finishing.
For source ingestion, prefer running `extract_source.py` and `ingest_source.py` before writing a source page from scratch.
When available, `run_ingest.py` is the preferred entry point for end-to-end ingestion.

## Editing Rules

The agent must:
- treat `raw/` as read-only
- keep changes scoped to the user request
- preserve existing content where possible and integrate rather than overwrite
- avoid inventing certainty when sources are incomplete or conflicting
- record durable outputs in the wiki instead of leaving them only in chat
- keep the operational layer in Spanish and the knowledge layer in the source language by default

The agent must not:
- mutate files under `raw/`
- silently delete wiki pages unless the user asks
- replace nuanced claims with flattened summaries that lose important distinctions
- silently translate source-derived pages into Spanish just because the repo operations are in Spanish
- introduce new top-level conventions without updating this file and the README

## Conventions For `wiki/index.md`

`wiki/index.md` is a generated catalog.

Requirements:
- It must list every markdown page under `wiki/` except itself and `wiki/log.md`.
- It should group entries by page type or directory.
- Each entry should include a relative link and a one-line summary when available.
- The agent should read it first when navigating the wiki.

Do not manually hand-curate the index unless the user explicitly asks. Prefer regenerating it.

## Conventions For `wiki/log.md`

`wiki/log.md` is append-only operational history.

Each entry should begin with:

```text
## [YYYY-MM-DD] <type> | <title>
```

Where `<type>` is one of:
- `ingest`
- `query`
- `lint`

Each entry may include:
- `Path:` affected wiki page or primary artifact
- `Summary:` short description of what happened
- `Notes:` follow-up or unresolved issues

## Default V1 Assumptions

These defaults apply unless the user says otherwise:
- General-purpose wiki, not domain-specialized
- Human-in-the-loop operation
- Markdown-first, editor-agnostic, but compatible with Obsidian
- Minimal Python tooling instead of a full application
- Standard markdown links as the default output format

## When In Doubt

Prefer:
- updating an existing page over creating a duplicate
- explicit citations over implied provenance
- concise structured markdown over elaborate formatting
- a durable analysis page over a one-off chat answer when the output is likely to be reused

If the schema is insufficient for a new recurring need, update `AGENTS.md` deliberately instead of improvising a hidden convention.
