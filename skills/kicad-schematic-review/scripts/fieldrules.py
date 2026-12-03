"""Part types and field rules for kicad-schematic-review (pure functions, no file IO).

The rules come from the ```json kicad-review-fields block in CLAUDE.md:
  classes[]: {class, category[] (LCSC category keywords), exclude[] (keywords that veto a category match),
              prefix[] (reference letters, the fallback),
              params{Field: spec}, optional[], value{mode, unit, param[]}, description, normalised}
A param spec is a list of LCSC parameter names (first non-empty wins) or one of
  {"const": "Zener"}  {"join": [names]}  {"map": {"from": [names], "values": {substring: result}}}
  {"keywords": {substring: result}}   (searched in the category, description and MPN)
  {"mpn_regex": {pattern: result}}    (matched against the start of the MPN)
  {"any": [spec, spec, ...]}          (the first that gives a value)
"""
import re

CJK = re.compile(r'[　-鿿＀-￯]+')

def clean(s):
    if s is None:
        return None
    s = str(s)
    if s.strip().lower() in ('', 'nan', 'none', '-', 'null'):
        return None
    return re.sub(r'\s+', ' ', CJK.sub(' ', s.replace('、', ', ').replace('℃', '°C'))).strip() or None

def clean_package(p):
    p = clean(p)
    if not p:
        return None
    if ',' in p:
        p = p.split(',')[-1]
    if '(' in p and not p.startswith('('):
        p = p.split('(')[0]
    return p.strip() or None

def clean_desc(desc, category=None):
    """Supplier one-liner without the trailing category name and 'RoHS'."""
    d = clean(desc)
    if not d:
        return None
    d = re.sub(r'\s*\bRoHS\b\s*$', '', d)
    for c in filter(None, [category] + re.split(r',\s*', category or '')):
        c = clean(c)
        if c and d.lower().endswith(c.lower()) and len(d) > len(c):
            d = d[:-len(c)].rstrip(' ,;-')
    return d or None

def tidy_desc(s):
    """An existing description, minus KiCAD's stock-library boilerplate."""
    return re.sub(r',?\s*script generated \([^)]*\)', '', s or '').strip()

def is_param_dump(s):
    """True for descriptions that are LCSC parameter lists ('Resistance:10kΩ Tolerance:±1% ...')."""
    return len(re.findall(r'[A-Za-z][\w()\-/ ]{1,40}:\s*\S', s or '')) >= 3

# ---------------------------------------------------------------- classes
def classify(rules, ref, category):
    """Pick the part type: LCSC category keywords first; the reference prefix only when there is no category
    (a known category that matches nothing, e.g. a thermistor on an R reference, gets the default type)."""
    cat = (category or '').lower()
    classes = rules['classes']
    default = next(c for c in classes if c.get('default'))
    if cat:
        for c in classes:
            if any(k.lower() in cat for k in c.get('category', [])) and not any(k.lower() in cat for k in c.get('exclude', [])):
                return c
        return default
    pre = (re.match(r'[A-Za-z]+', ref or '') or [''])[0].upper()
    for c in classes:
        if pre and pre in [p.upper() for p in c.get('prefix', [])]:
            return c
    return default

def class_fields(rules, cls):
    """Fields this part type always carries (standard first), and the optional ones."""
    f = list(rules['fields']) + [k for k in cls.get('params', {}) if k not in cls.get('optional', [])]
    if rules.get('grade'):
        f.append('Grade')
    return f, list(cls.get('optional', []))

def param(spec, params, text='', mpn=''):
    params = params or {}
    get = lambda n: clean(params.get(n))
    if isinstance(spec, list):
        return next((get(n) for n in spec if get(n)), None)
    if 'const' in spec:
        return spec['const']
    if 'join' in spec:
        parts = [get(n) for n in spec['join'] if get(n)]
        return ' '.join(parts) or None
    if 'map' in spec:
        for n in spec['map']['from']:
            v = get(n)
            if v:
                for k, out in spec['map']['values'].items():
                    if k.lower() in v.lower():
                        return out
        return None
    if 'keywords' in spec:
        t = (text or '').lower()
        return next((out for k, out in spec['keywords'].items() if k.lower() in t), None)
    if 'mpn_regex' in spec:
        return next((out for k, out in spec['mpn_regex'].items() if re.match(k, mpn or '', re.I)), None)
    if 'any' in spec:
        return next((v for v in (param(x, params, text, mpn) for x in spec['any']) if v), None)
    return None

# ---------------------------------------------------------------- SI values
MULT = {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'µ': 1e-6, 'μ': 1e-6, 'm': 1e-3, '': 1.0,
        'k': 1e3, 'K': 1e3, 'M': 1e6, 'G': 1e9, 'R': 1.0, 'r': 1.0}
PREFIXES = {'Ω': [('', 1.0), ('k', 1e3), ('M', 1e6), ('G', 1e9)],
            'F': [('p', 1e-12), ('n', 1e-9), ('u', 1e-6), ('m', 1e-3)],
            'H': [('n', 1e-9), ('u', 1e-6), ('m', 1e-3), ('', 1.0)]}

def si_parse(s, unit):
    """'4k7' '4.7kΩ' '120Ω ±1%' '0R' '2R2' 'R47' '100nF' '0.1µF' '4.7uH' -> float, or None if unsure."""
    if not s:
        return None
    t = re.split(r'±|@|\s\d+(\.\d+)?\s*%', str(s).strip())[0]
    t = t.replace(' ', '').replace('ohms', '').replace('ohm', '').replace('Ω', '').replace('Ω', '')
    if unit in ('F', 'H') and t.endswith(unit):
        t = t[:-1]
    m = re.fullmatch(r'([Rr])(\d+)', t)
    if m and unit == 'Ω':
        return float('0.' + m.group(2))
    m = re.fullmatch(r'(\d+(?:\.\d+)?)([pnuµμmkKMGRr]?)(\d*)', t)
    if not m:
        return None
    num, mult, tail = m.groups()
    if mult in ('R', 'r') and unit != 'Ω':
        return None
    if unit == 'F' and mult == '':
        return None           # a bare number on a capacitor is ambiguous (pF? uF?)
    if tail:
        if '.' in num:
            return None
        num = num + '.' + tail
    return float(num) * MULT[mult]

def si_format(x, unit):
    if x == 0:
        return '0' + unit
    pfx = PREFIXES[unit]
    best = pfx[0]
    for p, m in pfx:
        if x / m >= 1 - 1e-9:
            best = (p, m)
    mant = x / best[1]
    s = f'{mant:.4g}'
    if 'e' in s:
        s = f'{mant:.6f}'.rstrip('0').rstrip('.')
    return f'{s}{best[0]}{unit}'

def same_quantity(a, b):
    return a is not None and b is not None and (a == b == 0 or (b and abs(a - b) / abs(b) < 0.005))

# ---------------------------------------------------------------- Value and Description
def value_for(cls, existing, params, mpn, fields):
    """(new Value or None, issue or None, note or None). Never changes what the Value means."""
    spec = cls.get('value', {})
    mode = spec.get('mode', 'mpn_if_empty')
    existing = (existing or '').strip()
    if mode == 'reformat':
        unit = spec['unit']
        sup = param(spec.get('param', []), params)
        sup_x = si_parse(sup, unit) if sup else None
        cur_x = si_parse(existing, unit) if existing else None
        if existing and cur_x is None:
            return None, None, f"Value '{existing}' not recognised, left as it is"
        if sup_x is not None and cur_x is not None and not same_quantity(cur_x, sup_x):
            return None, f"Value '{existing}' != supplier value '{sup}'", None
        x = sup_x if sup_x is not None else cur_x
        return (si_format(x, unit) if x is not None else None), None, None
    if mode == 'fill':
        return (None if existing else param(spec.get('param', []), params)), None, None
    if mode == 'mpn_colour':
        colour = fields.get('Colour')
        if mpn and colour:
            return f'{mpn} ({colour})', None, None
        return (None if existing else mpn), None, None
    # 'label' and the default: keep what's there, fill an empty Value with the MPN
    return (None if existing else mpn), None, None

def describe(cls, fields, package, supplier_desc):
    """Build the Description from the class template; '[...]' groups drop out when a field inside is empty."""
    tpl = cls.get('description', 'supplier')
    if tpl == 'supplier':
        return supplier_desc
    vals = dict(fields, package=package or '')
    def fill(s):
        names = re.findall(r'\{([^}]+)\}', s)
        if any(not (vals.get(n) or '').strip() for n in names):
            return ''
        return re.sub(r'\{([^}]+)\}', lambda m: vals[m.group(1)].strip(), s)
    out = re.sub(r'\[([^\]]*)\]', lambda m: fill(m.group(1)), tpl)
    used = len([n for n in re.findall(r'\{([^}]+)\}', out) if (vals.get(n) or '').strip()])
    out = re.sub(r'\{([^}]+)\}', lambda m: (vals.get(m.group(1)) or '').strip(), out)
    out = re.sub(r'\s+', ' ', out).strip()
    return out if used >= 2 else supplier_desc

def grade(params, rules):
    g = param(rules.get('grade_param', ['Application Grade']), params)
    return re.sub(r'\s*grade$', '', g, flags=re.I).capitalize() if g else None
