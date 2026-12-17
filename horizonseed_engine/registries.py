"""Exact registries. No runtime Unicode category dependence."""
IGNORABLE = frozenset({"\u0007", "\u0008", "\u200b"})
WHITESPACE = frozenset(chr(c) for c in (
    0x0009,0x000A,0x000B,0x000C,0x000D,0x0020,0x0085,0x00A0,0x1680,
    0x2000,0x2001,0x2002,0x2003,0x2004,0x2005,0x2006,0x2007,0x2008,
    0x2009,0x200A,0x2028,0x2029,0x202F,0x205F,0x3000))
FOLD = {"\u2018":"'","\u2019":"'","\u201c":'"',"\u201d":'"',"\u2013":"-","\u2014":"-"}

def drop_ignorables(s): return "".join(c for c in s if c not in IGNORABLE)
def collapse(s):
    out=[]; in_ws=False
    for c in s:
        if c in WHITESPACE:
            if not in_ws: out.append(" ")
            in_ws=True
        else:
            out.append(c); in_ws=False
    return "".join(out)
def trim(s):
    a,b=0,len(s)
    while a<b and s[a] in WHITESPACE: a+=1
    while b>a and s[b-1] in WHITESPACE: b-=1
    return s[a:b]
def fold(s): return "".join(FOLD.get(c,c) for c in s)
def normalise(s, fold_punct=True):
    """drop ignorables -> collapse ws -> trim -> optional fold. Idempotent."""
    r=trim(collapse(drop_ignorables(s)))
    return fold(r) if fold_punct else r
def normalised_length(s): return len(normalise(s, fold_punct=False))
