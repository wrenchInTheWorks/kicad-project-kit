"""Minimal string-aware span scanner for KiCAD S-expression files."""
import re
HDR = re.compile(r'\(property "((?:[^"\\]|\\.)*)" "((?:[^"\\]|\\.)*)"', re.S)
def esc(s): return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
def unesc(s): return re.sub(r'\\(.)', lambda m: {'n': '\n'}.get(m.group(1), m.group(1)), s)
def spans(t):
    """Return list of (start, end, depth, head) for every list in the file."""
    out, stack, i, n = [], [], 0, len(t)
    while i < n:
        c = t[i]
        if c == '"':
            i += 1
            while t[i] != '"':
                i += 2 if t[i] == '\\' else 1
            i += 1
            continue
        if c == '(':
            m = re.match(r'\(([^\s()"]+)', t[i:i + 64])
            stack.append((i, m.group(1) if m else ''))
        elif c == ')':
            s, head = stack.pop()
            out.append((s, i + 1, len(stack), head))
        i += 1
    return out
def placed_symbols(t):
    """Yield dicts for placed symbols: span, uuid, lib_id, ordered properties [(start,end,name,value)]."""
    sp = spans(t)
    syms = sorted([x for x in sp if x[2] == 1 and x[3] == 'symbol'])
    props = sorted([x for x in sp if x[2] == 2 and x[3] == 'property'])
    res = []
    for s, e, _, _ in syms:
        blk = t[s:e]
        lib = re.search(r'\(lib_id "([^"]*)"', blk)
        uid = re.search(r'\n\t\t\(uuid "([^"]*)"', blk)
        pl = []
        for ps, pe, _, _ in props:
            if ps > s and pe < e:
                m = HDR.match(t, ps)
                pl.append((ps, pe, unesc(m.group(1)), unesc(m.group(2))))
        res.append({'start': s, 'end': e, 'lib_id': lib.group(1) if lib else None,
                    'uuid': uid.group(1) if uid else None, 'props': pl})
    return res
