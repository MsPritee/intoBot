"""Tiny syntax highlighter (SQL / Python) shared by the image templates and the reel page.
Returns lines of (text, class) where class is one of kw str num com fn id op."""
import re

SQL_KW = set("""select from where group by order having join inner left right full outer cross on as and or not in is null like
between exists distinct union all insert into values update set delete create table alter drop index view limit offset case when
then else end over partition with desc asc primary key foreign references default unique""".split())
SQL_FN = set("count sum avg min max round coalesce length upper lower date strftime row_number rank".split())
PY_KW = set("""def class return if elif else for while in not and or is import from as with try except finally raise lambda yield
pass break continue None True False async await global nonlocal del assert""".split())
PY_FN = set("print len range list dict set tuple int str float sum min max sorted enumerate zip map filter open type isinstance".split())

def _regex(lang):
    com = r"--[^\n]*" if lang == "sql" else r"#[^\n]*"
    return re.compile(rf"(?P<com>{com})|(?P<str>'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")|(?P<num>\b\d+(?:\.\d+)?\b)"
                      r"|(?P<id>[A-Za-z_][A-Za-z_0-9]*)|(?P<ws>\s+)|(?P<op>.)")

def lex_line(line, lang):
    kws, fns = (SQL_KW, SQL_FN) if lang == "sql" else (PY_KW, PY_FN)
    out = []
    for m in _regex(lang).finditer(line):
        kind, text = m.lastgroup, m.group()
        if kind == "id":
            low = text.lower() if lang == "sql" else text
            if low in kws:
                kind = "kw"
            elif low in fns or line[m.end():m.end() + 1] == "(":
                kind = "fn"
        elif kind == "ws":
            kind = "id"
        out.append((text, kind))
    return out

def highlight(code, lang):
    """code -> [[(text, cls), ...], ...] one list per line."""
    return [lex_line(line.rstrip("\n"), lang) for line in code.strip("\n").split("\n")]
