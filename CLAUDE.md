# {{PROJECT_NAME}}: project rules for Claude

Made from kicad-project-kit v{{KIT_VERSION}}. The `kicad-project-setup` skill filled this in; edit anything here as the project's rules change.

## Skills in this project
- `kicad-schematic-review` (source in `skills/`): reviews the schematic, tidies symbol fields, checks footprints, runs ERC and writes a report into `docs/PCB/reviews/`.
- `kicad-project-setup` (source in `skills/`): set this project up from the kit; run it again to rewrite the project summary or update the kit's tools and skills.
- Claude Code loads skills from `.claude/skills/`; `tools/install-skills.sh` copies them there from `skills/`. In the Claude app, install them once from the ZIP that `tools/pack-skills.sh` makes (see README).
- Claude can't write into `.claude/` with its remote file tools: it edits `skills/`, and you run `tools/install-skills.sh`.

## Layout
One repo holds the whole project, with a folder per aspect at the top, made as it's needed:
- `PCB/`: the KiCAD project, its library tables, `libraries/`, `jlcpcb_importer.json` and exports
- `docs/`: the PDFs, in a folder per aspect so they're quick to find (the project summary at the top, reviews in `docs/PCB/reviews/`); every LaTeX source lives in `docs/latex/`
- other aspects as they come (`firmware/`, `design/`, `mechanical/`...)
- `tools/` and `skills/`: the kit's tools and Claude skills; `.review-work/`: review scratch space (git-ignored)

## Paths
- KiCAD project: `{{KICAD_PROJECT}}.kicad_pro` (root sheet `{{KICAD_PROJECT}}.kicad_sch`). Scripts that take `--project` want its folder.
- Project summary: `docs/latex/project-summary.tex` (PDF: `docs/project-summary.pdf`)
- Reviews: PDFs in `docs/PCB/reviews/`; their LaTeX sources, figures and `parts.json` in `docs/latex/`
- Project library nickname: `{{LIB_NAME}}` (the JLCPCB importer's `lib_prefix` is set to match)
  - footprints: `{{LIB_PATH}}/{{LIB_NAME}}.pretty`
  - symbols: `{{LIB_PATH}}/{{LIB_NAME}}.kicad_sym`
  - 3D models: `{{LIB_PATH}}/3dmodels/`, referenced as `${KIPRJMOD}/libraries/{{LIB_NAME}}/3dmodels/<name>.step`
- LaTeX tree (pascoe class, review layer, IBM Plex): `tools/texmf`
- Review scripts: `skills/kicad-schematic-review/scripts/` (installed copy in `.claude/skills/`)
- kicad-cli: macOS `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`; Windows `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`

## Symbol fields
Every BOM part carries the standard fields, in this order:
`Reference`, `Value`, `Footprint`, `Datasheet`, `Description`, `Manufacturer`, `MPN`, `Supplier`, `SPN`, `LCSC`

- `Supplier`: where the part is bought from: `LCSC`, `Digikey`, or `Stocked at Home`.
- `SPN`: that supplier's part number. Empty for `Stocked at Home`.
- `LCSC`: the LCSC / JLCPCB part number. The Fabrication Toolkit plugin reads this field for the JLCPCB BOM, so fill it whenever an LCSC number is known, even when `Supplier` is something else.
- Only `Reference` and `Value` are shown on the schematic.
- Data that changes over time (stock, price, JLCPCB Basic/Extended, lifecycle) stays out of the symbols: it goes in each review's `parts.json` and report.

### Extra fields by part type
The part type comes from LCSC's category, falling back to the reference letter. Field names are shared across types, so `Voltage` means the rating that matters for that type.

**Passives** (exactly these fields; anything else is removed)

| Type | Refs | Value | Extra fields |
|---|---|---|---|
| Resistor | R | `10kΩ` | Tolerance, Power |
| Ceramic capacitor | C | `100nF` | Tolerance, Voltage, Dielectric (X7R, C0G...) |
| Electrolytic / tantalum / polymer capacitor | C | `100uF` | Tolerance, Voltage, Dielectric (Al-elec, Tantalum, Polymer), ESR, Temp Range |
| Inductor | L | `4.7uH` | Tolerance, Current (rated), Isat, DCR |
| Ferrite bead | FB | `600Ω@100MHz` | Current, DCR |
| Crystal | Y | `16MHz` | Tolerance (ppm), Load Capacitance, ESR, Temp Range |
| Fuse / PTC | F | hold current, `500mA` | Type (PTC, Fast, Slow), Current (hold), Voltage (max) |

**Discretes and electromechanical** (exactly these fields)

| Type | Refs | Value | Extra fields |
|---|---|---|---|
| Diode: signal, rectifier, Schottky | D | MPN | Type, Voltage (Vr), Current (If), Vf |
| Zener | D | MPN | Type, Voltage (Vz), Power, Tolerance |
| TVS | D | MPN | Type (uni/bidirectional), Voltage (Vrwm), Power (Ppp), Vclamp |
| LED | D / LED | `MPN (Colour)` | Colour, Vf, Current |
| MOSFET | Q | MPN | Type (N/P-channel), Voltage (Vds), Current (Id), Rds(on), Vgs(th) |
| BJT | Q | MPN | Type (NPN/PNP), Voltage (Vceo), Current (Ic) |
| Switch | SW | MPN | Circuit, Voltage, Current (contact rating) |
| Relay | K | MPN | Coil (`5V 125Ω`), Circuit (contact form), Voltage, Current (contact rating) |
| Connector | J / P | your label (`USB-C`, `PROG`) | Pins, Mating MPN (when there is one) |

**Complex parts** (ICs, regulators, MCUs, sensors, modules): the standard fields plus
- every one: `Supply` (operating range, `2.7V~3.6V`) and `Temp Range`
- regulators: also `Voltage` (Vout) and `Current` (Iout); `Supply` is the input range
- anything on a shared bus: `Interface` (`I2C 0x76`, `SPI`, `UART`), which catches address clashes
- other part-specific fields stay only if a review would use them (an MCU's flash size when firmware is tight); supplier marketing fields go

**Grade** (`Consumer`, `Industrial`, `Automotive`): added to every part only when this project needs it (`"grade": true` below; the setup skill turns it on when the summary says the board is automotive).

### Values
- Passives are written in one form, `10kΩ`, `4.7kΩ`, `100nF`, `4.7uH`: no tolerance or voltage in the Value. Existing Values are reformatted when the meaning is identical (`120Ω ±1%` becomes `120Ω`, `4k7` becomes `4.7kΩ`); anything that can't be read is left alone and reported.
- LEDs: `MPN (Colour)`, e.g. `KT-0603R (Red)`.
- Connectors keep your label. Everything else keeps its Value; an empty Value gets the MPN.

### Descriptions
Passives, discretes and regulators get a generated description that sorts and reads cleanly in the BOM: `RES 10kΩ ±1% 100mW 0603`, `CAP 100nF 50V X7R ±10% 0603`, `ZENER 3.3V 500mW SOD-123`, `MOSFET P-channel 30V 4A SOT-23`, `REG 3.3V 150mA SOT-23-5`. Complex parts keep the description they have; an empty one, or one that's just a list of supplier parameters, gets the supplier's one-line description.

### Keeping it clean
Fields that leave a symbol are removed everywhere in the project: the placed symbols, the schematic's symbol cache, the project's own symbol library and the BOM viewer's column list in the `.kicad_pro`. Otherwise they come back as empty BOM columns, or return on "Update symbols from library". Libraries outside the project (KiCAD's stock ones, personal ones) are never edited.

The project's field name templates (Schematic Setup) add `Manufacturer`, `MPN`, `Supplier`, `SPN` and `LCSC` to every new symbol.

The review scripts read this block. Keep it in step with the text above.

```json kicad-review-fields
{
  "fields": ["Reference", "Value", "Footprint", "Datasheet", "Description", "Manufacturer", "MPN", "Supplier", "SPN", "LCSC"],
  "visible": ["Reference", "Value"],
  "grade": false,
  "grade_param": ["Application Grade"],
  "fab_field": "LCSC",
  "user_fitted": {"supplier": "Stocked at Home", "marker_field": "dnp", "marker_value": "Stocked at Home"},
  "supplier_order": ["LCSC", "Digikey"],
  "aliases": {
    "Manufacturer Part": "MPN", "MFR.Part": "MPN", "Manufacturer_Part_Number": "MPN", "Mfr. Part #": "MPN",
    "Supplier Part": "SPN", "LCSC Part": "LCSC", "LCSC Part #": "LCSC", "JLCPCB Part #": "LCSC",
    "Power(Watts)": "Power", "Wattage": "Power", "Voltage Rating": "Voltage", "Temperature Coefficient": "Dielectric",
    "Contact Current": "Current", "Operating Temperature": "Temp Range", "Color": "Colour"
  },
  "junk_fields": ["Add into BOM", "Convert to PCB", "Name", "JLCPCB Source Symbol", "First Category", "Second Category",
                  "Package", "LCSC Part Name", "JLCPCB Part Class"],
  "classes": [
    {"class": "resistor", "category": ["Resistor"], "prefix": ["R", "RN"],
     "value": {"mode": "reformat", "unit": "Ω", "param": ["Resistance"]},
     "params": {"Tolerance": ["Tolerance"], "Power": ["Power(Watts)"]},
     "description": "RES {Value} {Tolerance} {Power} {package}"},
    {"class": "capacitor_polarised", "category": ["Electrolytic", "Tantalum", "Polymer"],
     "value": {"mode": "reformat", "unit": "F", "param": ["Capacitance"]},
     "params": {"Tolerance": ["Tolerance"], "Voltage": ["Voltage Rating"],
                "Dielectric": {"keywords": {"Aluminum": "Al-elec", "Aluminium": "Al-elec", "Tantalum": "Tantalum", "Polymer": "Polymer"}},
                "ESR": ["Equivalent Series Resistance(ESR)"], "Temp Range": ["Operating Temperature"]},
     "description": "CAP {Value} {Voltage} {Dielectric} {Tolerance} {package}"},
    {"class": "capacitor", "category": ["Capacitor"], "prefix": ["C"],
     "value": {"mode": "reformat", "unit": "F", "param": ["Capacitance"]},
     "params": {"Tolerance": ["Tolerance"], "Voltage": ["Voltage Rating"], "Dielectric": ["Temperature Coefficient"]},
     "description": "CAP {Value} {Voltage} {Dielectric} {Tolerance} {package}"},
    {"class": "ferrite", "category": ["Ferrite"], "prefix": ["FB"],
     "value": {"mode": "fill", "param": ["Impedance @ Frequency"]},
     "params": {"Current": ["Current Rating"], "DCR": ["DC Resistance(DCR)"]},
     "description": "FERRITE {Value} {Current} {package}"},
    {"class": "inductor", "category": ["Inductor", "Choke"], "prefix": ["L"],
     "value": {"mode": "reformat", "unit": "H", "param": ["Inductance"]},
     "params": {"Tolerance": ["Tolerance"], "Current": ["Current Rating"], "Isat": ["Current - Saturation(Isat)"], "DCR": ["DC Resistance(DCR)"]},
     "description": "IND {Value} {Tolerance} {Current} [Isat {Isat}] {package}"},
    {"class": "crystal", "category": ["Crystal", "Oscillator", "Resonator"], "exclude": ["Display", "LCD"], "prefix": ["Y", "X"],
     "value": {"mode": "fill", "param": ["Frequency"]},
     "params": {"Tolerance": ["Normal temperature Frequency Tolerance", "Frequency Tolerance"], "Load Capacitance": ["Load Capacitance"],
                "ESR": ["Equivalent Series Resistance(ESR)"], "Temp Range": ["Operating Temperature"]},
     "description": "XTAL {Value} {Load Capacitance} {Tolerance} {package}"},
    {"class": "fuse", "category": ["Fuse"], "prefix": ["F"],
     "value": {"mode": "fill", "param": ["Hold Current", "Current Rating"]},
     "params": {"Type": {"keywords": {"PTC": "PTC", "Resettable": "PTC", "Slow": "Slow", "Fast": "Fast"}},
                "Current": ["Hold Current", "Current Rating"], "Voltage": ["Voltage - Max", "Voltage Rating"]},
     "description": "FUSE {Type} {Current} {Voltage} {package}"},
    {"class": "led", "category": ["LED", "Light Emitting"], "exclude": ["Driver", "Display", "Segment", "Matrix"], "prefix": ["LED"],
     "value": {"mode": "mpn_colour"},
     "params": {"Colour": ["Illumination Color", "Emitted Color"], "Vf": ["Voltage - Forward(Vf)"], "Current": ["Forward Current"]},
     "description": "LED {Colour} [Vf {Vf}] {package}"},
    {"class": "zener", "category": ["Zener"],
     "params": {"Type": {"const": "Zener"}, "Voltage": ["Zener Voltage(Nom)"], "Power": ["Pd - Power Dissipation"], "Tolerance": ["Tolerance"]},
     "description": "ZENER {Voltage} {Power} {package}"},
    {"class": "tvs", "category": ["TVS", "ESD"],
     "params": {"Type": {"map": {"from": ["Polarity", "type"], "values": {"Unidirectional": "Unidirectional", "Bidirectional": "Bidirectional"}}},
                "Voltage": ["Reverse Stand-Off Voltage (Vrwm)"], "Power": ["Peak Pulse Power Dissipation (Ppp)"], "Vclamp": ["Clamping Voltage"]},
     "description": "TVS {Type} {Voltage} [clamp {Vclamp}] {package}"},
    {"class": "diode", "category": ["Diode", "Rectifier"], "exclude": ["Photo", "Laser", "Bridge"], "prefix": ["D"],
     "params": {"Type": {"any": [{"keywords": {"Schottky": "Schottky", "Fast Recovery": "Fast recovery", "Switching": "Switching", "Rectifier": "Rectifier"}},
                                 {"mpn_regex": {"(SS|SK|MBR|B5|BAT|RB|1N58|PMEG|STPS|SB)": "Schottky", "(1N4148|1N914|BAS|LL4148|MMBD)": "Switching",
                                                "(ES|US|RS|FR)\\d": "Fast recovery", "(1N40|S1[A-M]|M[1-7]\\b)": "Rectifier"}}]},
                "Voltage": ["Voltage - DC Reverse (Vr) (Max)"], "Current": ["Current - Rectified"], "Vf": ["Voltage - Forward(Vf@If)"]},
     "description": "DIODE {Type} {Voltage} {Current} {package}"},
    {"class": "mosfet", "category": ["MOSFET", "FET"], "exclude": ["Driver"],
     "params": {"Type": {"map": {"from": ["Type", "Number", "type"], "values": {"N-Channel": "N-channel", "P-Channel": "P-channel"}}},
                "Voltage": ["Drain to Source Voltage"], "Current": ["Current - Continuous Drain(Id)"],
                "Rds(on)": ["RDS(on)"], "Vgs(th)": ["Gate Threshold Voltage (Vgs(th))"]},
     "description": "MOSFET {Type} {Voltage} {Current} {package}"},
    {"class": "bjt", "category": ["Bipolar", "BJT"],
     "params": {"Type": {"map": {"from": ["type", "Type", "Number"], "values": {"NPN": "NPN", "PNP": "PNP"}}},
                "Voltage": ["Collector - Emitter Voltage VCEO"], "Current": ["Current - Collector(Ic)"]},
     "description": "BJT {Type} {Voltage} {Current} {package}"},
    {"class": "transistor", "prefix": ["Q"],
     "params": {"Type": [], "Voltage": [], "Current": []},
     "description": "supplier"},
    {"class": "relay", "category": ["Relay"], "prefix": ["K", "RL", "RLY"],
     "params": {"Coil": {"join": ["Coil Voltage", "Coil Resistance"]}, "Circuit": {"map": {"from": ["Contact Form"], "values": {"DPDT": "DPDT", "2C": "DPDT", "SPDT": "SPDT", "1C": "SPDT", "1A": "SPST-NO", "1B": "SPST-NC"}}},
                "Voltage": ["Switching Voltage(Max)"], "Current": ["Switching Current(Max)"]},
     "description": "RELAY {Circuit} [coil {Coil}] {Current} {package}"},
    {"class": "switch", "category": ["Switch"], "exclude": ["Load Switch", "Analog Switch", "Multiplexer", "USB Switch", "Switch IC", "Switching"],
     "prefix": ["SW", "S"],
     "params": {"Circuit": {"map": {"from": ["Circuit"], "values": {"DPDT": "DPDT", "SPDT": "SPDT", "Normally Open": "SPST-NO", "Normally Closed": "SPST-NC", "SPST": "SPST"}}},
                "Voltage": ["Voltage Rating"], "Current": ["Contact Current"]},
     "description": "SWITCH {Circuit} {Current} {Voltage} {package}"},
    {"class": "connector", "category": ["Connector", "Header", "Terminal", "Socket"], "prefix": ["J", "P", "CN", "CON"],
     "value": {"mode": "label"},
     "params": {"Pins": ["Number of Contacts", "Number of Pins", "Number of Positions"], "Mating MPN": []},
     "optional": ["Mating MPN"],
     "description": "supplier"},
    {"class": "regulator", "category": ["Voltage Regulator", "DC-DC", "Low Drop", "LDO", "Buck", "Boost"], "normalised": false,
     "params": {"Supply": ["Input Voltage", "Voltage - Input", "Operating Voltage"], "Voltage": ["Output Voltage"],
                "Current": ["Output Current"], "Temp Range": ["Operating Temperature"]},
     "description": "REG {Voltage} {Current} {package}"},
    {"class": "complex", "default": true, "normalised": false,
     "params": {"Supply": ["Operating Voltage", "Supply Voltage", "Voltage - Supply", "Operating Voltage Range"],
                "Temp Range": ["Operating Temperature"], "Interface": []},
     "optional": ["Interface"],
     "description": "supplier"}
  ]
}
```

## Suppliers
- Look-up order: LCSC, then Digikey.
- `Stocked at Home`: look up specs by MPN, skip stock and price. Add a hidden field named exactly `dnp` (value `Stocked at Home`) so Fabrication Toolkit leaves the part out of the JLCPCB placement file and BOM; it gets fitted by hand.

## Fabrication
- JLCPCB, using the Fabrication Toolkit plugin. It reads `LCSC` (then falls back to `MPN`) and skips any part that has a `dnp` field.
- Parts are imported with the JLCPCB importer plugin (`jlcpcb_importer.json`): KiCAD's own symbols and footprints first, project library otherwise.

## Drafting conventions
- None defined yet.

## Report
- LaTeX: `\documentclass{pascoe}` plus `\usepackage{pascoe-review}`, both from `tools/texmf` (to use your own style, see the README: change these names and the title block below). Build with `latexmk <file>.tex` inside `docs/latex/`, one file at a time: the `latexmkrc` there selects XeLaTeX, keeps aux files in `.build/`, points TeX at `tools/texmf`, and writes the PDF to the folder the source names in a `% pdf-dir:` comment near its top (relative to `docs/`; none means `docs/`). Every review report carries `% pdf-dir: PCB/reviews`.
- Title block: `\project{{{PROJECT_NAME}}}`, `\doctype{Schematic review}`, `\docnumber{{{PROJECT_CODE}}-REV-NNN}` (one number per review), `\revision{A}`, `\docstatus{released}`, `\author{Claude for {{AUTHOR}}}`.
- Naming: `docs/latex/YYYY-MM-DD_schematic-review-NNN.tex`, NNN being the review number (the `\docnumber`'s last three digits); the PDF builds to `docs/PCB/reviews/`. Layout reviews share the numbering: `\doctype{Layout review}`, named `YYYY-MM-DD_layout-review-NNN.tex`.
