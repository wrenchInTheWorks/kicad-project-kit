# kicad-project-kit

A KiCAD 10 project template that comes with everything Claude needs to set up and review a board: field rules, a project library, JLCPCB-ready BOM columns, a document style, and two Claude skills. It works on macOS and Windows.

## Repo layout
One repo per project, holding everything: the board, firmware, artwork, mechanical parts and their documents. Each aspect gets a folder at the top, made as it's needed. A project made from the kit looks like this:

```
my-board/
├── PCB/                       the KiCAD project, its library tables, libraries/ and importer settings
├── docs/                      PDFs, in a folder per aspect so they're quick to find
│   ├── project-summary.pdf    design intent
│   ├── PCB/reviews/           review PDFs, one per review
│   └── latex/                 every LaTeX source: summary, reports, figures, parts.json
├── firmware/, design/, ...    other aspects, as they come
├── tools/, skills/            the kit's tools and Claude skills
└── CLAUDE.md, README.md
```

The kit itself keeps its KiCAD files at the top, because KiCAD opens a project made from a template at the top of its folder. The setup skill moves them into `PCB/`.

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
│   ├── latex/                 every LaTeX source, and the latexmkrc that builds them
│   │   └── project-summary.tex   design intent; written with the designer at setup
│   └── PCB/reviews/           review PDFs land here
├── skills/                    the Claude skills (the source: edit here)
│   ├── kicad-project-setup/   finishes a new project, adopts an existing one, writes the summary
│   └── kicad-schematic-review/   reviews the schematic and writes the report
├── tools/
│   ├── texmf/                 the document style: LaTeX class, review package, fonts
│   ├── install-skills.sh      copies skills/ into .claude/skills/ for Claude Code
│   └── pack-skills.sh         zips skills/ for the Claude app
└── .claude/skills/            installed copy that Claude Code loads (made by install-skills.sh)
```

## Install the template
Clone the repo into KiCAD's user template folder, so `git pull` keeps it current. KiCAD shows that folder under Preferences > Configure Paths as `KICAD_USER_TEMPLATE_DIR`. Use the path it shows there; Windows often moves Documents into OneDrive.

macOS (Terminal):
```sh
git clone https://github.com/wrenchInTheWorks/kicad-project-kit.git ~/Documents/KiCad/10.0/template/kicad-project-kit
```

Windows (PowerShell):
```powershell
git clone https://github.com/wrenchInTheWorks/kicad-project-kit.git "$HOME\Documents\KiCad\10.0\template\kicad-project-kit"
```

The kit then appears under File > New Project from Template, in the User Templates tab.

When KiCAD makes a project from a template it copies everything except `meta/`, `.git`, `*-backups` folders, hidden files other than `.gitignore`, and anything `.gitignore` lists. It renames the `kicad-project-kit.*` files to your project's name and leaves file contents alone.

## Start a new project
1. In KiCAD: File > New Project from Template, choose kicad-project-kit, name the project.
2. Close KiCAD.
3. Open the new folder with Claude and ask it to set up the project. The `kicad-project-setup` skill:
   - moves the KiCAD project into `PCB/`: open it from there afterwards
   - renames the `project` library to the project's name (the JLCPCB importer's naming rule) and points the importer at it
   - fills in `CLAUDE.md` and writes the project README
   - interviews you for the project summary and builds its PDF
   - starts git, and creates a private GitHub repo if you say yes
4. Claude Code: install the skills into the project (KiCAD doesn't copy the hidden `.claude/` folder). See [Claude skills](#claude-skills).

## Bring an existing project onto the kit
Ask Claude to set up the project. With no `kit.json` in the folder, the setup skill fetches this repo outside the project (no submodule, no kit history in your repo) and copies in only what's needed:
- `tools/`, `skills/`, the `latexmkrc` files
- the missing `.gitignore` lines
- the field name templates and BOM columns, merged into your `.kicad_pro`
- a project library, if you don't already have one in the `libraries/X/X.pretty` layout

It writes `CLAUDE.md` (carrying over any project rules you already had) and then the project summary. It checks the netlist and ERC are unchanged afterwards. It offers to move a KiCAD project that sits at the top of the repo into `PCB/`. Run it again later on a kit project to update its tools and skills.

## Move an older kit project to this layout
Projects made with kit v0.3 or earlier keep their KiCAD files at the top, or their LaTeX sources outside `docs/latex/`. Ask Claude to update the project's kit tools: the setup skill runs `setup_project.py relayout`, which moves the KiCAD project into `PCB/`, the LaTeX sources into `docs/latex/` and the review PDFs into `docs/PCB/reviews/`, then updates the kit files and the paths in `CLAUDE.md` and the README. Close KiCAD first, and open the project from `PCB/` afterwards.

## Claude skills
The skills live in `skills/`. That's the copy to edit, and the one Claude edits: its remote file tools can't write into `.claude/`.

**Claude Code** (macOS, Windows or Linux) loads `.claude/skills/` from the project and reads `CLAUDE.md` every session. Install the skills once, and again after any skill change, then commit `.claude/skills/` so anyone who clones the project gets them:

| | |
|---|---|
| macOS, Linux, or Git Bash on Windows | `bash tools/install-skills.sh` |
| Windows PowerShell | `Get-ChildItem skills -Directory \| ForEach-Object { $d = ".claude\skills\$($_.Name)"; Remove-Item $d -Recurse -Force -ErrorAction Ignore; New-Item -ItemType Directory -Force (Split-Path $d) \| Out-Null; Copy-Item $_.FullName $d -Recurse }` |

On Windows, install Git for Windows: Claude Code then uses Git Bash for its shell, and the kit's `.sh` scripts run as they are.

**Claude app** (desktop or web): skills come from your Claude account, not from project folders. Upload each skill once under Customize > Skills > + > Upload a skill, as a ZIP:

| | |
|---|---|
| macOS, Linux | `bash tools/pack-skills.sh` (ZIPs land in `dist/`) |
| Windows PowerShell | `New-Item -ItemType Directory -Force dist \| Out-Null; Get-ChildItem skills -Directory \| ForEach-Object { py -m zipfile -c "dist\$($_.Name).zip" $_.FullName }` |

The skills read `CLAUDE.md` themselves, and use the scripts in the project's `skills/` if the installed copy has none.

In the Claude desktop app, the skills reach `kicad-cli` and TeX on your computer through an AppleScript tool, which only exists on macOS. On Windows, run the setup and the reviews from Claude Code.

## Requirements

| | macOS | Windows |
|---|---|---|
| KiCAD 10 | `kicad-cli` is in `/Applications/KiCad/KiCad.app/Contents/MacOS/` | `kicad-cli.exe` is in `C:\Program Files\KiCad\10.0\bin\` |
| TeX with XeLaTeX and `latexmk` | MacTeX | TeX Live, which includes `latexmk` and the Perl it runs on |
| Python 3 | `python3` | the `py` launcher from python.org (read `python3` in commands here as `py`) |
| git | Xcode command line tools or Homebrew | Git for Windows |
| `gh`, signed in (optional) | for setup to create GitHub repos | same |

`CLAUDE.md` lists `kicad-cli` for both systems. If KiCAD is installed somewhere else, change that line.

On Windows, TeX Live is the one to use: the kit's `latexmkrc` points TeX at `tools/texmf` through `TEXMFHOME`, which TeX Live honours and MiKTeX doesn't. With MiKTeX you'd have to register each project's `tools\texmf` as a root in MiKTeX Console.

Optional: the Fabrication Toolkit plugin (JLCPCB production files) and the JLCPCB importer plugin, both from KiCAD's Plugin and Content Manager.

## Building documents
Every LaTeX source lives in `docs/latex/`. Run `latexmk <file>.tex` there, one file at a time, on either system. The local `latexmkrc` selects XeLaTeX, keeps aux files in `.build/` and uses the class and fonts in `tools/texmf`, so nothing else needs installing. It writes each PDF to the folder the source names in a comment near its top, relative to `docs/`, so the PDFs stay easy to find:

```latex
% pdf-dir: PCB/reviews
```

A source without one (the project summary) builds into `docs/`.

## Using your own document style
The project summary and every review report are LaTeX documents built from what's in `tools/texmf`. The kit ships one style (`pascoe.cls`, its review package `pascoe-review.sty`, and IBM Plex fonts). You can swap in your own.

**Where things go.** `tools/texmf` is a TeX directory tree that each `latexmkrc` points TeX at, so whatever is in it travels with the project and builds the same on any machine:
- classes and packages: `tools/texmf/tex/latex/<your-style>/`
- fonts: `tools/texmf/fonts/truetype/` or `fonts/opentype/`. Load them by file name with `fontspec`, as `pascoe.cls` does, so nothing has to be installed system-wide.

**A light touch: restyle the kit's class.** The colours are defined near the top of `pascoe.cls` and the fonts are loaded by file name. Change those and every command the reports use keeps working, so nothing else needs touching.

**Your own class.**
1. Put your class (say `mystyle.cls`), a review package to go with it (`mystyle-review.sty`) and your fonts under `tools/texmf`.
2. Make them provide the commands in the table below, with the same names and arguments. The review skill builds reports from these and adds no layout of its own. `pascoe-review.sty` is a short example of the review part.
3. In `CLAUDE.md`, under Report, change the class and package names and the title block: document number pattern, author, status.
4. In `docs/latex/project-summary.tex`, change `\documentclass` and the title block to match.
5. Test by building the summary and an existing review report with `latexmk`.

Make the change in your own copy of the kit and every new project gets it; make it in one project and only that project does. If you share the kit, check that your fonts' licences allow it.

| Command | Used for |
|---|---|
| `\project{}` `\doctype{}` `\docnumber{}` `\revision{}` `\docstatus{}` `\docdate{}` `\author{}` | title block; statuses used are `draft` and `released` |
| `\title{}` `\subtitle{}` `\lede{}` `\maketitle` | title, the verdict line, and the opening paragraph |
| `\finding{ID}{severity}{certainty}{location}{issue}{checked against}{recommendation}` | one review finding; severity is `critical`, `major`, `minor` or `note` |
| `\stat{number}{label}` | the summary figures |
| `\refid{ID}` | finding IDs in running text |
| `\code{}` and `\mono{}` | short part numbers and names; long names that need to break |
| `ptable{colspec}` and `ptablelong{colspec}`, with `\colhead{}`, `\theadrule`, `\rowrule`, `\totalrule` | tables, and tables that can run over a page |
| `important` and `note` environments | callouts |
| the colour `pcred` | the accent colour, used for the Critical count |

## Maintaining the kit
- Before committing a change: `python3 skills/kicad-project-setup/scripts/setup_project.py kit-lint --root . --write` (`py` on Windows). It removes the `top_level_sheets` entry KiCAD writes into the `.kicad_pro` whenever the kit is opened and saved. New projects would otherwise look for `kicad-project-kit.kicad_sch`, which the template copy renames. It also checks the template metadata, the placeholders and the installed skills.
- After changing a skill: install it again (see [Claude skills](#claude-skills)), and repack it for the Claude app.
- The document style in `tools/texmf` is a snapshot. Projects keep their own copy until the setup skill updates them, so their documents keep building the same way.
- Bump `version` in `kit.json` when projects should notice a change.
