---
name: kicad-project-setup
description: Sets up a KiCAD 10 project to work with Claude and the kicad-project-kit. Finishes a project made from the kit's KiCAD template (names the generic library and files after the project, fills in CLAUDE.md), or brings an existing KiCAD project onto the kit by fetching the kit from GitHub and copying in only what's needed. Then interviews the designer to write the project summary, and starts git with an optional private GitHub repo. Use whenever the user wants to set up, start, initialise or onboard a KiCAD project, has just made a project from the kicad-project-kit template, wants an existing board ready for Claude reviews, wants to write or update a project summary, or asks to update a project's kit tools or skills.
---

# KiCAD project setup

Gets a KiCAD project to the state the `kicad-schematic-review` skill expects:
- `CLAUDE.md` in the project root with the project's names, paths and field rules
- the project library named after the project, and the JLCPCB importer pointed at it
- the kit's field name templates and BOM columns in the `.kicad_pro`
- the kit's repo layout: the KiCAD project in `PCB/`, PDFs in `docs/` (in a folder per aspect), every LaTeX source in `docs/latex/`, a folder per other aspect as it comes
- `tools/` (LaTeX class, fonts, skill scripts), `skills/` and `docs/` in place
- `docs/latex/project-summary.tex` written with the designer, and its PDF built (`docs/project-summary.pdf`)
- a git repo with a first commit, and a private GitHub repo if the user wants one

The project summary is the part that matters most. Every review checks the board against it, so a vague summary gives vague reviews. Spend the effort there.

## The kit
- Repository: `https://github.com/wrenchInTheWorks/kicad-project-kit` (also in the kit's `kit.json` as `repo`). The repo layout, rename rules and the files adopt copies are in `kit.json`.
- **Repo layout.** One repo per project, holding everything, with a folder per aspect at the top: `PCB/` for the KiCAD project (with its library tables, `libraries/`, `jlcpcb_importer.json` and exports), `docs/` for documents (the PDFs, in a folder per aspect so they're quick to find: the summary at the top, reviews in `docs/PCB/reviews/`; every LaTeX source, figure and `parts.json` in `docs/latex/`, whose `latexmkrc` sends each PDF to the folder named by the source's `% pdf-dir:` comment), and `firmware/`, `design/` and so on as the user makes them. KiCAD opens a project made from a template at the top of its folder, so the kit keeps its KiCAD files there and `new` moves them into `PCB/`.
- Script: `scripts/setup_project.py` in this skill's folder (or the project's copy at `skills/kicad-project-setup/scripts/`). Every command prints a plan and changes nothing without `--write`. `--help` lists the commands.

## Where commands run
Same split as the review skill:
- **Project shell** (the device shell, a Linux VM with the folder mounted): Python, git, `pdftoppm`; it can reach GitHub but has no KiCAD, no GitHub sign-in and no TeX fonts. Run `setup_project.py` and git here.
- **The Mac** (`applescript_execute`: `do shell script "..." without altering line endings`): `kicad-cli`, `latexmk`, `gh`, and the user's git identity.
- In Claude Code (macOS, Windows or Linux), one local shell does both: read "on the Mac" below as "in the local shell". On Windows, Python is usually `py` and Git for Windows provides `bash` for `tools/install-skills.sh`.

## Ground rules
- **KiCAD closed.** Setup moves and renames project files and edits files KiCAD holds open. Check for `~*.lck` files beside the `.kicad_pro`; if any exist, ask the user to close KiCAD and wait. After a move, the user opens the project from `PCB/`.
- **Only the project's own files.** The only library renamed or created is the project's. Never edit KiCAD's stock libraries or the user's personal ones.
- **Nothing the designer wrote is lost silently.** An existing CLAUDE.md, README or summary is read first and its content carried over; say what moved where.
- **No commit and no push without a yes.** Ask before the first commit, and again before creating or pushing to a GitHub repo.
- **No writing into `.claude/`** with remote file tools (they refuse it). The user runs `tools/install-skills.sh`; in Claude Code, run it yourself.

## Step 1: Which case is this?
Run `setup_project.py inspect --root <project root>`. The project root is the folder that holds (or will hold) `CLAUDE.md`, `docs/` and `.git`; the KiCAD files can be in a subfolder of it. `mode` says which case applies:
- **`new`**: KiCAD made this folder from the kit template (it has `kit.json`, the generic `libraries/project/`, and `{{...}}` placeholders). Go to Step 2a.
- **`adopt`**: an existing KiCAD project without the kit. Go to Step 2b.
- **`done`**: set up already. Ask what the user wants: rewrite or update the summary (Step 3), or update the kit's tools and skills (Step 2b, which updates kit-owned files and leaves the project's own alone). If `mode` also says it's on an old layout (KiCAD files at the top, or LaTeX sources outside `docs/latex/`), do Step 2c with the tools update.
- **`ask`**: several `.kicad_pro` files. Ask which board this is for (`--kicad-dir`).

Also note: lock files, the git state (`git` is null outside a repo), and whether `.claude/skills` exists.

## Step 2: Names
Ask once, in one AskUserQuestion, offering a default for each so a click accepts it:
- **Project name** as people say it (`iDoor`), for titles and CLAUDE.md. Default: the KiCAD file name, tidied.
- **Project code** for document numbers (`IDOOR` gives `IDOOR-SUM-001`, `IDOOR-REV-001`): short, capitals and digits.
- **Author** as it should appear on documents. Default: `git config --global user.name` on the Mac, or the name the user goes by.
- **Library name**, only for a new project: `default_lib` from inspect. It follows the JLCPCB importer's naming rule; accept it unless there's a reason not to.

## Step 2a: New project (from the template)
1. `setup_project.py new --root <root> --name ... --code ... --author ...` and read the plan. It:
   - moves the KiCAD project into `PCB/`: the `.kicad_*` files, both library tables, `libraries/`, `jlcpcb_importer.json`, and backups or exports named after the project
   - renames `libraries/project/` and its `.pretty` and `.kicad_sym` to the library name, and every reference to them (both library tables, `project:` prefixes, `${KIPRJMOD}` model paths)
   - fixes `meta.filename` in the `.kicad_pro` (KiCAD copies a template without editing its contents)
   - sets the JLCPCB importer's `lib_prefix` to the library name, so imported parts land in it even if the project is renamed later
   - fills CLAUDE.md and the summary's title block, and replaces the kit's README with the project's
2. Run it again with `--write`, then `inspect` once more: only the summary's content placeholders should be left.
3. Check KiCAD can load it, on the Mac: `kicad-cli sch erc --format json -o .review-work/erc.json PCB/<name>.kicad_sch`. A blank project gives no violations; a "library not found" or "not configured" message means a rename missed a reference.
4. Check for anything the template copy left out. KiCAD skips hidden folders, so `.claude/` never arrives; `.gitignore` does. If `.gitignore` is missing, copy it from the kit (Step 2b explains getting the kit).

## Step 2b: Existing project (or updating the kit's tools)
**Get the kit, outside the project.** Nothing of the kit's git history goes into the project; no submodule. In order of preference:
1. **Project shell:** `git clone --depth 1 <repo> "$HOME/kicad-project-kit-src"` (or `git -C ... pull` if it's there already). The shell's home is outside the connected folders, so the user never sees it. This works when the repo is public.
2. **Cloud session** (a private repo the project shell can't sign in to): attach the repo with `add_repo`, clone it, then copy the kit into the project's `.review-work/kit/` with `device_commit_files` (at most 50 files per call; skip `.git`). Use that as `--kit`, and delete `.review-work/kit/` after Step 2b. That needs delete permission for the folder, which git needs anyway.
3. **The installed KiCAD template** on the user's computer (`~/Documents/KiCad/10.0/template/kicad-project-kit` on macOS), if the user connects that folder. Use it read-only as `--kit`.

In Claude Code, `git clone --depth 1` into a temporary folder.

**Then:**
1. Read the project's existing `CLAUDE.md`, `README.md` and `docs/` first, if there are any.
2. `setup_project.py adopt --root <root> --kit <kit> --name ... --code ... --author ...` (plus `--kicad-dir` if inspect asked). Read the plan. It:
   - copies or updates the kit-owned files (`kit.json` lists them: `tools/`, `skills/`, the `latexmkrc` files)
   - adds the kit's missing lines to `.gitignore`
   - merges the kit's field name templates and BOM columns into the `.kicad_pro`, keeping every setting the project already has
   - uses the project's library if it's in the kit layout (`libraries/X/X.pretty` beside the `.kicad_pro`); otherwise creates one and adds it to both tables. Libraries in other layouts are left alone and listed.
   - adds `jlcpcb_importer.json` if missing
   - writes CLAUDE.md and, if there's none, a README
3. **An existing CLAUDE.md** is skipped unless you pass `--replace-claude-md`. Read it, then re-run with the flag, and carry its project-specific rules into the new one (drafting conventions, house rules, notes about the board). Tell the user what you carried over. For a project already on the kit, don't replace it: compare the kit's CLAUDE.md template with the project's and offer the rules-block changes instead.
4. Before writing, on the Mac: export the netlist (`kicad-cli sch export netlist -o .review-work/setup-before.net <root sheet>`) and the ERC report (`kicad-cli sch erc --format json --severity-all -o .review-work/setup-before-erc.json <root sheet>`).
5. Run with `--write`.
6. Prove the design didn't change: export both again, run `skills/kicad-schematic-review/scripts/netdiff.py` on the two netlists (the connections must be identical), and compare ERC violation counts by type (they must be unchanged). If anything differs, restore from git and report it.

## Step 2c: Move a project onto the repo layout
For a kit project from v0.3 or earlier (KiCAD files at the top, reviews in `docs/reviews/` or with sources in `docs/PCB/reviews/latex/`, the summary source in `docs/`), or an adopted project whose KiCAD files sit at the top of the repo, when the user agrees:
1. KiCAD closed. Commit or set aside any unrelated work first, so the move is a commit of its own.
2. On the Mac, export the netlist and the ERC report as in Step 2b, and for a board with a layout also `kicad-cli pcb drc --format json --severity-all --schematic-parity -o .review-work/relayout-before-drc.json <board>`.
3. `setup_project.py relayout --root <root>`, read the plan, then run it with `--write`. It moves the KiCAD project into `PCB/` (KiCAD's lock files stop it), every LaTeX source, figure and `parts.json` into `docs/latex/` (giving moved reviews a `% pdf-dir: PCB/reviews` line), and the review PDFs into `docs/PCB/reviews/`. Old `latexmkrc` files and `.build/` folders go. The `check` lines list what in CLAUDE.md and the README still names an old path.
4. `adopt` with the kit (Step 2b) to bring in `docs/latex/latexmkrc` and the rest of the current kit files.
5. Fix the lines `relayout` listed: in CLAUDE.md, the Paths and Report sections and the Layout section from the kit's template; in the README, its table. Comments inside released reports can stay as they are.
6. Prove nothing broke: export again from `PCB/` and compare (`netdiff.py`, ERC counts, DRC counts and parity), and rebuild one review and the summary with `latexmk` inside `docs/latex/`: the review's PDF should land in `docs/PCB/reviews/`, the summary's in `docs/`. A built PDF that differs only in its build date isn't a change worth committing; restore it.
7. Commit on a yes (`Move to the kit's repo layout`), and tell the user to open the project from `PCB/` from now on.

## Step 3: The project summary
Write `docs/latex/project-summary.tex` with the designer. Its sections, and what a reviewer needs from each:

| Section | Needs |
|---|---|
| Purpose (+ one-paragraph lede) | what the board is for, who uses it, what "working" means |
| How it works | main blocks and signal flow in plain words; the parts that matter |
| Power | source, nominal voltage, full range including transients (adaptor tolerance, load dump, battery sag), expected current |
| Environment | temperature range, moisture, vibration, enclosure, who installs it |
| Interfaces and standards | connectors, buses, radios, protocols, standards to meet |
| Assembly, volume and cost basis | assembly house, how many boards, hand-fitted parts, the quantity cost comparisons assume |
| Constraints | size, cost target, deadline, parts that must or must not be used |
| Known compromises | deliberate decisions a reviewer shouldn't flag, and why |

**Gather before asking.** The user may already have written much of this. Read what's to hand: the project's README and docs, anything they attach or point to, the schematic itself (the main parts, connectors and power entry tell you a lot), and what they've said in the conversation. Ask whether there's a document to start from. Draft every section you can, then ask only about the gaps.

**Ask in short rounds**, at most four questions each, with AskUserQuestion when an answer has natural options and a plain question when it doesn't:
1. Purpose and how it works (confirm your reading of the schematic)
2. Power and environment
3. Interfaces, assembly house, volume and cost basis
4. Constraints and known compromises

Offer "draft it with gaps marked" as a way out of any round. Mark anything unknown as `TBC:` plus what's missing, so the review treats it as unknown rather than guessing.

**Write it:**
1. Put the text in a JSON file in `.review-work/`, keyed by placeholder (`ONE_PARAGRAPH_PURPOSE`, `PURPOSE`, `HOW_IT_WORKS`, `POWER`, `ENVIRONMENT`, `INTERFACES`, `ASSEMBLY`, `CONSTRAINTS`, `COMPROMISES`). Use plain text: blank lines between paragraphs, `- ` bullets, `**bold**`, `` `code` ``. The script escapes LaTeX, so write `R&D` and `5%` as they are.
2. `setup_project.py summary --root <root> --values <file> --write`. It also fills the README's purpose line. To rewrite a summary that's already filled, or one in another format, pass `--template <kit>/docs/latex/project-summary.tex` and carry the old content over.
3. Build it on the Mac: `latexmk project-summary.tex` inside `docs/latex/`; the PDF lands in `docs/`. Render page 1 in the project shell (`pdftoppm -r 80 -png -f 1 -l 1`) and look at it before showing the user.
4. Show the user the section text and say where the PDF is. Revise until they're happy. The `\docstatus` stays `draft` until they call it final.

**Write for a reviewer**: specific numbers over adjectives ("5 V ±5% from a plug pack, 300 mA peak" beats "USB powered"), and the reasons behind decisions. If the summary says the board is automotive (or the user does), turn the Grade field on: `setup_project.py config --root <root> --grade on --write`.

## Step 4: Skills for Claude Code
If `.claude/skills/` is missing or out of date (`kit-lint` reports it for the kit; for a project, compare with `skills/`), ask the user to run `bash tools/install-skills.sh` in the project, so the first commit includes it. In Claude Code, run it yourself.

## Step 5: Git and GitHub
1. **Repo.** A project made from the template isn't a repo yet (KiCAD doesn't copy `.git`): `git init -b main`. An adopted project usually is one already; the project root should be its top level.
2. **Permission and identity.** In the project shell, git needs to delete its own lock files: request delete permission for the project folder once. The shell has no git identity, so read the Mac's (`git config --global user.name` / `user.email`) and pass it with `git -c user.name=... -c user.email=...`.
3. **First commit, on a yes.** Show `git status --short` in brief (counts by folder are enough) and ask. On yes: `git add -A && git commit -m "Set up from kicad-project-kit v<version>"`. In an adopted repo with unrelated uncommitted work, ask whether to commit it separately first.
4. **GitHub, on a separate yes.** Offer a private repo named after the folder. On yes, on the Mac: `gh repo create <name> --private --source "<root>" --remote origin --push`. If `gh` isn't installed or signed in, give the user that command instead. Never push without this yes. If the project already has a remote, just say so.

## Finish
Tell the user, briefly:
- what was renamed, created and merged
- where the summary PDF is, and which sections still say TBC
- the commit, and the GitHub link if one was made
- next step: close the loop with a first review (`kicad-schematic-review`)

## Updating the kit itself
When the user changes the kit (its repo, not a project made from it), run `setup_project.py kit-lint --root <kit> --write` before committing. It removes the `.kicad_pro`'s `top_level_sheets` entry, which KiCAD writes back whenever the kit is opened and saved. That entry would make new projects look for `kicad-project-kit.kicad_sch`, which KiCAD's template copy has renamed. It also checks the template metadata (`meta/info.html`, a 64×64 `meta/icon.png`), the placeholders and the installed skills.
