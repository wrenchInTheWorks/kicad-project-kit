"""Drop removed fields from the BOM viewer's column list in the .kicad_pro.

Usage: python3 bom_fields.py --project DIR [--config DIR/CLAUDE.md] [--write]

KiCAD remembers every field it has ever seen in schematic.bom_settings.fields_ordered (and in each
saved BOM preset), so fields deleted from every symbol still show up as empty columns. This keeps:
KiCAD's own ${...} columns, the CLAUDE.md fields and extra fields, and any field still present on a
placed symbol, in their current order. Run it with KiCAD closed: KiCAD rewrites the file on save.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import placed_symbols
from kicad_project import load_rules, find_claude_md, sheet_files, project_file

ap = argparse.ArgumentParser()
ap.add_argument('--project', required=True)
ap.add_argument('--config')
ap.add_argument('--write', action='store_true')
a = ap.parse_args()
proj = os.path.abspath(a.project)
R = load_rules(a.config or find_claude_md(proj))
keep = set(R['fields']) | {f for c in R.get('classes', []) for f in c.get('params', {})} | {'Grade'}   # a hidden kit column; filled only when CLAUDE.md turns grade on
for sheet in sheet_files(proj):
    t = open(sheet, encoding='utf-8').read()
    for s in placed_symbols(t):
        keep |= {n for _, _, n, _ in s['props']}
pf = project_file(proj)
d = json.load(open(pf, encoding='utf-8'))
sch = d.get('schematic', {})
lists = [('bom_settings', sch.get('bom_settings', {}))] + [(f"preset '{p.get('name')}'", p) for p in sch.get('bom_presets', [])]
for label, obj in lists:
    fo = obj.get('fields_ordered', [])
    drop = [f['name'] for f in fo if not f['name'].startswith('${') and f['name'] not in keep]
    obj['fields_ordered'] = [f for f in fo if f['name'] not in drop]
    print(f'{label}: {len(fo)} columns, dropping {len(drop)}: {drop}')
if a.write:
    open(pf, 'w', encoding='utf-8').write(json.dumps(d, indent=2, ensure_ascii=False) + '\n')
    print('WRITTEN')
else:
    print('dry run: nothing written (add --write)')
