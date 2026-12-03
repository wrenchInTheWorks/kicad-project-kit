"""Shared helpers: find the project, its sheet files, its library tables and the CLAUDE.md field rules."""
import glob, json, os, re
from sexpr import spans

def find_claude_md(start):
    """CLAUDE.md lives in the project root, which can be above the KiCAD folder (e.g. repo/Board PCB/)."""
    d = os.path.abspath(start)
    while True:
        if os.path.exists(os.path.join(d, 'CLAUDE.md')):
            return os.path.join(d, 'CLAUDE.md')
        if os.path.exists(os.path.join(d, '.git')) or os.path.dirname(d) == d:
            raise SystemExit(f'no CLAUDE.md in {start} or the folders above it (up to the git root); pass --config')
        d = os.path.dirname(d)


def load_rules(claude_md):
    t = open(claude_md, encoding='utf-8').read()
    m = re.search(r'```json kicad-review-fields\s*\n(.*?)```', t, re.S)
    if not m:
        raise SystemExit(f'{claude_md}: no ```json kicad-review-fields block')
    return json.loads(m.group(1))

def project_file(proj_dir):
    pros = glob.glob(os.path.join(proj_dir, '*.kicad_pro'))
    if len(pros) != 1:
        raise SystemExit(f'{proj_dir}: expected one .kicad_pro, found {len(pros)}')
    return pros[0]

def sheet_files(proj_dir):
    """Root sheet first, then every sheet it references (recursively), each once."""
    root = os.path.splitext(project_file(proj_dir))[0] + '.kicad_sch'
    out, todo = [], [root]
    while todo:
        f = todo.pop(0)
        if f in out or not os.path.exists(f):
            continue
        out.append(f)
        t = open(f, encoding='utf-8').read()
        for s, e, d, h in spans(t):
            if d == 1 and h == 'sheet':
                m = re.search(r'\(property "Sheetfile" "([^"]+)"', t[s:e])
                if m:
                    todo.append(os.path.join(os.path.dirname(f), m.group(1)))
    return out

def lib_table(proj_dir, kind):
    """{nickname: uri} from the project's fp-lib-table or sym-lib-table."""
    p = os.path.join(proj_dir, f'{kind}-lib-table')
    if not os.path.exists(p):
        return {}
    t = open(p, encoding='utf-8').read()
    return dict(re.findall(r'\(lib \(name "([^"]+)"\)\(type "[^"]*"\)\(uri "([^"]+)"\)', t))

def project_symbol_libs(proj_dir):
    """{nickname: path} for symbol libraries stored inside the project."""
    out = {}
    for nick, uri in lib_table(proj_dir, 'sym').items():
        if '${KIPRJMOD}' in uri:
            out[nick] = uri.replace('${KIPRJMOD}', proj_dir)
    return out
