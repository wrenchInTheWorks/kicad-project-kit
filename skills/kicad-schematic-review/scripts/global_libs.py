"""List every library nickname KiCAD knows outside the project (runs where KiCAD is installed).

Usage: python3 global_libs.py <out.txt> [--kind sym|fp] [--settings DIR]

Reads the user's global table (<kind>-lib-table in KiCAD's settings folder: macOS
~/Library/Preferences/kicad/10.0, Windows %APPDATA%\kicad\10.0, Linux ~/.config/kicad/10.0) and follows nested
tables: KiCAD 10's global table holds a single "Table" entry pointing at the stock table inside the
app bundle, so the stock libraries (Device, power, ...) only appear one level down.
fields.py uses the list to refuse touching anything outside the project's scope.
"""
import os, re, sys
kind = sys.argv[sys.argv.index('--kind') + 1] if '--kind' in sys.argv else 'sym'
ENTRY = re.compile(r'\(lib\s*\(name\s+"([^"]+)"\)\s*\(type\s+"([^"]+)"\)\s*\(uri\s+"([^"]+)"\)')

def names(path, seen):
    path = os.path.realpath(os.path.expandvars(os.path.expanduser(path)))
    if path in seen or not os.path.exists(path):
        return []
    seen.add(path)
    out = []
    for n, typ, uri in ENTRY.findall(open(path, encoding='utf-8').read()):
        out.append(n)
        if typ == 'Table':
            out += names(uri, seen)
    return out

def settings_dir():
    if '--settings' in sys.argv:
        return sys.argv[sys.argv.index('--settings') + 1]
    if sys.platform == 'darwin':
        return '~/Library/Preferences/kicad/10.0'
    if os.name == 'nt':
        return os.path.join(os.environ.get('APPDATA', ''), 'kicad', '10.0')
    return os.path.join(os.environ.get('XDG_CONFIG_HOME', '~/.config'), 'kicad', '10.0')

root = os.path.expanduser(os.path.join(settings_dir(), f'{kind}-lib-table'))
found = sorted(set(names(root, set())))
if not found:
    sys.exit(f'no libraries found from {root}')
open(sys.argv[1], 'w', encoding='utf-8').write('\n'.join(found) + '\n')
print(f'{len(found)} {kind} library nicknames -> {sys.argv[1]}')
