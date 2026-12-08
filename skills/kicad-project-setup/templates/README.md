# {{PROJECT_NAME}}

{{ONE_PARAGRAPH_PURPOSE}}

| | |
|---|---|
| KiCAD project | `{{KICAD_PROJECT}}.kicad_pro` |
| Project summary | `docs/project-summary.pdf` (design intent; source in `docs/latex/`) |
| Reviews | `docs/PCB/reviews/` (PDFs; sources in `docs/latex/`) |
| Project library | `{{LIB_NAME}}`, in `{{LIB_PATH}}/` |
| Rules for Claude | `CLAUDE.md` |

One repo holds the whole project, with a folder per aspect: `PCB/` for the board, `docs/` for documents (PDFs in a folder per aspect, every LaTeX source in `docs/latex/`), and others such as `firmware/` or `design/` as they come.

## Working on it with Claude
- **Review the schematic:** ask Claude to review the board. The `kicad-schematic-review` skill tidies the symbol fields, checks footprints, runs ERC and writes a report into `docs/PCB/reviews/`, with a git commit before and after.
- **Update the project summary:** ask Claude to update it; the `kicad-project-setup` skill interviews you again. Reviews check the board against this summary, so keep it current.
- Close KiCAD before either: both edit the project files.

Claude Code loads the skills from `.claude/skills/`. After the kit's skills change, run `bash tools/install-skills.sh` and commit the result.

## Building the documents
Run `latexmk <file>.tex` inside `docs/latex/`, one file at a time. Each PDF lands in the folder its source names in a `% pdf-dir:` comment: the summary in `docs/`, reviews in `docs/PCB/reviews/`. The local `latexmkrc` uses XeLaTeX and the class and fonts in `tools/texmf`, so nothing else needs installing beyond a TeX distribution.

---
Made from kicad-project-kit v{{KIT_VERSION}}.
