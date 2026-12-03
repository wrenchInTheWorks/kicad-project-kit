"""Compare the connection section of two KiCAD netlists.
Usage: python3 netdiff.py before.net after.net
Exit 0 if the (nets ...) sections are byte-for-byte identical, 1 otherwise."""
import sys
def nets(p):
    t = open(p, encoding='utf-8').read()
    i = t.find('\n\t(nets')
    if i < 0:
        sys.exit(f'{p}: no (nets ...) section')
    return t[i:]
a, b = nets(sys.argv[1]), nets(sys.argv[2])
if a == b:
    print('nets identical'); sys.exit(0)
import difflib
print('nets DIFFER:')
for line in list(difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm='', n=1))[:60]:
    print(line)
sys.exit(1)
