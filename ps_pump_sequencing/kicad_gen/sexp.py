"""Minimal S-expression parser/printer for KiCad files."""
import re

TOK = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')


class Q(str):
    """Quoted string atom."""


def parse(s):
    stack, cur = [], []
    pos = 0
    while True:
        m = TOK.match(s, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        o, c, q, a = m.groups()
        if o:
            stack.append(cur); cur = []
        elif c:
            done = cur; cur = stack.pop(); cur.append(done)
        elif q is not None:
            cur.append(Q(q.replace('\\"', '"').replace('\\\\', '\\')))
        elif a is not None:
            cur.append(a)
    return cur[0]


def dump(x, ind=0):
    if isinstance(x, list):
        inner = [dump(e, ind + 1) for e in x]
        one = "(" + " ".join(inner) + ")"
        if len(one) < 100 and "\n" not in one:
            return one
        return "(" + inner[0] + "".join("\n" + "  " * (ind + 1) + e for e in inner[1:]) + ")"
    if isinstance(x, Q):
        return '"' + x.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    return str(x)


def find(node, key):
    return [e for e in node if isinstance(e, list) and e and e[0] == key]


def find1(node, key):
    r = find(node, key)
    return r[0] if r else None
