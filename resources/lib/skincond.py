# -*- coding: utf-8 -*-
"""Kodi skin conditions without Kodi (helper 0.3.138): parse '!', '+', '|', '[ ]' (NOT before AND before OR, as Kodi
does), evaluate with the atoms one string setting decides, and find the values of a skin string the skin treats
exactly like the empty string (its default).

A value v is "the default" for Skin.String(x) when every condition in the skin that reads x gives the same answer for
v as for '' whatever the other parts of the condition are, and every <variable> that reads x picks the same text for v
as for ''. Example: the Memory hand-back row cycles idle <-> free and names the empty string "When free RAM is low",
the same as free: free is the default, the row gets no dot for it."""
import itertools
import random
import re

ATOM_X = r'skin\.string\(\s*%s\s*\)'
_FUNC = re.compile(r'^(!*)\s*(string\.isempty|string\.isequal|string\.contains|string\.startswith|string\.endswith|'
                   r'integer\.isgreater|integer\.isgreaterorequal|integer\.isless|integer\.islessorequal|'
                   r'integer\.isequal)\((.*)\)$', re.I | re.S)
MAX_FREE = 10
SAMPLES = 256


class Unknown(Exception):
    """an atom reads the setting in a way this module cannot decide"""


# ------------------------------------------------------------------ parsing
def tokens(cond):
    out, cur, depth = [], [], 0
    for ch in cond:
        if ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
        if depth == 0 and ch in '[]!+|':
            if ''.join(cur).strip():
                out.append(('atom', ''.join(cur).strip()))
            cur = []
            out.append(('op', ch))
        else:
            cur.append(ch)
    if ''.join(cur).strip():
        out.append(('atom', ''.join(cur).strip()))
    return out


def parse(cond):
    toks = tokens(cond)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else (None, None)

    def take():
        t = peek()
        pos[0] += 1
        return t

    def unary():
        kind, val = take()
        if kind == 'op' and val == '!':
            return ('not', unary())
        if kind == 'op' and val == '[':
            node = orx()
            if peek() == ('op', ']'):
                take()
            return node
        if kind == 'atom':
            return ('atom', val)
        raise ValueError('bad condition: %r' % cond)

    def andx():
        node = unary()
        while peek() == ('op', '+'):
            take()
            node = ('and', node, unary())
        return node

    def orx():
        node = andx()
        while peek() == ('op', '|'):
            take()
            node = ('or', node, andx())
        return node

    tree = orx()
    if pos[0] < len(toks) and peek() != ('op', ']'):
        raise ValueError('bad condition: %r' % cond)
    return tree


def atoms(tree, out=None):
    out = [] if out is None else out
    if tree[0] == 'atom':
        if tree[1] not in out:
            out.append(tree[1])
    else:
        for sub in tree[1:]:
            atoms(sub, out)
    return out


def evaluate(tree, value_of):
    kind = tree[0]
    if kind == 'atom':
        return value_of(tree[1])
    if kind == 'not':
        return not evaluate(tree[1], value_of)
    if kind == 'and':
        return evaluate(tree[1], value_of) and evaluate(tree[2], value_of)
    return evaluate(tree[1], value_of) or evaluate(tree[2], value_of)


# ------------------------------------------------------------------ atoms about one setting
def _int(s):
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return 0


def atom_value(atom, name, s):
    """True / False when atom is decided by Skin.String(name) == s; None when atom does not read name"""
    if not re.search(ATOM_X % re.escape(name), atom, re.I):
        return None
    m = _FUNC.match(atom.strip())
    if not m:
        raise Unknown(atom)
    bangs, func, args = m.group(1), m.group(2).lower(), m.group(3)
    parts = [a.strip() for a in args.split(',', 1)]
    if not re.fullmatch(ATOM_X % re.escape(name), parts[0], re.I):
        raise Unknown(atom)
    arg = parts[1] if len(parts) > 1 else ''
    if re.search(r'[\w]+\.[\w]+\(', arg) or arg.startswith('$'):
        raise Unknown(atom)                         # compared with another info label
    lo, al = s.lower(), arg.lower()
    got = {'string.isempty': s == '', 'string.isequal': lo == al, 'string.contains': al in lo,
           'string.startswith': lo.startswith(al), 'string.endswith': lo.endswith(al),
           'integer.isgreater': _int(s) > _int(arg), 'integer.isgreaterorequal': _int(s) >= _int(arg),
           'integer.isless': _int(s) < _int(arg), 'integer.islessorequal': _int(s) <= _int(arg),
           'integer.isequal': _int(s) == _int(arg)}[func]
    return (not got) if len(bangs) % 2 else got


def _assignments(free):
    if len(free) <= MAX_FREE:
        return itertools.product((False, True), repeat=len(free))
    rnd = random.Random(7)
    return [tuple(rnd.random() < 0.5 for _ in free) for _ in range(SAMPLES)]


CONST = {'true': True, 'false': False, 'yes': True, 'no': False}


def _split(all_atoms, name, a, b):
    """(free atoms, values for a, values for b): the atoms name decides, constants fixed, the rest free"""
    mine = [x for x in all_atoms if x.lower() in CONST or atom_value(x, name, '') is not None]
    free = [x for x in all_atoms if x not in mine]
    va = dict((x, CONST[x.lower()] if x.lower() in CONST else atom_value(x, name, a)) for x in mine)
    vb = dict((x, CONST[x.lower()] if x.lower() in CONST else atom_value(x, name, b)) for x in mine)
    return free, va, vb


def same_condition(cond, name, a, b):
    """cond answers the same for Skin.String(name) == a and == b, whatever its other atoms are"""
    tree = parse(cond)
    free, va, vb = _split(atoms(tree), name, a, b)
    if va == vb:
        return True
    for combo in _assignments(free):
        env = dict(zip(free, combo))
        if evaluate(tree, lambda x: va[x] if x in va else env[x]) != evaluate(tree, lambda x: vb[x] if x in vb else env[x]):
            return False
    return True


def _show(text, name, s):
    """text with $INFO[Skin.String(name)(,prefix,postfix)] filled in as Kodi would for value s"""
    pat = re.compile(r'\$(?:ESC)?INFO\[\s*' + ATOM_X % re.escape(name) + r'\s*(?:,([^,\]]*))?(?:,([^\]]*))?\]', re.I)
    return pat.sub(lambda m: ((m.group(1) or '') + s + (m.group(2) or '')) if s else '', text)


def same_variable(values, name, a, b):
    """a <variable> ([(condition or None, text)]) shows the same text for Skin.String(name) == a and == b"""
    trees = [(parse(c) if c else None, t) for c, t in values]
    all_atoms = []
    for tree, _ in trees:
        if tree:
            atoms(tree, all_atoms)
    free, va, vb = _split(all_atoms, name, a, b)

    def pick(vals, env, s):
        for tree, text in trees:
            if tree is None or evaluate(tree, lambda x: vals[x] if x in vals else env[x]):
                return _show(text, name, s)
        return ''
    for combo in _assignments(free):
        env = dict(zip(free, combo))
        if pick(va, env, a) != pick(vb, env, b):
            return False
    return True


# ------------------------------------------------------------------ the skin
VARIABLE = re.compile(r'<variable name="([^"]+)"[^>]*>(.*?)</variable>', re.S)
VALUE = re.compile(r'<value(?:\s+condition="([^"]*)")?\s*>(.*?)</value>', re.S)
EXPRESSION = re.compile(r'<expression name="([^"]+)">(.*?)</expression>', re.S)
CONTEXTS = [re.compile(r'condition="([^"]*)"'),
            re.compile(r'<(visible|enable|selected|usealttexture|start|stop|reset)(?:\s[^>]*)?>(.*?)</\1>', re.S)]
SKIP_BLOCK = re.compile(r'<!-- 0\.57\.3 changedmarks \(generated[^>]*-->.*?<!-- 0\.57\.3 changedmarks end -->', re.S)


def _unescape(s):
    return s.replace('&quot;', '"').replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')


class Skin(object):
    """every condition, expression and variable of the skin's window files, indexed by the skin strings they read"""

    def __init__(self, *texts):
        self.expressions, self.variables, self.conditions, self.raw = {}, {}, [], []
        for t in texts:
            t = SKIP_BLOCK.sub('', t)
            t = re.sub(r'<!--.*?-->', '', t, flags=re.S)
            for m in EXPRESSION.finditer(t):
                if not m.group(1).startswith('Chg_'):
                    self.expressions[m.group(1)] = _unescape(m.group(2).strip())
            rest = EXPRESSION.sub('', t)
            for m in VARIABLE.finditer(rest):
                self.variables[m.group(1)] = [(_unescape(c) if c else None, v) for c, v in VALUE.findall(m.group(2))]
            rest = VARIABLE.sub('', rest)
            for pat in CONTEXTS:
                for m in pat.finditer(rest):
                    self.conditions.append(_unescape(m.groups()[-1]).strip())
            for m in re.finditer(r'\$(?:ESC)?INFO\[\s*Skin\.String\(([A-Za-z0-9_.\-]+)\)', rest, re.I):
                self.raw.append(m.group(1).lower())
        self.conditions += list(self.expressions.values())
        self._by = None

    def expand(self, cond, depth=0):
        if depth > 20:
            return cond
        return re.sub(r'\$EXP\[([^\]]+)\]', lambda m: '[%s]' % self.expand(self.expressions.get(m.group(1), 'false'), depth + 1), cond)

    def _index(self):
        by = {}
        for c in self.conditions:
            for n in set(x.lower() for x in re.findall(r'Skin\.String\(\s*([A-Za-z0-9_.\-]+)\s*\)', c, re.I)):
                by.setdefault(n, {'conds': [], 'vars': []})['conds'].append(c)
        for vname, values in self.variables.items():
            blob = ' '.join((c or '') + ' ' + v for c, v in values)
            for n in set(x.lower() for x in re.findall(r'Skin\.String\(\s*([A-Za-z0-9_.\-]+)\s*\)', blob, re.I)):
                by.setdefault(n, {'conds': [], 'vars': []})['vars'].append(vname)
        self._by = by

    def default_like(self, name, value):
        """the skin treats Skin.String(name) == value exactly like the empty string"""
        if self._by is None:
            self._by = {}
            self._index()
        key = name.lower()
        if key in self.raw:
            return False                            # shown as is somewhere: the text differs
        use = self._by.get(key, {'conds': [], 'vars': []})
        try:
            for c in use['conds']:
                if not same_condition(self.expand(c), name, '', value):
                    return False
            for vname in use['vars']:
                values = [(self.expand(c) if c else None, t) for c, t in self.variables[vname]]
                if not same_variable(values, name, '', value):
                    return False
        except (Unknown, ValueError, KeyError):
            return False
        return True
