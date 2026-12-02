"""Minimal KiCad s-expression reader/writer (parse, dump, find, first, q, balanced). Stdlib only."""
import re

class Str(str):
    """A quoted string token."""

def parse(text):
    tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)
    pos, stack, cur = 0, [], []
    n = len(text)
    while pos < n:
        m = tok.match(text, pos)
        if not m:
            if text[pos:].strip() == '':
                break
            raise ValueError('bad token at %d: %r' % (pos, text[pos:pos + 40]))
        pos = m.end()
        if m.group(1):
            stack.append(cur); cur = []
        elif m.group(2):
            done = cur; cur = stack.pop(); cur.append(done)
        elif m.group(3) is not None:
            cur.append(Str(m.group(3).replace('\\"', '"').replace('\\\\', '\\')))
        elif m.group(4):
            cur.append(m.group(4))
    assert not stack
    return cur

def q(s):
    return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'

def dump(x, ind=0):
    if isinstance(x, Str):
        return q(x)
    if not isinstance(x, list):
        return str(x)
    if not any(isinstance(e, list) for e in x):
        return '(' + ' '.join(dump(e) for e in x) + ')'
    head = []
    i = 0
    while i < len(x) and not isinstance(x[i], list):
        head.append(dump(x[i])); i += 1
    s = '(' + ' '.join(head)
    for e in x[i:]:
        s += '\n' + '\t' * (ind + 1) + dump(e, ind + 1)
    return s + '\n' + '\t' * ind + ')'

def find(x, key):
    return [e for e in x if isinstance(e, list) and e and e[0] == key]

def first(x, key):
    r = find(x, key)
    return r[0] if r else None

def balanced(text):
    depth, i, n, ins = 0, 0, len(text), False
    while i < n:
        c = text[i]
        if ins:
            if c == '\\':
                i += 1
            elif c == '"':
                ins = False
        elif c == '"':
            ins = True
        elif c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth < 0:
                return False
        i += 1
    return depth == 0 and not ins
