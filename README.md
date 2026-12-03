# kicad-project-kit

A KiCAD 10 project template that comes with everything Claude needs to set up and review a board: field rules, a project library, JLCPCB-ready BOM columns, the document style, and two Claude skills.

## What's inside

```
kicad-project-kit/
├── meta/                      template browser entry: info.html and icon.png (KiCAD doesn't copy this)
├── kit.json                   kit version, what setup renames and fills in, what adopt copies
├── CLAUDE.md                  project rules for Claude (fields, paths, report); {{...}} filled at setup
├── kicad-project-kit.kicad_pro/_sch/_pcb   blank project; field templates and BOM columns preset
├── fp-lib-table, sym-lib-table     the project library, nickname "project" until setup renames it
├── jlcpcb_importer.json       JLCPCB importer settings (setup points lib_prefix at the project library)
├── libraries/project/         project.pretty, project.kicad_sym, 3dmodels/
├── docs/
│   ├── project-summary.tex    design intent; written with the designer at setup
│   ├── latexmkrc              XeLaTeX, .build/ aux folder, TeX pointed at tools/texmf
│   └── reviews/               review reports (with their own latexmkrc)
├── skills/                    the Claude skills (the source: edit here)
│   ├── kicad-project-setup/   finishes a new project, adopts an existing one, writes the summary
│   └── kicad-schematic-review/   reviews the schematic and writes the report
├── tools/
│   ├── texmf/                 pascoe.cls, pascoe-review.sty, IBM Plex fonts (SIL OFL)
│   ├── install-skills.sh      copies skills/ into .claude/skills/ for Claude Code
│   └── pack-skills.sh         zips skills/ for the Claude app
└── .claude/skills/            installed copy that Claude Code loads (made by install-skills.sh)
```

## Install the template
Clone the repo into KiCAD's user template folder, so `git pull` keeps it current:

```sh
git clone https://github.com/wrenchInTheWorks/kicad-project-kit.git ~/Documents/KiCad/10.0/template/kicad-project-kit
```

That's the macOS default; KiCAD shows the folder under Preferences > Configure Paths as `KICAD_USER_TEMPLATE_DIR`. The kit then appears under "New Project from Template" (User Templates).

When KiCAD makes a project from a template it copies everything except `meta/`, `.git`, `*-backups` folders, hidden files other than `.gitignore`, and anything `.gitignore` lists. It renames the `kicad-project-kit.*` files to your project's name and leaves file contents alone.

## Start a new project
1. In KiCAD: File > New Project from Template, choose kicad-project-kit, name the project.
2. Close KiCAD.
3. Open the new folder with Claude and ask it to set up the project. The `kicad-project-setup` skill:
   - renames the `project` library to the project's name (the JLCPCB importer's naming rule) and points the importer at it
   - fills in `CLAUDE.md`, writes the project README
   - interviews you for the project summary and builds its PDF
   - starts git, and creates a private GitHub repo if you say yes
4. Claude Code: run `bash tools/install-skills.sh` (KiCAD doesn't copy the hidden `.claude/` folder).

## Bring an existing project onto the kit
Ask Claude to set up the project. With no `kit.json` in the folder, the setup skill fetches this repo outside the project (no submodule, no kit history in your repo) and copies in only what's needed:
- `tools/`, `skills/`, the `latexmkrc` files
- the missing `.gitignore` lines
- the field name templates and BOM columns, merged into your `.kicad_pro`
- a project library, if you don't already have one in the `libraries/X/X.pretty` layout

It writes `CLAUDE.md` (carrying over any project rules you already had) and then the project summary. It checks the netlist and ERC are unchanged afterwards. Run it again later on a kit project to update its tools and skills.

## Claude skills
The skills live in `skills/`. That's the copy to edit (and the one Claude edits: its remote file tools aren't allowed to write into `.claude/`).
- **Claude Code:** loads `.claude/skills/` from the project automatically, and reads `CLAUDE.md` every session. Run `bash tools/install-skills.sh` once, and again after any skill change, then commit `.claude/skills/` so anyone who clones the project gets them.
- **Claude app (desktop or web):** skills come from your Claude account, not from project folders. Install once: run `bash tools/pack-skills.sh`, then upload each ZIP in `dist/` under Customize > Skills > + > Upload a skill. The skills read `CLAUDE.md` themselves, and use the scripts in the project's `skills/` if the installed copy has none.

## Requirements
- KiCAD 10 (`kicad-cli` in the app bundle on macOS)
- A TeX install with XeLaTeX and `latexmk` (MacTeX). Fonts and class ship in `tools/texmf`, so nothing else is needed.
- Python 3 and git; `gh` (signed in) if you want setup to create GitHub repos
- Optional: the Fabrication Toolkit plugin (JLCPCB production files) and the JLCPCB importer plugin

## Building documents
Run `latexmk <file>.tex` inside `docs/` or `docs/reviews/`. The local `latexmkrc` does the rest.

## Maintaining the kit
- Before committing a change: `python3 skills/kicad-project-setup/scripts/setup_project.py kit-lint --root . --write`. It removes the `top_level_sheets` entry KiCAD writes into the `.kicad_pro` whenever the kit is opened and saved (new projects would look for `kicad-project-kit.kicad_sch`, which the template copy renames), and checks the template metadata, the placeholders and the installed skills.
- After changing a skill: `bash tools/install-skills.sh`, and `bash tools/pack-skills.sh` for the Claude app.
- The style: `tools/texmf` is a snapshot of the M. Pascoe document system (pascoe.cls) plus the review layer. To update it, copy the newer `pascoe.cls` from `~/Documents/LaTex/_system/texmf/tex/latex/pascoe/`. Projects keep their own snapshot until setup updates them, so their documents still build the same way.
- Bump `version` in `kit.json` when projects should notice a change.
