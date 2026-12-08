---
name: kicad-schematic-review
description: End-to-end review of a KiCAD 10 project's schematics. Normalises symbol fields from LCSC/Digikey data, sources and checks footprints and STEP models, runs ERC and a netlist export, reviews electrical correctness, production readiness, drafting and part choice against the project summary, then writes a LaTeX report into the project with git commits before and after. Use whenever the user asks to review, check, audit or sanity-check a KiCAD schematic, board or BOM, tidy or fill in symbol fields, source footprints, or re-review a project after fixes, even if they only name the project or folder.
---

# KiCAD schematic review

A review runs in stages, and the order matters: fields first (so every later stage knows exactly which part is fitted), then footprints, then KiCAD's own checks on the edited schematic, then the engineering review, then the report. Any stage can also run on its own when the user asks for just that part ("just do the fields pass").

The aim is a review quick enough to run, fix, and run again. Do one careful pass, be honest about certainty, and spend extra effort only where a wrong answer would be expensive. Once the report is done, offer to make the simple fixes (see "Follow-up fixes"), so the time spent finding problems turns straight into a cleaner board.

## Where this skill and its tools live

The skill ships inside kicad-project-kit, the project template. Its source is `skills/kicad-schematic-review/`, and `tools/install-skills.sh` copies it to `.claude/skills/`, where Claude Code finds it. Every project made from the kit carries it, along with:
- `CLAUDE.md`: the project's rules, including a `json kicad-review-fields` block the scripts read
- `tools/texmf`: the report's LaTeX class, review layer and fonts
- `docs/latex/latexmkrc`: build settings pointing TeX at that folder and sending each PDF to its docs folder

Projects use the kit's repo layout: the KiCAD project in `PCB/`, PDFs in `docs/` (review PDFs in `docs/PCB/reviews/`), and every LaTeX source in `docs/latex/`. CLAUDE.md's Paths section is the authority for where things are. Below, `<root>.kicad_sch` means the root sheet with its folder (`PCB/<name>.kicad_sch`), and `--project <dir>` takes the KiCAD project's folder (`PCB`). Run commands from the repo root.

The scripts are in this skill's `scripts/` folder. If this copy of the skill came without them (installed from a save card, say), use the project's copy at `skills/kicad-schematic-review/scripts/`. Remote file tools can't write into a project's `.claude/` folder, so when you improve the skill, edit `skills/` and ask the user to run `tools/install-skills.sh`.

| Script | Runs on | Does |
|---|---|---|
| `lookup.py` | Mac (network) | LCSC detail and JLCPCB class/stock for LCSC numbers and MPNs, to a JSON file |
| `jlc_search.py` | Mac (network) | JLCPCB keyword search, for Basic-part alternatives |
| `global_libs.py` | Mac | lists every library KiCAD knows outside the project (follows KiCAD 10's nested stock table), for the scope guard |
| `fields.py` | project shell | Stage 1 field normalisation; `--global` also cleans the symbol cache and project library |
| `fieldrules.py` | (helper) | part types, parameter mapping, Value and Description rules used by `fields.py` |
| `bom_fields.py` | project shell | drops removed fields from the BOM viewer's column list in the `.kicad_pro` |
| `netdiff.py` | project shell | proves two netlists have identical connections |
| `sexpr.py`, `kicad_project.py` | (helpers) | S-expression spans, sheet discovery, library tables, CLAUDE.md rules |

## Ground rules

- **Report, don't redesign.** During the review, this skill only edits symbol fields and footprint assignments, and adds footprints and 3D models to the project library. It never changes values, connections or symbols. Everything else is a finding or a recommendation; the simple ones are offered as follow-up fixes once the report is done.
- **Never overwrite a disagreement.** If supplier data contradicts the schematic (value, package, pin count), leave both as they are and raise a finding. Which side is wrong is the user's call.
- **Commit locally, never push.** Invoking this skill is the user's go-ahead for the pre-review and review commits. Pushing is not covered.
- **Show your evidence.** Every finding says what it was checked against (datasheet page, netlist, ERC, project summary), or is marked as not checked.

## Where commands run

When working through the Claude desktop app there are two places to run commands, each with its own job:

- **The project shell** (the device shell). A Linux VM with the project folder mounted. It has Python, git and `pdftoppm`, but no KiCAD, no access to supplier sites and none of the report's fonts. Use it to read and edit project files, render PDF pages, and run git.
- **The Mac itself,** for anything that needs KiCAD, the internet or the report fonts: `kicad-cli`, supplier lookups, `easyeda2kicad`, the stock footprint library, and compiling the report. Reach it with the `applescript_execute` tool: `do shell script "..." without altering line endings` (that last part keeps the output readable).

Pass files between the two through a work folder inside the project, `.review-work/` (git-ignored). Mac-side commands write there and the project shell reads from there.

Things that trip this setup up:
- **Certificates.** The python.org Python on the Mac often has no root certificates, so `urllib` fails certificate checks. Make HTTP requests by calling `curl` from Python (curl uses the macOS certificate store). Never turn verification off.
- **Git identity.** The project shell has none. Read the Mac's (`git config --global user.name` / `user.email`) and pass it to each commit with `git -c user.name=... -c user.email=... commit`.
- **Subagents** can't reach the device. Before Stage 5, copy the evidence files to the cloud with `device_stage_files` and give the subagents the staged paths.

In Claude Code (macOS, Windows or Linux), the local shell does both jobs and none of this split applies: read "on the Mac" below as "in the local shell", and use that system's paths. CLAUDE.md gives `kicad-cli` for macOS and Windows; KiCAD's settings folder is `%APPDATA%\kicad\10.0` on Windows and the stock libraries are under `C:\Program Files\KiCad\10.0\share\kicad\`. On Windows the virtual environment's tools are in `tools\.venv\Scripts\`.

## Preflight

1. **Read `CLAUDE.md`** in the project root. It holds the project's rules (see "What CLAUDE.md provides" at the end). If it's missing, stop and tell the user to run the project setup skill first; without the field spec and paths, a review would invent its own conventions.
2. **Read the project summary** (`.tex` source; path from CLAUDE.md, default `docs/latex/project-summary.tex`). Note the purpose, operating environment, supply range including transients, assembly house, production volume and cost basis, size and cost targets, interfaces and standards, and known compromises. Keep these in front of you for every later stage: the question is not only "will it work" but "does it do what this project needs".
3. **Check KiCAD is closed.** Look for KiCAD lock files (names starting `~` and ending `.lck`) beside the project files. If any exist, ask the user to close KiCAD and wait. If KiCAD saves over a schematic after this skill edits it, the edits are silently lost.
4. **Git baseline.**
   - Confirm the project is a git repo.
   - In the project shell, git needs to delete its own lock files, which that shell can't do by default. Request delete permission for the project folder once, at the start of the run.
   - Check `.gitignore` covers KiCAD lock files (`*.lck`), the backups folder (`*-backups/`), `.DS_Store`, `.review-work/` and the LaTeX aux folder `.build/`. If not, stop and say so: otherwise the commit sweeps them in.
   - If the working tree has changes, commit them: `git add -A && git commit -m "review: pre-review snapshot"`.
   - If it's clean, use the current `HEAD` as the baseline rather than making an empty commit.
   - Record the baseline hash for the report.
5. **Tools.**
   - `kicad-cli` (on the Mac): the path from CLAUDE.md, otherwise `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`. Run `kicad-cli version`. Fontconfig warnings in its output are harmless.
   - `easyeda2kicad` (on the Mac): in the project's git-ignored virtual environment, `tools/.venv/bin/easyeda2kicad`. If missing, create it: `python3 -m venv tools/.venv && tools/.venv/bin/pip install easyeda2kicad`.
   - Check `--help` for each tool the first time it's used in a session; flags change between versions.
6. **First run or re-run?** Find the most recent commit whose message starts `review: schematic review`, and the most recent report in the reviews folder. If both exist, this is a re-run (see "Re-runs").
7. **Find the schematics.** Start at the root sheet (same name as the `.kicad_pro`) and follow every `(sheet ...)` reference to collect all sheet files.

## Stage 1: Fields

**Collect parts.**
- Read every placed symbol in every sheet. Skip power and flag symbols (references starting `#`) and anything with `(in_bom no)`.
- Group multi-unit symbols by reference: they are one part, and their fields must match.
- A sheet used more than once stores its symbols once, so a field edit there changes every instance. Treat it as one part for lookups.
- If the project uses KiCAD 10 variants, note them; edit the base fields unless CLAUDE.md says otherwise.
- Deduplicate into unique parts so each part number is looked up once.

**Identify each part.**
1. A supplier part number: an SPN field paired with a Supplier field (CLAUDE.md gives the exact names). Look it up at that supplier.
2. Otherwise the MPN field: look it up on LCSC first, then Digikey. If LCSC lists the part but it's out of stock, still use the LCSC data and flag the stock status.
3. Neither: record "no part number" as a production finding and suggest a suitable LCSC part (prefer JLCPCB Basic when the project assembles there). Don't write the suggestion into the schematic. When the Value is itself a part name (`AMS1117-3.3`), pass it to `lookup.py` too: `fields.py` then notes the matching LCSC number, which makes the finding concrete. Writing it in is a follow-up fix, after the user picks the part.

**Look it up.** Run `scripts/lookup.py <project>/.review-work/lookups.json <LCSC numbers and MPNs...>` on the Mac: it does both requests below for every part in one go. Live data comes first because it gives current stock and price. These are the undocumented endpoints the supplier websites use themselves, so if one changes or fails, fall back to the web search route below.
- **LCSC detail:** `curl -s -A 'Mozilla/5.0' 'https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=<Cnumber>'`. Under `result`: `productModel` (MPN), `brandNameEn`, `encapStandard` (package), `productIntroEn`, `stockNumber`, `productPriceList` (`ladder`, `usdPrice`), `paramVOList` (specs), `pdfUrl` (datasheet).
- **JLCPCB search:** `POST https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList` with JSON `{"keyword":"<Cnumber or MPN>","currentPage":1,"pageSize":5}`. Under `data.componentPageInfo.list[]`: `componentCode` (LCSC number), `componentLibraryType` (`base` is Basic, `expand` is Extended), `preferredComponentFlag` (believed to mark preferred or promotional Extended parts; confirm against the part page the first time it matters), `stockCount`, `componentPrices`, `dataManualUrl`. Searching by MPN here is also the way to find an LCSC number for a part that only has an MPN.
- **Digikey** blocks plain requests, so use web search for it.

Web search fallback: search for the part number and fetch the LCSC and JLCPCB part pages from the results:
- The JLCPCB part page shows the Basic or Extended classification.
- The LCSC page gives the spec table and a stable datasheet link.
- Stock figures in search snippets can be weeks old; record them as unverified.

Capture for each unique part: manufacturer, MPN, supplier and SPN, description, key specs, package, datasheet URL, stock (with source and date), JLCPCB classification, unit price at the summary's volume, and lifecycle status if shown.

**Clean up supplier text.** LCSC sometimes returns no English description (an empty value or the text `nan`); fall back to JLCPCB's `describe`. LCSC's one-liners end with the category name and `RoHS`, which are dropped. Strip Chinese-language text from anything written to a field (`YAGEO(国巨)` becomes `YAGEO`), because it means nothing in an English BOM and the report font can't render it.

**Keep the fabrication tool's field filled.** CLAUDE.md names the field the project's BOM tool reads for the supplier number. Fabrication Toolkit, for example, reads `LCSC Part #`, `LCSC Part`, `LCSC` and similar, then falls back to `MPN`, and never reads `SPN`. If that field goes empty, the JLCPCB BOM breaks.

**Check the match before writing.** The part found must agree with the symbol: value, package size against the assigned footprint, pin count against the symbol. A mismatch is a finding (usually Major or Critical, certainty Confirmed), and that part's fields are left alone.

**Write the fields.** CLAUDE.md defines everything below, in prose and in its rules block.
- **Part type first.** Each part gets a type from its LCSC category (resistor, ceramic or polarised capacitor, inductor, ferrite, crystal, fuse, LED, zener, TVS, diode, MOSFET, BJT, relay, switch, connector, regulator), and complex for everything else. The reference letter decides only when there's no category, so a thermistor on an `R` reference stays complex rather than being treated as a resistor.
- **Fields by type.** Every part gets the standard fields. Each type adds its own (a resistor: Tolerance, Power; a MOSFET: Type, Voltage, Current, Rds(on), Vgs(th)), filled from the supplier's parameters. Shared names mean the same thing everywhere, so the BOM can sort by Voltage or Current across types. `Grade` is added to every part only when CLAUDE.md turns it on (automotive projects).
- **Value.** Passives are written in one form (`4k7` and `4.7k` become `4.7kΩ`; `0.1uF` becomes `100nF`; `120Ω ±1%` becomes `120Ω`), but only when the old and new mean the same quantity; anything unreadable is left alone and noted. LEDs get `MPN (Colour)`. Connectors keep the designer's label. An empty Value gets the MPN. Never change what a Value means: if the supplier's value differs, that part is skipped and it's a finding.
- **Description.** Passives, discretes and regulators get one built from their fields (`RES 10kΩ ±1% 100mW 0603`, `MOSFET N-channel 30V 5.7A SOT-23`), so the BOM reads and sorts cleanly. Complex parts keep the description they have; an empty one, or one that's only a list of supplier parameters, gets the supplier's one-liner. KiCAD's stock-library boilerplate (`script generated (kicad-library-utils/...)`) is trimmed.
- **Datasheet.** A link to a PDF that someone chose is kept. Empty fields, `~` and supplier product-page links get the LCSC datasheet PDF.
- **Parts the user fits themselves** (CLAUDE.md says how they're marked, e.g. Supplier "Stocked at Home"): look up specs by MPN but skip stock and price. Add whatever CLAUDE.md says keeps them out of the assembly files. For Fabrication Toolkit, that's a hidden field named exactly `dnp`: the plugin then leaves the part out of the placement file and writes "DNP" in place of its LCSC number in the BOM.
- **Fields outside the type's list:**
  - The same information under another name (`LCSC Part`, `Manufacturer_Part_Number`, `Voltage Rating`): moved into the standard field, the old one removed.
  - Supplier and importer leftovers (`Add into BOM`, `JLCPCB Source Symbol`, `Package`...): removed.
  - Passives, discretes, switches, relays and connectors end up with exactly their type's fields; anything else is removed.
  - Complex parts and regulators keep part-specific fields that a review would use (an MCU's flash size when firmware is tight). `fields.py` lists these as `undecided` for you to judge.
- **Data that changes** (stock, price, Basic/Extended, lifecycle) never goes in a field; it goes in `parts.json` and the report.
- Leave the Footprint field alone in this stage.
- Hide every field except those CLAUDE.md lists as visible.
- Log every field added, changed or removed, per reference, for the report.

**Run it with `scripts/fields.py`.** It applies everything above from the CLAUDE.md rules block. It edits the placed symbols' own properties (matched by `uuid`), builds new properties by copying an existing hidden one rather than writing syntax from memory, and keeps the CLAUDE.md order.
1. Export a netlist first, on the Mac: `kicad-cli sch export netlist -o .review-work/before.net <root>.kicad_sch`.
2. On the Mac, run `global_libs.py .review-work/global-sym-libs.txt`. Then the dry run: `fields.py --project <dir> --lookups .review-work/lookups.json --log .review-work/fields-log.json --global --orphan-lib <nicks> --global-libs .review-work/global-sym-libs.txt`. For `--orphan-lib`, list the symbol-library nicknames the schematic uses that are in neither the project's `sym-lib-table` nor that list (ERC's "library not configured" warnings name them). Leave it out if there are none.
3. Read the plan, one line per reference: its type, the lookup used, fields added/changed/removed, and any of these:
   - `undecided`: extra fields on a complex part. Judge keep or remove (part-specific and useful: keep; cosmetic or duplicated: remove), then re-run with `--keep ...` and `--remove ...`.
   - `empty`: type fields the supplier data didn't fill. Fill the ones you can establish from the datasheet or the schematic (a connector's `Pins`, a sensor's `Interface` such as `I2C 0x76`) with `--set REF:Field=Value`, and leave the rest empty. `--set` takes only the type's own fields, and every value set this way is listed in the report as "set by review", with its source.
   - `skipped`, plus an issue: supplier data disagrees with the schematic. Nothing was changed on that part; raise the finding.
   - notes: an unreadable Value, a part with nothing to look up, or a Value that matches an LCSC part.
   Check each part's type in the plan too: a part on the wrong type gets the wrong fields. If one is wrong, the LCSC category was unusual; fix the type's `category` / `exclude` keywords in the CLAUDE.md block (and mention it in the report) rather than working around it.
4. Run again with `--write`, then once more without it: the second pass must report no changes.
5. `bom_fields.py --project <dir> --write`.
6. Export the netlist again and run `netdiff.py before.net after.net`: the connections must be identical. If they aren't, or KiCAD can't load the file, restore with `git checkout -- <files>`, report it, and carry on without the change.

**Remove fields everywhere, not just from the symbols.** A field deleted only from the placed symbols lingers in three other places:
- **The BOM viewer's column list** in the `.kicad_pro` (`schematic.bom_settings.fields_ordered`, and each saved BOM preset). It shows up there as an empty column. `bom_fields.py` handles this.
- **The schematic's symbol cache** (`lib_symbols`).
- **The project's own symbol library.**

Leave the last two dirty and the fields come back the next time someone runs "Update symbols from library". `fields.py --global` strips them from both. Run all of this with KiCAD closed.

**Stay inside the project.** The cleanup only ever touches:
- the project's own library files (`${KIPRJMOD}` entries in `sym-lib-table`)
- the schematic's cached copies of symbols from those libraries
- cached copies of symbols whose library exists nowhere (`--orphan-lib`)

Libraries outside the project are never edited, and neither are their cached symbols: KiCAD's stock libraries (`Device`, `power` and the rest) and the user's personal libraries. Editing a stock symbol's cache would make KiCAD report it as changed, and stock and personal library files belong to every project, not this one. `fields.py` enforces this. It refuses `--orphan-lib` without the `global_libs.py` list, and refuses any library on that list.

## Stage 2: Footprints and 3D models

Work through every unique part, not just those missing a footprint.

**Broken links first.** Check every Footprint field's library nickname exists in the project's `fp-lib-table` or the global one (`~/Library/Preferences/kicad/10.0/fp-lib-table` on the Mac). Projects copied from other projects often point at a library that isn't there. A broken link counts as "wrong": reassign it, preferring a stock footprint identical to the one intended.

**Working footprints are reviewed, not replaced.** If an existing footprint resolves and fits the part but doesn't match KiCAD's style, raise a Minor finding that names the stock equivalent. Swapping it is offered afterwards as a follow-up fix, because pad numbering can differ.

**Source order** when a footprint is missing or wrong:
1. **KiCAD's own library,** when a stock footprint matches the datasheet's recommended land pattern. This is the surest way to match KiCAD's style.
2. **EasyEDA,** via `easyeda2kicad` with the LCSC number (footprint and 3D model). Download to a temporary folder, restyle it (below), then add it to the project library.
3. **Drawn from the datasheet's** recommended land pattern.

Put new footprints in the project's library (name and path from CLAUDE.md), assign them as `<library>:<footprint>`, and make sure the project's `fp-lib-table` lists the library.

**Match KiCAD's style.** The stock library is on the Mac at `/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/`. EasyEDA footprints always need restyling: their line widths differ from KiCAD's (an EasyEDA 0402 uses 0.15 mm silkscreen where KiCAD's uses 0.12 mm). Open a stock KiCAD footprint of a similar package and copy its conventions rather than guessing: silkscreen, fab and courtyard line widths, courtyard clearance, pin 1 marker style, reference and value text sizes and layers. Copy the file structure of a stock KiCAD 10 `.kicad_mod` too.

**Check every footprint, stock ones included:**
- **Pin mapping.** Symbol pin numbers, footprint pad numbers and the datasheet pinout must agree. SOT-23 and SOT-223 transistors and regulators, diodes, LEDs, polarised capacitors and connectors are the usual traps, because pinouts vary between manufacturers. A mismatch is Critical (or Major if the two errors happen to cancel out).
  - For diodes and other polarised parts, find which pad the footprint's silkscreen marks as cathode or pin 1 (band, arrow, corner marks), and compare it with the symbol's pin names. KiCAD's convention is diode pin 1 = cathode; EasyEDA-derived symbols often number the anode as pin 1.
  - Datasheet pinouts are usually drawings, not text. Render the page with `pdftoppm` and look at it rather than trusting extracted text.
  - Some JLCPCB datasheet links need a browser session and return HTML. Use LCSC's `pdfUrl` instead.
- **Pin count.** A symbol with fewer pins than its footprint has pads leaves copper unconnected. Also check the footprint doesn't carry geometry the use doesn't want: an Edge.Cuts line, for example, ends up in the board outline.
- **Land pattern** (downloaded and drawn footprints): pad size, pitch, row spacing, exposed pad, paste and thermal vias against the datasheet. Record the key dimensions and the datasheet page they came from.

**3D models.** Keep the STEP model only, put it in the project's 3D folder, and reference it as `${KIPRJMOD}/<path>/<name>.step` so the project stays portable. Leave stock footprints' own models alone.

**Flag for the report:**
- every drawn footprint goes under "Check by hand", with its dimensions and datasheet page
- every downloaded footprint and model goes under "Changes made"
- any footprint that couldn't be verified

## Stage 3: ERC and netlist

Run both on the Mac against the root sheet, after stages 1 and 2 so they see the edited schematic. Write the output to `.review-work/`:
- `kicad-cli sch erc --format json --severity-all -o .review-work/erc.json <root>.kicad_sch`. Violations are under `sheets[].violations[]`, each with a `severity` and `type`.
- `kicad-cli sch export netlist -o .review-work/netlist.net <root>.kicad_sch`

Treat the netlist as the final word on connections. If your reading of the raw files disagrees with it, trust the netlist and mention the disagreement.

Triage every ERC violation: a real problem becomes a finding; a harmless one gets a one-line reason. List any exclusions already set in the project, with a note if one looks like it's hiding a real problem.
- ERC JSON positions are in units of 100 mm: multiply by 100 to get schematic millimetres.
- Tiny unconnected wire stubs sitting on a part's pins usually mean wiring that was started and never finished. Look at what the part sits next to for what it was meant for.

## Stage 4: Review

Work through the passes in order, with the project summary in front of you the whole time: a circuit that works but misses what the project is for is still a finding. Use the datasheets captured in Stage 1. A finding is Confirmed only when it was checked against a datasheet, the netlist or ERC.

**A. Electrical correctness**
- Supplies: every supply pin connected; decoupling per datasheet (values, count, placement notes); bulk capacitance; regulator input and output capacitors, including LDO stability requirements; enables; sequencing.
- Protection sized to the summary's environment: reverse polarity, transients (load dump for automotive), ESD on external connectors, fusing and current limits.
- Ratings against reality: work out each net's voltage from the netlist and regulators, then check every part against it. Include MLCC DC-bias derating, resistor power, diode and MOSFET voltage and current, MOSFET gate thresholds against the drive voltage, and temperature range against the environment.
- Logic: pull-ups and pull-downs (I2C, open drain, reset, enable, boot and strapping pins), floating inputs, level compatibility between voltage domains, unused pins handled the way the datasheet asks.
- MCUs: reset network, boot configuration, clock (check crystal load capacitors by calculation), programming and debug access, analogue supply filtering.
- Interfaces: connector pinouts against the mating part or spec, USB (CC resistors, ESD, series resistors), CAN (termination, transceiver supply), other buses.
- Analogue: divider ratios, ADC source impedance, filter corner frequencies against intent.
- Polarity and current: diodes, LEDs (current-limit resistor against rated current), polarised capacitors.

**B. Production readiness**
- Every BOM part has a sourced part number; out-of-stock, single-source, end-of-life and not-recommended parts are flagged.
- Every part has a footprint; DNP is marked consistently, including across variants.
- Assembly-house fit, using the summary's house and volume: availability, Basic or Extended at JLCPCB, hand-placed parts, moisture sensitivity, through-hole and double-sided placement.
- Testability: test points on key rails and signals, programming access.

**C. Drafting and readability**
- Annotation complete, with no `?` references.
- Title block filled: title, revision, date.
- Net names meaningful and consistent, especially power nets.
- No-connect flags on intentionally unused pins.
- Sheets organised so signal and power flow read naturally, nothing overlaps, and non-obvious decisions are explained with notes.
- Any drafting conventions in CLAUDE.md.

**D. Part appropriateness** (raise these as you meet them in A to C): ratings over or under what the circuit needs, a package larger than the design needs (or too small for the assembly method), tolerance tighter or looser than needed, a cheaper or better-stocked equivalent that does the same job.

**Finding format.** Each finding has:
- **ID:** E, P, D or A plus a number (electrical, production, drafting, appropriateness)
- **Severity** and **certainty**
- **Location:** sheet, references, nets
- **The issue,** and why it matters for this project
- **What it was checked against**
- **A recommendation**

**Severity**
- **Critical:** won't work, or damages something
- **Major:** works, but is unreliable, out of spec, or costs real money
- **Minor:** worth improving
- **Note:** for information

**Certainty**
- **Confirmed:** checked against the datasheet, netlist or ERC
- **Likely:** sound reasoning, not checked against a source
- **Check:** unsure, and needs the user's eyes

## Stage 5: Targeted second opinion

Get an independent check on every Critical or Major finding that isn't Confirmed. For each one, start a fresh subagent and give it:
- the claim, phrased as a neutral question ("Does U3's EN pin have a defined level when Q1 is off?")
- the relevant files: netlist, sheet, datasheet link

Don't give it your reasoning, so it can't simply agree with you. Run these checks in parallel.

Outcomes:
- **Verified with evidence:** raise the finding to Confirmed.
- **Refuted:** set certainty to Check, mark the finding disputed, and list it under "Check by hand" with both views.
- **Inconclusive:** leave the finding as it was.

If subagents aren't available, re-derive each claim yourself from the source files, starting fresh, and say in the report that the second opinion wasn't independent.

## Stage 6: Recommendations

This section is open-ended. Use everything the review turned up, and the project summary, to suggest changes worth making. Typical ground:
- JLCPCB Extended parts that have Basic or promotional Extended equivalents. If you put numbers on the savings, quote current fees from JLCPCB's site with the date.
- BOM consolidation: near-identical values that could share one part, or the same capacitor value in several voltage ratings.
- Cheaper, smaller or better-stocked equivalents.
- Simplifications.
- Robustness or testability improvements.
- Anything the summary implies the board should do that the design doesn't yet cover.

For each recommendation give what, why, the expected effect (cost, reliability, size, effort) and any risk. These are suggestions; never apply them.

## Stage 7: Report

**Where:** the LaTeX sources folder from CLAUDE.md (default `docs/latex/`), named per CLAUDE.md (default `YYYY-MM-DD_schematic-review-NNN.tex`, NNN the review number). Figures the report includes go there too. Start the report with its header comments and a `% pdf-dir: PCB/reviews` line (the reviews folder from CLAUDE.md, relative to `docs/`): the `latexmkrc` reads it and builds the PDF there, so the reviews folder lists only the reports.

**Write `parts.json` beside the report source,** with one record per unique part: identity, the supplier data from Stage 1, stock status and its source, JLCPCB classification, price, and lookup date. The next re-run reuses it.

**Build it in the project's document style.** CLAUDE.md's Report section names the document class and the review package. The kit's default is the M. Pascoe document system: `\documentclass{pascoe}` plus the review layer `\usepackage{pascoe-review}`. Whichever it is, the class, package and fonts live in the project's `tools/texmf`, and the style provides the components listed below (the kit README lists them for anyone writing their own). The `latexmkrc` in `docs/latex/` points TeX there, so the report builds the same on any machine with TeX, whatever is installed globally.
- **Title block,** from CLAUDE.md: `\project`, `\doctype{Schematic review}`, `\docnumber` (one number per review, e.g. `IDOOR-REV-001`), `\revision{A}`, `\docstatus{released}`, `\author{Claude for M. Pascoe}`, `\docdate` (ISO).
- **Title:** `\title{Schematic review}`, with `\subtitle` set to the verdict in a few words (e.g. "Not ready to order"). `\lede` gives the verdict in a short paragraph naming the finding IDs that drive it.
- **Use the class's own components** rather than inventing new ones:
  - `\finding{ID}{critical|major|minor|note}{Certainty}{Location}{Issue}{Checked against}{Recommendation}` for every finding
  - `\stat{number}{label}` for the summary figures (Critical count in `pcred`)
  - `\refid{E-01}` for finding IDs in running text
  - `\code{...}` for short part numbers, field and file names; `\mono{...}` for long names that must break
  - `ptable` for short tables and `ptablelong` for ones that may run over a page, with `\colhead`, `\theadrule`, `\rowrule` and `\totalrule`
  - the `important` callout around "Check by hand"
- **Compile on the Mac:** run `latexmk <report>.tex` inside `docs/latex/`, one file at a time. The local `latexmkrc` selects XeLaTeX, puts aux files in `.build/`, sets `TEXMFHOME` to the kit's tree and writes the PDF to the `% pdf-dir:` folder (`docs/PCB/reviews/`).
- Escape LaTeX special characters in part numbers and net names (`_ # % & $ ^ ~ { } \`); net names like `+3V3` and `/USB_D+` are common culprits.
- Write Ω, µ and ± as plain Unicode characters (`\textOmega` isn't defined under fontspec), and keep Chinese-language text out of the report.
- Use ragged-right `p{}` columns in tables.
- The report can't contain its own commit hash. Show the baseline hash in the summary, and call the review commit "the commit adding this report".
- Fix any compile errors. Then render every page to an image (`pdftoppm`) and look at it: text running past the margin, squashed tables and odd spacing don't show up in the log.

**Sections**
1. **Summary:** project, revision, baseline and review commit hashes, finding counts by severity, overall verdict
2. **Changes made:** fields added, changed and removed per reference; footprints (stock, downloaded, drawn); 3D models
3. **ERC results**
4. **Findings:** electrical, production, drafting, in severity order within each
5. **Part appropriateness**
6. **Recommendations**
7. **Check by hand:** drawn footprints with dimensions and datasheet pages, disputed and Check-certainty findings, out-of-stock parts, anything unverified
8. **Since the last review** (re-runs only): each earlier finding marked Fixed, Still open or Changed, plus the new findings

## Finish

1. Commit everything the review changed or created (schematics, library, models, report, PDF, `parts.json`): `git add -A && git commit -m "review: schematic review YYYY-MM-DD"`, with finding counts by severity in the commit body. Don't push.
2. Tell the user: counts by severity, one line per Critical finding, anything they must check by hand, and where the report is. The diff between the baseline and review commits shows exactly what the review changed.
3. Offer the quick fixes (next section). After spending the time finding the problems, the mechanical fixes cost little, and a numbered list makes them easy to say yes to.

## Follow-up fixes

The review itself stays report-only, but once it's done, offer to fix the findings that are simple and mechanical. List them by finding ID, with one line each on what would change, and apply only the ones the user picks.

**Offer these** (simple, mechanical, easy to verify):
- **Swap to a stock footprint** when KiCAD's equivalent has the same pad count and numbering as the current one, so the symbol's pins still land on the same pads (e.g. an EasyEDA SOT-23 to `Package_TO_SOT_SMD:SOT-23`). Confirm the numbering by comparing the two footprint files, not by assumption.
- **Restyle a project-library footprint** to KiCAD conventions: silkscreen, fab and courtyard line widths, courtyard clearance, pin 1 marker, reference and value text. Never move, resize or renumber pads.
- **Fill or tidy fields:** empty Values, the title block (from CLAUDE.md and the project summary), Values that carry extra text (tolerance in the Value, for example).
- **Symbol tidy-ups that don't change connections:** set "Unspecified" pin types to Passive, add PWR_FLAG to supply nets that ERC flags, re-link a symbol to an identical copy in a library the project actually has.
- **Library housekeeping:** footprints in the project library that nothing uses, and backup files. Removing files is a deletion: name each file and get a yes first.

**Don't offer these as quick fixes.** Explain them, and help properly if the user asks:
- anything that changes a connection, a value or a part, or adds or removes components
- pin-to-pad mapping changes: fixing a symbol's pin numbering, or a footprint swap whose pad numbering differs (e.g. `Diode_SMD:D_SMA`, where pin 1 is the cathode, or `SW_PUSH_6mm`, numbered 1, 1, 2, 2). Get one half wrong and the board is built backwards, so these need the user's eyes on both halves together.

**Applying them:**
- Check KiCAD is closed (lock files), exactly as in Preflight.
- After each change, prove nothing else moved:
  - The netlist's `(nets ...)` section must be unchanged, unless the fix is meant to change it (a PWR_FLAG adds nothing to the nets).
  - For a footprint restyle, the pad blocks must be byte-for-byte identical before and after.
  - ERC should only lose violations, never gain them.
- Commit with `review: follow-up fixes YYYY-MM-DD`, listing the finding IDs fixed in the body. The user's yes to the fixes covers this commit; still never push.
- Leave the review report as it is: it's the record of what was found. The next re-run marks those findings Fixed.

## Re-runs

- **Baseline:** the last `review: schematic review` commit.
- **What changed:** diff the sheet files between that commit and the new baseline, and find symbols added, removed or with changed fields (match by `uuid`).
- **Unchanged parts:** reuse their records from the previous `parts.json`, and skip their lookups and footprint checks.
- **Changed and new parts:** run stages 1 and 2 in full.
- **Stages 3 to 7 cover the whole board every time,** because a change in one place can break another.
- **Earlier findings:** match each one to the new results by location, category and issue. Keep the old ID for the same issue, give new issues the next free number, and mark each earlier finding Fixed, Still open or Changed.

## What CLAUDE.md provides

The project setup skill writes CLAUDE.md from the kit's template. This skill expects it to give:
- **Field spec:** standard field names, order and formats; part types and their fields; Value and Description formats; which fields are visible. The same rules sit in a fenced `json kicad-review-fields` block that the scripts read:
  - `fields`, `visible`; `grade` and `grade_param` (the Grade field, on when the project needs it)
  - `classes`: the part types, in matching order. Each has `category` keywords matched against LCSC's category (with `exclude` keywords that veto a match), `prefix` reference letters used when there's no category, `params` (which supplier parameters fill which field; see the top of `fieldrules.py` for the forms), `optional` fields kept only when filled, `value` (`reformat` with a unit, `fill`, `mpn_colour` or `label`), a `description` template (`[...]` groups drop out when a field in them is empty; `supplier` keeps the supplier's text), and `normalised: false` for types that may keep extra fields. The one marked `default` catches everything else.
  - `aliases`: old field names merged into standard ones
  - `junk_fields`: tool leftovers to remove
  - `fab_field`, `user_fitted`, `supplier_order`
  
  If the prose and the block disagree, say so and ask which is right.
- **Supplier field names** (SPN, Supplier, MPN, Manufacturer), and the supplier order if it differs from LCSC then Digikey.
- **The field the fabrication tool reads** for the supplier number (for Fabrication Toolkit, `LCSC`), and how parts the user fits themselves (e.g. "Stocked at Home") are marked so they stay out of the assembly files (for Fabrication Toolkit, a `dnp` field).
- **Value and Description rules:** the formats by part type. Empty Values are filled either way.
- **Paths:** KiCAD project, project summary, reviews folder, project library (footprints, symbols, 3D models), `tools/texmf`, the review scripts, and `kicad-cli`.
- **Report title block:** `\docnumber` pattern, author, status.
- **Report naming** convention.
- **Drafting conventions and house rules.**

If an item is missing, use the default named in this skill and say so in the report, so the gap gets noticed and filled in CLAUDE.md.
