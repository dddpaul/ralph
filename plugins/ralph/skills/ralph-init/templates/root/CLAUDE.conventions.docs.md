This is a documentation project using Obsidian for markdown editing and the /pptx skill for presentations.

**Workflow**

- Write and organize content in markdown files
- Use Obsidian wikilinks (`[[page]]`) for internal cross-references
- Generate presentations with the /pptx skill and python-pptx
- Convert presentations to PDF with LibreOffice when needed: `libreoffice --headless --convert-to pdf file.pptx`
- Export draw.io diagrams to PNG in the devcontainer: `drawio-headless -x -f png -o file.png file.drawio`
- Render PlantUML diagrams to PNG in the devcontainer: `plantuml -charset UTF-8 -failfast2 -tpng file.puml`

**Markdown Standards**

- One H1 heading per file (the document title)
- Use ATX-style headings (`#`, `##`, `###`)
- Use fenced code blocks with language identifiers
- Prefer tables over nested lists for structured data

**File Organization**

- Place images and attachments in an `assets/` folder
- Name files with lowercase-kebab-case: `architecture-overview.md`
- Group related documents in subdirectories by topic

**Presentation Generation**

- Use python-pptx for programmatic slide generation
- Run Python scripts with `uv run script.py`
- Install script dependencies with PEP 723 inline metadata
- Extract text from existing PPTX: `uv run python -c "from pptx import Presentation; ..."`
- Convert PPTX to images: `pdftoppm -png file.pdf output-prefix`

### Code Style

- Python scripts: Follow PEP 8, use type hints
- Markdown: Consistent heading hierarchy, no skipped levels
- File naming: lowercase-kebab-case for all documents

### Obsidian cross-link convention

The documents in this project live in an Obsidian vault. Links between them must resolve — otherwise clicking a link makes Obsidian create empty stub notes.

- **Link to a canonical document:** `[[<full-basename-without-.md>#<verbatim-heading>|<short display>]]`. The filename is the FULL basename (`doc-2 - Architecture-layers-and-system-classes`), not `doc-2`. `§X.Y` is NOT an anchor; the anchor is the exact section-heading text (`#1.3. Cross-product services`).
- **Documents without item-headings** (e.g. the TERMS glossary) — link to the whole file: `[[TERMS|TERMS #14]]`. Jumping to a specific item is impossible if it has no heading.
- **Inside markdown table cells** the display-alias pipe MUST be escaped: `[[…\|display]]`. An unescaped `|` is read by the table as a column separator and breaks the markup. In prose (outside tables) no escaping is needed.
- **Link into an adjacent vault (cross-vault):** `obsidian://open?vault=<vault>&file=<full-basename>`; encode spaces in the filename as `%20`.

### Terminology discipline

The documents in this project (and your own answers) are written in the project's working language — plainly and consistently. Headings are written in the working language too; only backlog artifact titles (their filenames are derived from them) and branch names must be ASCII (naming-guard). Apply this proactively, without waiting for review comments; proofread YOUR OWN wording before submitting.

- **Do not transliterate foreign technical terms** into the working language's alphabet where a plain or established term exists. Take the replacement from the canon/domain — do not invent one.
- **Do not invent terms, metaphors, or calques.** If the canon already named a thing, use that name.
- **Introduce jargon with a definition on first use**, then use it consistently. Jargon thrown straight into use without a definition is a defect.
- **Keep a project keep-list** of established domain/canonical terms that must NOT be rewritten; extend it per project.
- **Follow the vocabulary of the referenced project/domain** — do not "fix" an established term to your taste.
- **Remove commit SHAs from prose**; references to task IDs (e.g. TASK-N) are fine (provenance).

### Markdown prose line-wrapping

Prose in markdown documents is NOT hard-wrapped to a column limit.

- **One paragraph = one physical line.** Do not insert manual line breaks (real `\n`) inside a paragraph to hit a column width. Write the paragraph as one long line and let the editor soft-wrap it.
- **Why this is safe.** A single `\n` inside a paragraph renders as a space in CommonMark (Obsidian, Confluence), so removing hard wraps does NOT change the rendered output — only the source layout changes. Diffs stay clean (editing a paragraph touches one line, not the whole block) and the text is not "chopped up" by wraps when reading.
- **Still on their own lines, as before:** the blank line between paragraphs (paragraph separator), list items (one marker per item), table rows, headings, code fences, and blockquotes (one `>` per quote-paragraph). A hard break is forbidden only inside a prose paragraph.

### Changes you did not make

Obsidian changes tracked notes by itself: its table editor re-aligns a whole table with spaces when one cell is edited. The user also edits notes while you work. When `git status` shows a change you did not make, or `scripts/shared-backlog.sh` refuses because of uncommitted changes and lists the files:

- **Whitespace-only changes** (`git diff -w HEAD -- <file>` shows no hunk; the script marks such a file `(whitespace only)`): tell the user and ask whether to stash or discard them. Never do either silently: the file may be open in the editor, and spaces can carry meaning in Markdown (a hard line break, a nested list, a code block).
- **Text changes** are the user's work. Keep them word for word, do not mix them into an unrelated task, and ask which task they belong to.
- **Do not edit notes in the project folder while Ralph runs there.** Ralph switches branches in the same folder, so an edit lands on the task branch or blocks publishing. Remind the user of this before you start a run.
