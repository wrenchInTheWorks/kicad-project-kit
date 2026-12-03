"""Stage 1 of kicad-schematic-review: normalise symbol fields to the CLAUDE.md rules.

Usage:
  python3 fields.py --project DIR --lookups lookups.json --log fields-log.json
                    [--config DIR/CLAUDE.md] [--remove NAME ...] [--keep NAME ...] [--set REF:Field=Value ...]
                    [--global] [--orphan-lib NICK ... --global-libs FILE] [--write]

Without --write nothing is changed: the plan is printed and logged (a dry run).

Per placed symbol:
  * the part type is chosen from the LCSC category (fallback: the reference letter); see fieldrules.py
  * the standard fields plus that type's fields, in order, filled from supplier data where it was looked up
  * aliases merged into their standard field (e.g. "Manufacturer Part" -> MPN), junk fields removed
  * Value: passives reformatted when the meaning is identical, LEDs 'MPN (Colour)', empty Values filled
  * Description generated from the fields for passives and discretes
  * user-fitted parts get the marker field (dnp)
  * unknown extra fields: removed on normalised types, kept on complex parts and listed as "undecided"
    for Claude to judge, then re-run with --remove / --keep; empty type fields are listed for --set
  * a part whose supplier data disagrees with the schematic is left untouched and reported
--global also strips every removed field name from the schematic's symbol cache (for symbols from the
project's own libraries and from --orphan-lib libraries that exist nowhere) and from the project's own
symbol library files, so "Update symbols from library" can't bring them back.
Scope: it only ever edits files inside the project folder. Library files outside it (KiCAD's stock
libraries, the user's personal ones) are never opened, and their cached symbols are never touched:
--orphan-lib is refused for any library listed by global_libs.py (stock and personal libraries).
Run bom_fields.py afterwards to drop the same names from the BOM viewer's column list.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sexpr import placed_symbols, spans, esc, unesc, HDR
from kicad_project import load_rules, find_claude_md, sheet_files, project_symbol_libs
import fieldrules as fr

ap = argparse.ArgumentParser()
ap.add_argument('--project', required=True)
ap.add_argument('--lookups', required=True)
ap.add_argument('--log', required=True)
ap.add_argument('--config')
ap.add_argument('--remove', nargs='*', default=[])
ap.add_argument('--keep', nargs='*', default=[])
ap.add_argument('--set', nargs='*', default=[], help='REF:Field=Value, for values only judgement can supply')
ap.add_argument('--global', dest='glob', action='store_true')
ap.add_argument('--orphan-lib', nargs='*', default=[])
ap.add_argument('--global-libs', help='file from global_libs.py (every library KiCAD knows outside the project); required with --orphan-lib')
ap.add_argument('--write', action='store_true')
a = ap.parse_args()
proj = os.path.abspath(a.project)
if a.orphan_lib:
    # Scope guard: only clean cached symbols whose library exists nowhere. Anything KiCAD knows globally
    # (the stock libraries and the user's own) is outside the project's scope: refuse it.
    if not a.global_libs or not os.path.exists(a.global_libs):
        raise SystemExit('--orphan-lib needs --global-libs (run global_libs.py on the Mac first)')
    known = {l.strip() for l in open(a.global_libs, encoding='utf-8') if l.strip()}
    if len(known) < 20:
        raise SystemExit(f'{a.global_libs} lists only {len(known)} libraries; the stock ones look missing, so refusing')
    bad = [n for n in a.orphan_lib if n in known]
    if bad:
        raise SystemExit(f'refusing --orphan-lib {bad}: KiCAD knows these libraries globally, so they are outside this project')
R = load_rules(a.config or find_claude_md(proj))
LK = json.load(open(a.lookups, encoding='utf-8'))
VISIBLE, ALIAS, JUNK, UF = set(R['visible']), R.get('aliases', {}), set(R.get('junk_fields', [])), R.get('user_fitted', {})
SETS = {}
for s in a.set:
    m = re.fullmatch(r'([^:]+):([^=]+)=(.*)', s)
    if not m: raise SystemExit(f'--set {s!r}: use REF:Field=Value')
    SETS.setdefault(m.group(1), {})[m.group(2)] = m.group(3)

def prefix(ref): return (re.match(r'[A-Za-z]+', ref) or [''])[0].upper()
def canon(name, allowed):
    if name in allowed: return name
    t = ALIAS.get(name)
    return t if t in allowed else None

def supplier_data(P):
    """(lcsc-style record or None, code). Looks up by LCSC/SPN number first, then by MPN (or a model name in SPN)."""
    allf = set(R['fields'])
    get = lambda std: next((P[n] for n in P if canon(n, allf) == std and P[n].strip()), '')
    home = bool(UF) and get('Supplier').strip().lower() == UF.get('supplier', '').lower()
    code = next((v for v in (get('LCSC'), get('SPN')) if re.fullmatch(r'C\d+', v or '')), None)
    if not code:
        code = next((P[n] for n in P if 'lcsc' in n.lower() and re.fullmatch(r'C\d+', P[n] or '')), None)
    if code and LK.get(code, {}).get('lcsc', {}).get('mpn'):
        return LK[code]['lcsc'], code, home, (LK[code].get('jlc') or [{}])[0]
    for q in filter(None, [get('MPN'), get('SPN') if home else '']):
        e = LK.get(q, {})
        if e.get('lcsc', {}).get('mpn'):
            return e['lcsc'], e['lcsc'].get('code'), home, (e.get('jlc') or [{}])[0]
        hits = [c for c in (e.get('jlc_search') or []) if (c.get('componentModelEn') or '').lower() == q.lower()
                and 'JLCPCB Assembly' not in (c.get('componentBrandEn') or '')]
        if hits:
            c = hits[0]
            return ({'mpn': c['componentModelEn'], 'manufacturer': c.get('componentBrandEn'), 'datasheet': c.get('dataManualUrl'),
                     'description': c.get('describe'), 'params': {}, 'package': c.get('componentSpecificationEn'), 'category': None,
                     'code': c['componentCode']}, c['componentCode'], home, c)
    return None, None, home, {}

def remove_props(t, s, e, names, depth):
    cut = []
    for ps, pe, d, h in spans(t[s:e]):
        if h == 'property' and d == depth:
            m = HDR.match(t, s + ps)
            if m and unesc(m.group(1)) in names:
                a0 = s + ps
                while a0 > s and t[a0 - 1] in ' \t': a0 -= 1
                if a0 > s and t[a0 - 1] == '\n': a0 -= 1
                cut.append((a0, s + pe, unesc(m.group(1))))
    for a0, b0, _ in sorted(cut, reverse=True):
        t = t[:a0] + t[b0:]
    return t, [n for _, _, n in cut]

log = {'symbols': {}, 'global': {}}
removed_all, kept_all = set(JUNK) | set(ALIAS), set()
for sheet in sheet_files(proj):
    t = open(sheet, encoding='utf-8').read()
    edits = []
    for s in placed_symbols(t):
        P = {n: v for _, _, n, v in s['props']}
        ref = P.get('Reference', '?')
        if ref.startswith('#') or re.search(r'\n\t\t\(in_bom no\)', t[s['start']:s['end']]):
            continue
        L, code, home, jlc = supplier_data(dict(P, **SETS.get(ref, {})))   # a part number set by --set is looked up too
        cls = fr.classify(R, ref, (L or {}).get('category'))
        wanted, optional = fr.class_fields(R, cls)
        allowed = set(wanted) | set(optional)
        e = {'sheet': os.path.relpath(sheet, proj), 'class': cls['class'], 'lookup': code, 'issues': [], 'notes': [],
             'added': {}, 'changed': {}, 'removed': {}, 'merged': {}, 'hidden': [], 'undecided': {}, 'empty': [],
             'set_by_review': dict(SETS.get(ref, {}))}
        log['symbols'].setdefault(ref, []).append(e)
        params = (L or {}).get('params') or {}
        mpn = (L or {}).get('mpn') or next((P[n] for n in P if canon(n, allowed) == 'MPN' and P[n].strip()), '')
        text = ' '.join(filter(None, [(L or {}).get('category'), (L or {}).get('description'), jlc.get('describe'), mpn]))
        # the MPN must agree with what's already there
        mpn_now = next((P[n] for n in P if canon(n, allowed) == 'MPN' and P[n].strip()), '')
        if L and mpn_now and mpn_now.strip().lower() != (L.get('mpn') or '').lower():
            e['issues'].append(f"MPN '{mpn_now}' != supplier MPN '{L.get('mpn')}'")
        # field values: merged aliases, then supplier data, then type parameters, then --set
        val = {}
        for n, v in P.items():
            c = canon(n, allowed)
            if c and n != c and v.strip() and not P.get(c, '').strip():
                val[c] = v; e['merged'][n] = c
        if L:
            val.update({k: v for k, v in {
                'Datasheet': L.get('datasheet'), 'Manufacturer': fr.clean(L.get('manufacturer')), 'MPN': L.get('mpn'),
                'Supplier': UF['supplier'] if home else 'LCSC', 'SPN': '' if home else code, 'LCSC': code}.items() if v is not None})
            for f, spec in cls.get('params', {}).items():
                v = fr.param(spec, params, text, mpn)
                if v: val[f] = v
            if R.get('grade'):
                g = fr.grade(params, R)
                if g: val['Grade'] = g
            ds_now = P.get('Datasheet', '').strip()
            if re.match(r'https?://', ds_now) and re.search(r'\.pdf(\?|#|$)', ds_now, re.I) and 'szlcsc.com' not in ds_now:
                val['Datasheet'] = ds_now   # keep a datasheet PDF someone chose; replace empty, '~' and product-page links
        for f, v in SETS.get(ref, {}).items():
            if f not in allowed:
                raise SystemExit(f'--set {ref}:{f}: {f} is not a field for a {cls["class"]}')
            val[f] = v
        fields_now = {f: val.get(f, P.get(f, '')) for f in allowed | set(R['fields'])}
        newv, issue, note = fr.value_for(cls, P.get('Value', ''), params, mpn or P.get('MPN', ''), fields_now)
        if issue: e['issues'].append(issue)
        if note: e['notes'].append(note)
        if e['issues']:
            e['skipped'] = 'supplier data disagrees with the schematic; left unchanged'
            continue
        if newv: val['Value'] = newv; fields_now['Value'] = newv
        sup_desc = fr.clean_desc((L or {}).get('description') or jlc.get('describe'), (L or {}).get('category'))
        desc = fr.describe(cls, fields_now, fr.clean_package((L or {}).get('package')), sup_desc)
        now_desc = (val.get('Description') or P.get('Description') or '').strip()
        if cls.get('description', 'supplier') == 'supplier' and now_desc and not fr.is_param_dump(now_desc):
            desc = fr.tidy_desc(now_desc)   # complex parts keep a description someone wrote; only empty ones and parameter dumps are replaced
            if desc == now_desc: desc = None
        if desc and (L or cls.get('description', 'supplier') != 'supplier' or desc != now_desc): val['Description'] = desc
        if 'Description' in SETS.get(ref, {}): val['Description'] = SETS[ref]['Description']
        if not L:
            e['notes'].append('nothing to look up; structure normalised only')
            cand = [c for c in (LK.get(P.get('Value', '').strip(), {}).get('jlc_search') or [])
                    if (c.get('componentModelEn') or '').lower() == P.get('Value', '').strip().lower()]
            if cand:
                e['notes'].append(f"no MPN, but the Value matches LCSC {cand[0]['componentCode']} ({cand[0].get('componentBrandEn')}); "
                                  f"if that's the part, re-run with --set {ref}:LCSC={cand[0]['componentCode']}")
        # rebuild the property list
        blocks = {n: t[ps:pe] for ps, pe, n, _ in s['props']}
        tmpl = blocks.get('Datasheet') or blocks.get('Footprint')
        out = []
        for f in wanted + [o for o in optional if (val.get(o) or P.get(o, '')).strip()]:
            new = P.get(f) if f in ('Reference', 'Footprint') else val.get(f, P.get(f))
            if f in blocks:
                b = blocks[f]
                if new is not None and new != P[f]:
                    b = HDR.sub(lambda m: f'(property "{m.group(1)}" "{esc(new)}"', b, count=1)
                    e['changed'][f] = [P[f], new]
            else:
                b = HDR.sub(lambda m: f'(property "{esc(f)}" "{esc(new or "")}"', tmpl, count=1)
                e['added'][f] = new or ''
            if f in cls.get('params', {}) and not (new or '').strip(): e['empty'].append(f)
            out.append((f, b))
        marker = UF.get('marker_field')
        extras = []
        for _, _, n, _ in s['props']:
            if n in wanted or (n in optional and any(n == x for x, _ in out)): continue
            if n == marker or n in a.keep: extras.append((n, blocks[n])); continue
            if canon(n, allowed) or n in JUNK or n in a.remove or cls.get('normalised', True):
                e['removed'][n] = P[n]; continue
            e['undecided'][n] = P[n]; extras.append((n, blocks[n]))
        if home and marker and marker not in P:
            mb = HDR.sub(lambda m: f'(property "{esc(marker)}" "{esc(UF.get("marker_value", "yes"))}"', tmpl, count=1)
            extras.append((marker, mb)); e['added'][marker] = UF.get('marker_value', 'yes')
        final = []
        for n, b in out + extras:
            if n not in VISIBLE and '(hide yes)' not in b:
                b = re.sub(r'(\n(\t+)\(at [^)]*\))', r'\1\n\2(hide yes)', b, count=1); e['hidden'].append(n)
            final.append(b)
        removed_all |= set(e['removed'])
        kept_all |= {n for n, _ in out + extras}
        ps0, pe1 = s['props'][0][0], s['props'][-1][1]
        assert all(t[x[1]:y[0]].strip() == '' for x, y in zip(s['props'], s['props'][1:])), f'{ref}: properties not contiguous'
        edits.append((ps0, pe1, '\n\t\t'.join(final)))
    for x, y, new in sorted(edits, reverse=True):
        t = t[:x] + new + t[y:]
    if a.glob:   # symbol cache: only symbols from the project's own libraries or from libraries that exist nowhere
        libs = set(project_symbol_libs(proj)) | set(a.orphan_lib)
        names = (removed_all | set(a.remove)) - kept_all - set(a.keep)
        for ls, le, d, h in sorted([x for x in spans(t) if x[2] == 2 and x[3] == 'symbol'], reverse=True):
            nick = (re.match(r'\(symbol "([^":]+):', t[ls:le]) or [None, None])[1]
            if nick in libs:
                t, gone = remove_props(t, ls, le, names, 1)
                if gone: log['global'].setdefault(os.path.relpath(sheet, proj) + ' cache', {}).setdefault(nick, []).extend(gone)
    if a.write:
        open(sheet, 'w', encoding='utf-8').write(t)
if a.glob:   # the project's own symbol library files
    names = (removed_all | set(a.remove)) - kept_all - set(a.keep)
    for nick, path in project_symbol_libs(proj).items():
        if not os.path.exists(path): continue
        t = open(path, encoding='utf-8').read()
        for ls, le, d, h in sorted([x for x in spans(t) if x[2] == 1 and x[3] == 'symbol'], reverse=True):
            t, gone = remove_props(t, ls, le, names, 1)
            if gone: log['global'].setdefault(os.path.relpath(path, proj), []).extend(gone)
        if a.write: open(path, 'w', encoding='utf-8').write(t)
log['removed_names'] = sorted((removed_all | set(a.remove)) - kept_all - set(a.keep))
json.dump(log, open(a.log, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
order = lambda r: (prefix(r), int((re.search(r'\d+', r) or [0])[0]))
for ref in sorted(log['symbols'], key=order):
    e = log['symbols'][ref][0]
    flags = ' '.join(filter(None, [f"undecided={list(e['undecided'])}" if e['undecided'] else '', f"empty={e['empty']}" if e['empty'] else '',
                                   e.get('skipped', ''), '; '.join(e['issues'] + e['notes'])]))
    print(f"{ref:6} {e['class']:19} lookup={e['lookup'] or '-':9} +{len(e['added'])} ~{len(e['changed'])} -{len(e['removed'])} {flags}")
if a.glob:
    for k, v in log['global'].items():
        n = sum(len(x) for x in v.values()) if isinstance(v, dict) else len(v)
        print(f'global: {k}: {n} field(s) removed')
print('WRITTEN' if a.write else 'dry run: nothing written (add --write)')
