#!/usr/bin/env python3
"""Project setup for kicad-project-kit (the kicad-project-setup skill).

Every command prints its plan and changes nothing unless --write is given.

  inspect  --root DIR
      What's there: KiCAD projects, kit state, project library, placeholders left, git, lock files.
  new      --root DIR --name NAME --code CODE --author AUTHOR [--lib LIB]
      Finish a project KiCAD made from the kit template: move the KiCAD project into PCB/, rename the
      generic 'project' library to LIB, fix the .kicad_pro, point the JLCPCB importer at LIB, fill CLAUDE.md
      and the summary's title block, and replace the kit README with the project's.
  relayout --root DIR
      Move a project onto the kit's repo layout. A KiCAD project at the top goes into PCB/ (with its library
      tables, libraries, importer settings, backups and exports named after it). Every LaTeX source (the
      summary, review reports, their figures and parts.json) goes into docs/latex/; review PDFs go into
      docs/PCB/reviews/, and moved reviews get a '% pdf-dir: PCB/reviews' line so they build back there.
      Lists the lines in CLAUDE.md and README.md that still name old paths. Run adopt afterwards for the
      kit's docs/latex/latexmkrc.
  adopt    --root DIR --kit KIT --name NAME --code CODE --author AUTHOR [--kicad-dir REL] [--lib LIB]
           [--replace-claude-md]
      Bring an existing KiCAD project onto the kit, or update an older kit project's tools: copy the kit's
      tools, skills and LaTeX settings from the kit checkout KIT, merge .gitignore and the .kicad_pro (field
      name templates, BOM columns), make a project library if there's none in the kit layout, write CLAUDE.md.
  summary  --root DIR --values FILE [--template FILE]
      Fill docs/latex/project-summary.tex from plain text: paragraphs, '- ' bullets, **bold**, `code`.
      LaTeX special characters are escaped. Also fills the README's purpose line.
  config   --root DIR --grade on|off
      Turn the Grade field on or off in CLAUDE.md's rules block.
  kit-lint --root KIT
      Checks the kit itself before it's committed or used as a KiCAD template.
"""
import argparse, filecmp, json, os, re, shutil, struct, subprocess

PH = re.compile(r'\{\{([A-Z_]+)\}\}')
GENERIC_LIB = 'project'
# The kit's repo layout: one repo per project, a folder per aspect at the top. KiCAD opens a project made
# from a template at the top of its folder, so the template keeps its KiCAD files there and setup moves them.
PCB_DIR = 'PCB'
LATEX = 'docs/latex'                  # every LaTeX source, with the latexmkrc that routes each PDF
SUMMARY = LATEX + '/project-summary.tex'   # its PDF goes to docs/
REVIEWS = 'docs/PCB/reviews'          # review PDFs; their sources say '% pdf-dir: PCB/reviews'
REVIEW_PDF_DIR = 'PCB/reviews'        # the same, relative to docs/
OLD_REVIEWS = 'docs/reviews'          # kit v0.2: reviews and their sources together
OLD_REVIEW_SRC = REVIEWS + '/latex'   # kit v0.3: review sources beside their PDFs
OLD_SUMMARY = 'docs/project-summary.tex'
OLD_LATEXMKRC = ('docs/latexmkrc', OLD_REVIEWS + '/latexmkrc', OLD_REVIEW_SRC + '/latexmkrc')
KICAD_SIDE = {'fp-lib-table', 'sym-lib-table', 'jlcpcb_importer.json', 'libraries', 'fp-info-cache', 'production'}
KICAD_EXT = ('.kicad_pro', '.kicad_sch', '.kicad_pcb', '.kicad_prl', '.kicad_dru', '.kicad_wks')
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WALK_SKIP = {'.git', '.review-work', '.build', 'tools', 'skills', 'dist', 'node_modules', '__pycache__', 'meta', '.claude'}
LIBTAB = re.compile(r'\(lib\s*\(name\s+"([^"]+)"\)\s*\(type\s+"([^"]+)"\)\s*\(uri\s+"([^"]+)"\)')
TITLE_KEYS = ('PROJECT_NAME', 'PROJECT_CODE', 'AUTHOR')


class Plan:
    def __init__(self, write):
        self.write, self.steps = write, []

    def add(self, what, detail=''):
        self.steps.append((what, detail))

    def show(self):
        for w, d in self.steps:
            print(f'  {w:10} {d}')
        print('WRITTEN' if self.write else 'dry run: nothing written (add --write)')


def read(p):
    return open(p, encoding='utf-8').read()


def write_text(plan, p, text, what='write'):
    old = read(p) if os.path.exists(p) else None
    if old == text:
        return
    plan.add(what if old is not None else 'create', p)
    if plan.write:
        os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)


def sanitize_lib(name):
    """The JLCPCB importer's library-name rule (helpers.sanitize_lib_name), without leading/trailing '_'."""
    return re.sub(r'[^A-Za-z0-9._-]+', '_', name.strip()).strip('_') or 'Misc'


def tex_escape(s):
    rep = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_',
           '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}'}
    return ''.join(rep.get(c, c) for c in s)


def text_to_tex(s):
    """Plain text to LaTeX: blank-line paragraphs, '- ' bullet lists, **bold**, `code`."""
    def smart(x):
        # straight quotes come out as closing quotes in TeX: make them typographic
        x = re.sub(r'(^|[\s(\[{\u2013\u2014-])"', '\\1\u201c', x).replace('"', '\u201d')
        return re.sub(r"(^|[\s(\[{])'", '\\1\u2018', x).replace("'", '\u2019')

    def inline(x):
        out = ''
        for part in re.split(r'(`[^`]+`)', x):
            if len(part) > 1 and part[0] == part[-1] == '`':
                out += r'\code{' + tex_escape(part[1:-1]) + '}'
            else:
                out += re.sub(r'\*\*(.+?)\*\*', r'\\textbf{\1}', tex_escape(smart(part)))
        return out
    blocks, para, items = [], [], []

    def flush():
        if para:
            blocks.append(inline(' '.join(para)))
            para.clear()
        if items:
            blocks.append('\\begin{itemize}\n' + '\n'.join('  \\item ' + inline(i) for i in items) + '\n\\end{itemize}')
            items.clear()
    for line in str(s).strip().split('\n'):
        m = re.match(r'\s*[-*]\s+(.*)', line)
        if not line.strip():
            flush()
        elif m:
            if para:
                flush()
            items.append(m.group(1).strip())
        elif items and line.startswith((' ', '\t')):
            items[-1] += ' ' + line.strip()
        else:
            if items:
                flush()
            para.append(line.strip())
    flush()
    return '\n\n'.join(blocks)


def fill(text, values, tex_lines=False):
    """Replace {{KEY}}. With tex_lines, values on lines holding LaTeX commands (a Markdown file's title-block
    example, say) are LaTeX-escaped."""
    def sub_line(line):
        esc = tex_lines and '\\' in line
        return PH.sub(lambda m: (tex_escape(values[m.group(1)]) if esc else values[m.group(1)])
                      if m.group(1) in values else m.group(0), line)
    return '\n'.join(sub_line(l) for l in text.split('\n'))


def kicad_projects(root):
    found = []
    for d, dirs, files in os.walk(root):
        rel = os.path.relpath(d, root)
        dirs[:] = [x for x in dirs if x not in WALK_SKIP and not x.endswith('-backups') and not x.startswith('.')]
        if rel != '.' and rel.count(os.sep) >= 2:
            dirs[:] = []
        found += [os.path.normpath(os.path.join(rel, f)) for f in files if f.endswith('.kicad_pro')]
    return sorted(found)


def lib_entries(path):
    return LIBTAB.findall(read(path)) if os.path.exists(path) else []


def kit_layout_lib(kdir):
    """Nickname of a project footprint library in the kit layout (libraries/X/X.pretty), or None."""
    for name, _, uri in lib_entries(os.path.join(kdir, 'fp-lib-table')):
        if uri == f'${{KIPRJMOD}}/libraries/{name}/{name}.pretty':
            return name
    return None


def lock_files(d):
    return sorted(f for f in os.listdir(d) if f.startswith('~') and f.endswith('.lck')) if os.path.isdir(d) else []


def kicad_side(root, stem):
    """Top-level entries that belong with the KiCAD project: its files, library tables, libraries, importer
    settings, backups, autosaves and exports named after it (STEP, zip...)."""
    return [f for f in sorted(os.listdir(root))
            if f in KICAD_SIDE or f.endswith(KICAD_EXT) or f.startswith(stem + '.') or f == stem + '-backups'
            or f.startswith('_autosave-')]


def move(plan, root, src, dst):
    """A plain rename: git pairs the delete and add into a rename when the move is committed."""
    s, d = os.path.join(root, src), os.path.join(root, dst)
    if os.path.exists(d):
        raise SystemExit(f'{dst} already exists; sort that out first')
    plan.add('move', f'{src} -> {dst}')
    if plan.write:
        os.makedirs(os.path.dirname(d), exist_ok=True)
        os.rename(s, d)


def move_kicad(plan, root, stem):
    if lock_files(root):
        raise SystemExit(f'KiCAD lock files {lock_files(root)}: close KiCAD first')
    for f in kicad_side(root, stem):
        move(plan, root, f, os.path.join(PCB_DIR, f))


def remove(plan, root, rel, why):
    plan.add('remove', f'{rel} ({why})')
    if plan.write:
        p = os.path.join(root, rel)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)


def mark_pdf_dir(plan, root, rel, pdf_dir):
    """Give a moved source a '% pdf-dir:' line, after its opening comments, so it builds back to its folder."""
    plan.add('mark', f'{rel}: % pdf-dir: {pdf_dir}')
    if not plan.write:
        return
    p = os.path.join(root, rel)
    lines = read(p).split('\n')
    if any(re.match(r'%\s*pdf-dir:', l) for l in lines[:30]):
        return
    i = 0
    while i < len(lines) and lines[i].startswith('%'):
        i += 1
    lines.insert(i, f'% pdf-dir: {pdf_dir}')
    open(p, 'w', encoding='utf-8').write('\n'.join(lines))


def move_docs(plan, root):
    """Older document layouts -> every LaTeX source in docs/latex/; review PDFs in docs/PCB/reviews/, the
    summary's PDF in docs/. Old latexmkrc files and .build/ aux folders go: adopt brings the new latexmkrc,
    and the next build makes .build/ again."""
    if os.path.exists(os.path.join(root, OLD_SUMMARY)):
        if os.path.exists(os.path.join(root, SUMMARY)):
            raise SystemExit(f'both {OLD_SUMMARY} and {SUMMARY} exist; keep one')
        move(plan, root, OLD_SUMMARY, SUMMARY)
    for rel in OLD_LATEXMKRC[:1] + ('docs/.build',):
        if os.path.exists(os.path.join(root, rel)):
            remove(plan, root, rel, 'replaced by docs/latex/' if rel.endswith('latexmkrc') else 'aux files, rebuilt')
    for src in (OLD_REVIEWS, OLD_REVIEW_SRC):
        d = os.path.join(root, src)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            rel = os.path.join(src, f)
            if f == '.DS_Store':
                continue
            if rel in OLD_LATEXMKRC or f == '.build':
                remove(plan, root, rel, 'replaced by docs/latex/' if f == 'latexmkrc' else 'aux files, rebuilt')
            elif f == '.gitkeep':
                if os.path.exists(os.path.join(root, REVIEWS, f)) or src == OLD_REVIEW_SRC:
                    remove(plan, root, rel, 'not needed')
                else:
                    move(plan, root, rel, os.path.join(REVIEWS, f))
            elif f.lower().endswith('.pdf'):
                if src != REVIEWS:
                    move(plan, root, rel, os.path.join(REVIEWS, f))
            else:
                move(plan, root, rel, os.path.join(LATEX, f))
                if f.endswith('.tex'):
                    mark_pdf_dir(plan, root, os.path.join(LATEX if plan.write else src, f), REVIEW_PDF_DIR)
        plan.add('remove', f'{src}/ (empty)')
        if plan.write:
            if os.path.exists(os.path.join(d, '.DS_Store')):
                os.remove(os.path.join(d, '.DS_Store'))
            os.rmdir(d)


def stale_paths(plan, root, stem):
    """Lines in CLAUDE.md and README.md that still name a path from before the move."""
    pats = [(re.compile(r'(?<![\w/-])docs/PCB/reviews/latex\b'), f'{LATEX}/'),
            (re.compile(r'(?<![\w/-])docs/reviews\b'), f'{REVIEWS}/ for PDFs, {LATEX}/ for sources'),
            (re.compile(r'(?<![\w/-])docs/project-summary\.tex'), SUMMARY),
            (re.compile(r'inside `docs/`'), f'{LATEX}/'),
            (re.compile(r'(?<![\w/-])' + re.escape(stem) + r'\.kicad_(pro|sch|pcb)'), f'{PCB_DIR}/{stem}.kicad_*'),
            (re.compile(r'(?<![\w/{}$-])libraries/[\w.-]+/'), f'{PCB_DIR}/libraries/'),
            (re.compile(r'(?<![\w/-])jlcpcb_importer\.json'), f'{PCB_DIR}/jlcpcb_importer.json')]
    for f in ('CLAUDE.md', 'README.md'):
        p = os.path.join(root, f)
        if not os.path.exists(p):
            continue
        for i, line in enumerate(read(p).split('\n'), 1):
            if f'`{PCB_DIR}/`' in line:      # a line describing the PCB/ folder itself
                continue
            for rx, new in pats:
                if rx.search(line):
                    plan.add('check', f'{f}:{i} names an old path (now {new}): {line.strip()[:100]}')
                    break


def git(root, *args):
    try:
        return subprocess.run(['git', '-C', root, *args], capture_output=True, text=True, timeout=20)
    except Exception:
        return None


def kit_version(root):
    p = os.path.join(root, 'kit.json')
    return json.load(open(p, encoding='utf-8')).get('version', '?') if os.path.exists(p) else None


def load_json(p):
    return json.load(open(p, encoding='utf-8'))


def dump_json(d):
    return json.dumps(d, indent=2, ensure_ascii=False) + '\n'


def png_size(p):
    with open(p, 'rb') as f:
        h = f.read(24)
    return struct.unpack('>II', h[16:24]) if h[:8] == b'\x89PNG\r\n\x1a\n' else None


# ------------------------------------------------------------------ inspect
def cmd_inspect(a):
    root = os.path.abspath(a.root)
    pros = kicad_projects(root)
    info = {'root': root, 'kicad_projects': pros, 'kit_version': kit_version(root)}
    if len(pros) == 1:
        kdir = os.path.join(root, os.path.dirname(pros[0]))
        stem = os.path.splitext(os.path.basename(pros[0]))[0]
        imp = os.path.join(kdir, 'jlcpcb_importer.json')
        info.update({
            'kicad_dir': os.path.dirname(pros[0]) or '.',
            'kicad_stem': stem,
            'libraries': {'fp': lib_entries(os.path.join(kdir, 'fp-lib-table')),
                          'sym': lib_entries(os.path.join(kdir, 'sym-lib-table'))},
            'kit_layout_lib': kit_layout_lib(kdir),
            'generic_lib_present': os.path.isdir(os.path.join(kdir, 'libraries', GENERIC_LIB)),
            'default_lib': sanitize_lib(stem),
            'lock_files': sorted(f for f in os.listdir(kdir) if f.startswith('~') and f.endswith('.lck')),
            'jlcpcb_importer_lib_prefix': load_json(imp).get('general', {}).get('lib_prefix') if os.path.exists(imp) else None,
        })
    left = {}
    for f in ['CLAUDE.md', 'README.md', SUMMARY]:
        p = os.path.join(root, f)
        if os.path.exists(p):
            left[f] = sorted(set(PH.findall(read(p))))
    info['files'] = {f: os.path.exists(os.path.join(root, f)) for f in
                     ['CLAUDE.md', 'README.md', SUMMARY, '.gitignore', 'kit.json',
                      'tools/texmf', 'skills/kicad-schematic-review', 'skills/kicad-project-setup', '.claude/skills']}
    info['placeholders_left'] = left
    old_docs = [x for x in (OLD_REVIEWS, OLD_REVIEW_SRC, OLD_SUMMARY, OLD_LATEXMKRC[0]) if os.path.exists(os.path.join(root, x))]
    old_layout = (len(pros) == 1 and os.path.dirname(pros[0]) == '') or bool(old_docs)
    info['layout'] = {'kicad_dir_is_pcb': info.get('kicad_dir') == PCB_DIR, 'old_docs_paths': old_docs}
    rp = os.path.join(root, 'README.md')
    info['readme_is_kit_readme'] = os.path.exists(rp) and read(rp).startswith('# kicad-project-kit')
    sp = os.path.join(root, SUMMARY)
    info['summary_uses_kit_class'] = os.path.exists(sp) and '\\documentclass{pascoe}' in read(sp)
    g = git(root, 'rev-parse', '--show-toplevel')
    info['git'] = None
    if g and g.returncode == 0:
        top = g.stdout.strip()
        head = git(root, 'rev-parse', '--short', 'HEAD')
        st = git(root, 'status', '--porcelain')
        rem = git(root, 'remote', '-v')
        info['git'] = {'toplevel': top, 'root_is_toplevel': os.path.realpath(top) == os.path.realpath(root),
                       'head': head.stdout.strip() if head and head.returncode == 0 else None,
                       'dirty': bool(st and st.stdout.strip()),
                       'remote': (rem.stdout.split('\n')[0] if rem and rem.stdout.strip() else None)}
    if not pros:
        mode = 'none: no KiCAD project found'
    elif info.get('kicad_stem') == 'kicad-project-kit':
        mode = 'kit: this is the kit itself (kit-lint checks it); make projects from it in KiCAD'
    elif len(pros) > 1:
        mode = 'ask: several KiCAD projects, ask which one (--kicad-dir)'
    elif info['kit_version'] and (info.get('generic_lib_present') or any(left.values())):
        mode = 'new'
    elif info['kit_version']:
        mode = 'done: set up already (offer to rewrite the summary, or update the kit tools with adopt)'
        if old_layout:
            mode += '; on an old layout: relayout moves the KiCAD project to PCB/ and the LaTeX sources to docs/latex/'
    else:
        mode = 'adopt'
    info['mode'] = mode
    print(json.dumps(info, indent=1))


# ------------------------------------------------------------------ shared steps
def fill_summary_title(plan, root, values):
    p = os.path.join(root, SUMMARY)
    if os.path.exists(p) and PH.search(read(p)):
        write_text(plan, p, fill(read(p), {k: tex_escape(values[k]) for k in TITLE_KEYS}), 'fill')


def set_importer(plan, kdir, lib, src=None):
    """Pin the JLCPCB importer's library name to the project library. An adopted project's own setting stays."""
    p = os.path.join(kdir, 'jlcpcb_importer.json')
    if os.path.exists(p):
        d = load_json(p)
        if src is not None and d.get('general', {}).get('lib_prefix'):
            return
    elif src and os.path.exists(src):
        d = load_json(src)
    else:
        return
    d.setdefault('general', {})['lib_prefix'] = lib
    write_text(plan, p, json.dumps(d, indent=2, ensure_ascii=False) + '\n', 'set')


# ------------------------------------------------------------------ new
def cmd_new(a):
    root = os.path.abspath(a.root)
    plan = Plan(a.write)
    if not kit_version(root):
        raise SystemExit('no kit.json here: this is not a project made from the kit template (use adopt)')
    pros = [p for p in kicad_projects(root) if os.path.dirname(p) in ('', PCB_DIR)]
    if len(pros) != 1:
        raise SystemExit(f'expected one .kicad_pro in {root} or {PCB_DIR}/, found {pros}')
    stem = os.path.basename(pros[0])[:-len('.kicad_pro')]
    if stem == 'kicad-project-kit':
        raise SystemExit('this is the kit itself, not a project made from it')
    lib = a.lib or sanitize_lib(stem)
    if sanitize_lib(lib) != lib:
        raise SystemExit(f'library name {lib!r} has characters the JLCPCB importer would change; try {sanitize_lib(lib)!r}')
    # 0. KiCAD opens a project made from a template at the top of its folder, so the template keeps its KiCAD
    #    files there; they move into PCB/ now. A dry run reads them where they are for the steps below.
    kdir = os.path.join(root, PCB_DIR)
    if os.path.dirname(pros[0]) == '':
        move_kicad(plan, root, stem)
        if not a.write:
            kdir = root
    libdir = os.path.join(kdir, 'libraries')
    gen = os.path.join(libdir, GENERIC_LIB)
    # 1. the library: folder, files, nicknames, and every reference to them
    if lib != GENERIC_LIB and os.path.isdir(gen):
        new = os.path.join(libdir, lib)
        if os.path.exists(new):
            raise SystemExit(f'{new} already exists')
        plan.add('rename', f'{PCB_DIR}/libraries/{GENERIC_LIB}/ -> {PCB_DIR}/libraries/{lib}/ (with its .pretty and .kicad_sym)')
        if a.write:
            os.rename(gen, new)
            for ext in ('.pretty', '.kicad_sym'):
                if os.path.exists(os.path.join(new, GENERIC_LIB + ext)):
                    os.rename(os.path.join(new, GENERIC_LIB + ext), os.path.join(new, lib + ext))
        base = new if a.write else gen
        targets = [os.path.join(kdir, f) for f in ['fp-lib-table', 'sym-lib-table'] + os.listdir(kdir)
                   if f.endswith(('-lib-table', '.kicad_sch', '.kicad_pcb'))]
        for d, _, files in os.walk(base):
            targets += [os.path.join(d, f) for f in files if f.endswith(('.kicad_mod', '.kicad_sym'))]
        for p in sorted(set(targets)):
            if not os.path.exists(p):
                continue
            t = read(p)
            n = t.replace(f'${{KIPRJMOD}}/libraries/{GENERIC_LIB}/{GENERIC_LIB}.', f'${{KIPRJMOD}}/libraries/{lib}/{lib}.')
            n = n.replace(f'${{KIPRJMOD}}/libraries/{GENERIC_LIB}/', f'${{KIPRJMOD}}/libraries/{lib}/')
            if p.endswith('-lib-table'):
                n = n.replace(f'(name "{GENERIC_LIB}")', f'(name "{lib}")')
            n = re.sub(r'(\(lib_id "|\(symbol "|\(footprint "|\(property "Footprint" ")' + re.escape(GENERIC_LIB) + ':',
                       lambda m: m.group(1) + lib + ':', n)
            if n != t:
                if a.write:
                    open(p, 'w', encoding='utf-8').write(n)
                plan.add('update', os.path.relpath(p, root))
    # KiCAD's template copy skips hidden files, so the kit's .gitkeep files don't arrive and git would drop
    # these empty folders (a missing .pretty folder is a KiCAD library error on the next clone)
    for keep in (f'libraries/{lib}/{lib}.pretty', f'libraries/{lib}/3dmodels'):
        k = os.path.join(kdir, keep)
        if os.path.isdir(k if a.write else k.replace(f'libraries/{lib}', f'libraries/{GENERIC_LIB}').replace(f'/{lib}.pretty', f'/{GENERIC_LIB}.pretty')) \
                and not os.listdir(k if a.write else k.replace(f'libraries/{lib}', f'libraries/{GENERIC_LIB}').replace(f'/{lib}.pretty', f'/{GENERIC_LIB}.pretty')):
            plan.add('create', f'{PCB_DIR}/{keep}/.gitkeep')
            if a.write:
                open(os.path.join(k, '.gitkeep'), 'w').close()
    rv = os.path.join(root, REVIEWS)
    if not os.path.exists(os.path.join(rv, '.gitkeep')) and (not os.path.isdir(rv) or not os.listdir(rv)):
        plan.add('create', f'{REVIEWS}/.gitkeep')
        if a.write:
            os.makedirs(rv, exist_ok=True)
            open(os.path.join(rv, '.gitkeep'), 'w').close()
    # 2. KiCAD copies a template without editing it, so the .kicad_pro still names the template's files
    p = os.path.join(kdir, stem + '.kicad_pro')
    d = load_json(p)
    d.setdefault('meta', {})['filename'] = stem + '.kicad_pro'
    for s in d.get('schematic', {}).get('top_level_sheets', []) or []:
        if not os.path.exists(os.path.join(kdir, s.get('filename', ''))):
            s['filename'] = stem + '.kicad_sch'
            if s.get('name') == 'kicad-project-kit':
                s['name'] = stem
    write_text(plan, p, dump_json(d), 'fix')
    set_importer(plan, kdir, lib)
    # 3. names into CLAUDE.md, the summary's title block and a project README
    values = {'PROJECT_NAME': a.name, 'PROJECT_CODE': a.code, 'AUTHOR': a.author, 'KICAD_PROJECT': f'{PCB_DIR}/{stem}',
              'LIB_NAME': lib, 'LIB_PATH': f'{PCB_DIR}/libraries/{lib}', 'KIT_VERSION': kit_version(root)}
    cm = os.path.join(root, 'CLAUDE.md')
    if os.path.exists(cm):
        write_text(plan, cm, fill(read(cm), values, tex_lines=True), 'fill')
    fill_summary_title(plan, root, values)
    readme = os.path.join(root, 'README.md')
    if not os.path.exists(readme) or read(readme).startswith('# kicad-project-kit'):
        write_text(plan, readme, fill(read(os.path.join(SKILL_DIR, 'templates', 'README.md')), values), 'replace')
    plan.add('you', f'open the project from {PCB_DIR}/{stem}.kicad_pro from now on')
    plan.show()


# ------------------------------------------------------------------ relayout
def cmd_relayout(a):
    root = os.path.abspath(a.root)
    plan = Plan(a.write)
    pros = kicad_projects(root)
    top = [p for p in pros if os.path.dirname(p) == '']
    stem = None
    if len(top) > 1:
        raise SystemExit(f'several KiCAD projects at the top ({top}): move them by hand')
    if top:
        stem = top[0][:-len('.kicad_pro')]
        if stem == 'kicad-project-kit':
            raise SystemExit('this is the kit itself: its KiCAD files stay at the top so KiCAD can use it as a template')
        move_kicad(plan, root, stem)
    elif any(os.path.dirname(p) == PCB_DIR for p in pros):
        stem = os.path.basename([p for p in pros if os.path.dirname(p) == PCB_DIR][0])[:-len('.kicad_pro')]
        plan.add('ok', f'the KiCAD project is in {PCB_DIR}/ already')
    elif pros:
        plan.add('note', f'KiCAD projects in their own folders stay where they are: {pros}')
    move_docs(plan, root)
    if stem:
        stale_paths(plan, root, stem)
    plan.add('next', 'adopt --kit <kit> for the kit files (docs/latex/latexmkrc); then fix the lines marked check')
    plan.show()


# ------------------------------------------------------------------ adopt
def cmd_adopt(a):
    root, kit = os.path.abspath(a.root), os.path.abspath(a.kit)
    if os.path.realpath(root) == os.path.realpath(kit):
        raise SystemExit('--root and --kit are the same folder')
    plan = Plan(a.write)
    kj = load_json(os.path.join(kit, 'kit.json'))
    pros = kicad_projects(root)
    if a.kicad_dir is not None:
        pros = [p for p in pros if os.path.normpath(os.path.dirname(p) or '.') == os.path.normpath(a.kicad_dir)]
    if len(pros) != 1:
        raise SystemExit(f'need exactly one KiCAD project (use --kicad-dir); found {pros}')
    rel = pros[0][:-len('.kicad_pro')]
    stem, kdir = os.path.basename(rel), os.path.join(root, os.path.dirname(pros[0]))
    existing = kit_layout_lib(kdir)
    lib = existing or a.lib or sanitize_lib(stem)
    other = sorted({n for n, _, u in lib_entries(os.path.join(kdir, 'fp-lib-table')) + lib_entries(os.path.join(kdir, 'sym-lib-table'))
                    if u.startswith('${KIPRJMOD}') and n != lib})
    if other:
        plan.add('note', f'project libraries outside the kit layout stay as they are: {other}')
    # 1. kit-owned files: tools, skills, LaTeX settings (updated when they differ)
    for item in kj['adopt']['copy']:
        src = os.path.join(kit, item)
        files = [src] if os.path.isfile(src) else [os.path.join(d, f) for d, ds, fs in os.walk(src) for f in fs
                                                     if '__pycache__' not in d and f != '.DS_Store' and not f.endswith('.pyc')]
        for s in sorted(files):
            r = os.path.relpath(s, kit)
            dst = os.path.join(root, r)
            if os.path.exists(dst) and open(dst, 'rb').read() == open(s, 'rb').read():
                continue
            plan.add('update' if os.path.exists(dst) else 'copy', r)
            if a.write:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(s, dst)
    for item in kj['adopt']['copy_if_missing']:
        dst = os.path.join(root, item)
        if not os.path.exists(dst):
            plan.add('copy', item)
            if a.write:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(os.path.join(kit, item), dst)
    # 2. .gitignore: add the kit's lines that are missing
    gi, kgi = os.path.join(root, '.gitignore'), read(os.path.join(kit, '.gitignore'))
    have = read(gi) if os.path.exists(gi) else ''
    lines = {l.strip() for l in have.split('\n')}
    missing = [l for l in kgi.split('\n') if l.strip() and not l.startswith('#') and l.strip() not in lines]
    if missing:
        write_text(plan, gi, have.rstrip('\n') + ('\n\n' if have.strip() else '') + '# kicad-project-kit\n' + '\n'.join(missing) + '\n', 'merge')
    # 3. .kicad_pro: field name templates and BOM columns from the kit; everything else is the project's own
    pp = os.path.join(root, rel + '.kicad_pro')
    d = load_json(pp)
    k = load_json(os.path.join(kit, kj['rename']['kicad_project']['generic'] + '.kicad_pro'))
    sch, ksch = d.setdefault('schematic', {}), k['schematic']
    names = sch.setdefault('drawing', {}).setdefault('field_names', [])
    have_names = {f.get('name') for f in names}
    names += [f for f in ksch['drawing']['field_names'] if f['name'] not in have_names]
    bom = sch.setdefault('bom_settings', {})
    cur = {c['name']: c for c in bom.get('fields_ordered', [])}
    korder = [c['name'] for c in ksch['bom_settings']['fields_ordered']]
    bom['fields_ordered'] = [cur.get(c['name'], c) for c in ksch['bom_settings']['fields_ordered']] + \
                            [c for n, c in cur.items() if n not in korder]
    write_text(plan, pp, dump_json(d), 'merge')
    # 4. a project library in the kit layout, if there isn't one
    if not existing:
        ld = os.path.join(kdir, 'libraries', lib)
        if os.path.exists(ld):
            raise SystemExit(f'{ld} exists but fp-lib-table does not list it in the kit layout; sort that out first')
        for kind in ('fp', 'sym'):
            if any(n == lib for n, _, _ in lib_entries(os.path.join(kdir, f'{kind}-lib-table'))):
                raise SystemExit(f'{kind}-lib-table already has a library called {lib}; pick another with --lib')
        plan.add('create', f'{os.path.relpath(ld, root)}/ ({lib}.pretty, {lib}.kicad_sym, 3dmodels/)')
        if a.write:
            for sub in (lib + '.pretty', '3dmodels'):
                os.makedirs(os.path.join(ld, sub), exist_ok=True)
                open(os.path.join(ld, sub, '.gitkeep'), 'w').close()
            shutil.copyfile(os.path.join(kit, 'libraries', GENERIC_LIB, GENERIC_LIB + '.kicad_sym'), os.path.join(ld, lib + '.kicad_sym'))
        for kind, ext, head in (('fp', '.pretty', 'fp_lib_table'), ('sym', '.kicad_sym', 'sym_lib_table')):
            tp = os.path.join(kdir, f'{kind}-lib-table')
            t = read(tp) if os.path.exists(tp) else f'({head}\n\t(version 7)\n)\n'
            desc = 'Project footprints: imported, restyled or drawn for this board' if kind == 'fp' else 'Project symbols'
            entry = f'\t(lib (name "{lib}") (type "KiCad") (uri "${{KIPRJMOD}}/libraries/{lib}/{lib}{ext}") (options "") (descr "{desc}"))\n'
            cut = t.rstrip().rfind(')')
            write_text(plan, tp, t[:cut].rstrip('\n') + '\n' + entry + ')\n', 'add lib')
    set_importer(plan, kdir, lib, src=os.path.join(kit, 'jlcpcb_importer.json'))
    # 5. CLAUDE.md, summary title block, README
    values = {'PROJECT_NAME': a.name, 'PROJECT_CODE': a.code, 'AUTHOR': a.author, 'KICAD_PROJECT': rel,
              'LIB_NAME': lib, 'LIB_PATH': os.path.normpath(os.path.join(os.path.dirname(rel), 'libraries', lib)),
              'KIT_VERSION': kj['version']}
    cm = os.path.join(root, 'CLAUDE.md')
    if os.path.exists(cm) and not a.replace_claude_md:
        plan.add('skip', 'CLAUDE.md exists: read it, then re-run with --replace-claude-md and carry its project rules over')
    else:
        write_text(plan, cm, fill(read(os.path.join(kit, 'CLAUDE.md')), values, tex_lines=True),
                   'replace' if os.path.exists(cm) else 'create')
    readme = os.path.join(root, 'README.md')
    if not os.path.exists(readme):
        write_text(plan, readme, fill(read(os.path.join(kit, 'skills', 'kicad-project-setup', 'templates', 'README.md')), values))
    fill_summary_title(plan, root, values)
    if not os.path.isdir(os.path.join(root, '.claude', 'skills')):
        plan.add('you', 'bash tools/install-skills.sh   (Claude Code loads skills from .claude/skills/)')
    plan.show()


# ------------------------------------------------------------------ summary, config
def cmd_summary(a):
    root = os.path.abspath(a.root)
    plan = Plan(a.write)
    vals = load_json(a.values)
    p = os.path.join(root, SUMMARY)
    t = read(a.template) if a.template else read(p)
    t = PH.sub(lambda m: (tex_escape(vals[m.group(1)]) if m.group(1) in TITLE_KEYS else text_to_tex(vals[m.group(1)]))
               if m.group(1) in vals else m.group(0), t)
    write_text(plan, p, t, 'fill')
    left = sorted(set(PH.findall(t)))
    if left:
        plan.add('LEFT', f'placeholders still in the summary: {left}')
    rp = os.path.join(root, 'README.md')
    if os.path.exists(rp) and 'ONE_PARAGRAPH_PURPOSE' in vals:
        write_text(plan, rp, fill(read(rp), {'ONE_PARAGRAPH_PURPOSE': ' '.join(vals['ONE_PARAGRAPH_PURPOSE'].split())}), 'fill')
    plan.show()


def cmd_config(a):
    root = os.path.abspath(a.root)
    plan = Plan(a.write)
    p = os.path.join(root, 'CLAUDE.md')
    t = read(p)
    if not re.search(r'"grade":\s*(true|false)', t):
        raise SystemExit('no "grade" key in the CLAUDE.md rules block')
    write_text(plan, p, re.sub(r'"grade":\s*(true|false)', f'"grade": {"true" if a.grade == "on" else "false"}', t, count=1), 'set')
    plan.show()


# ------------------------------------------------------------------ kit-lint
def same_tree(a, b, skip=('__pycache__', '.DS_Store')):
    c = filecmp.dircmp(a, b, ignore=list(skip))
    if c.left_only or c.right_only or c.funny_files:
        return False
    if filecmp.cmpfiles(a, b, c.common_files, shallow=False)[1:] != ([], []):
        return False
    return all(same_tree(os.path.join(a, d), os.path.join(b, d), skip) for d in c.common_dirs)


def cmd_kit_lint(a):
    kit = os.path.abspath(a.root)
    plan = Plan(a.write)
    bad = []
    kj = load_json(os.path.join(kit, 'kit.json'))
    gen = kj['rename']['kicad_project']['generic']
    pros = sorted(f for f in os.listdir(kit) if f.endswith('.kicad_pro'))
    if pros != [gen + '.kicad_pro']:
        bad.append(f'expected only {gen}.kicad_pro at the top, found {pros} (KiCAD takes the template name from it)')
    pp = os.path.join(kit, gen + '.kicad_pro')
    if os.path.exists(pp):
        d = load_json(pp)
        if d.get('schematic', {}).get('top_level_sheets'):
            # KiCAD copies a template without editing file contents, so this entry would still name
            # '<kit name>.kicad_sch' after the copy renamed that file. Without it, KiCAD uses <project>.kicad_sch.
            d['schematic'].pop('top_level_sheets')
            write_text(plan, pp, dump_json(d), 'fix')
            plan.add('note', 'removed schematic.top_level_sheets (KiCAD writes it back whenever the kit is opened and saved)')
    info = os.path.join(kit, 'meta', 'info.html')
    if not os.path.exists(info) or not re.search(r'<title>[^<]+</title>', read(info)):
        bad.append('meta/info.html missing or without a <title>')
    icon = os.path.join(kit, 'meta', 'icon.png')
    if not os.path.exists(icon) or png_size(icon) != (64, 64):
        bad.append('meta/icon.png missing or not 64x64')
    for f in ('CLAUDE.md', SUMMARY):
        if not PH.search(read(os.path.join(kit, f))):
            bad.append(f'{f} has no {{{{...}}}} placeholders left: was the kit itself filled in?')
    if not os.path.isdir(os.path.join(kit, 'libraries', GENERIC_LIB)):
        bad.append(f'libraries/{GENERIC_LIB}/ is missing')
    if not os.path.exists(os.path.join(kit, LATEX, 'latexmkrc')):
        bad.append(f'{LATEX}/latexmkrc is missing')
    for x in (OLD_REVIEWS, OLD_REVIEW_SRC, OLD_SUMMARY, OLD_LATEXMKRC[0]):
        if os.path.exists(os.path.join(kit, x)):
            bad.append(f'{x} is from an old layout: LaTeX sources live in {LATEX}/, review PDFs in {REVIEWS}/')
    for s in sorted(os.listdir(os.path.join(kit, 'skills'))):
        sd = os.path.join(kit, 'skills', s)
        if not os.path.isdir(sd):
            continue
        if not os.path.exists(os.path.join(sd, 'SKILL.md')):
            bad.append(f'skills/{s} has no SKILL.md')
        inst = os.path.join(kit, '.claude', 'skills', s)
        if os.path.isdir(inst):
            if not same_tree(sd, inst):
                plan.add('note', f'.claude/skills/{s} differs from skills/{s}: run tools/install-skills.sh')
        else:
            plan.add('note', f'.claude/skills/{s} not installed: run tools/install-skills.sh')
    for b in bad:
        plan.add('PROBLEM', b)
    if not bad:
        plan.add('ok', 'the kit is ready to use as a KiCAD template')
    plan.show()


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = ap.add_subparsers(dest='cmd', required=True)


def common(p, names=False):
    p.add_argument('--root', required=True)
    p.add_argument('--write', action='store_true')
    if names:
        p.add_argument('--name', required=True)
        p.add_argument('--code', required=True)
        p.add_argument('--author', required=True)
        p.add_argument('--lib')
    return p


common(sub.add_parser('inspect'))
common(sub.add_parser('new'), True)
common(sub.add_parser('relayout'))
p = common(sub.add_parser('adopt'), True)
p.add_argument('--kit', required=True)
p.add_argument('--kicad-dir')
p.add_argument('--replace-claude-md', action='store_true')
p = common(sub.add_parser('summary'))
p.add_argument('--values', required=True)
p.add_argument('--template')
p = common(sub.add_parser('config'))
p.add_argument('--grade', choices=['on', 'off'], required=True)
common(sub.add_parser('kit-lint'))
a = ap.parse_args()
{'inspect': cmd_inspect, 'new': cmd_new, 'relayout': cmd_relayout, 'adopt': cmd_adopt, 'summary': cmd_summary,
 'config': cmd_config, 'kit-lint': cmd_kit_lint}[a.cmd](a)
