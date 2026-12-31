"""Deterministic local expansion. Only enabled by an explicit mapping mode."""
from itertools import permutations
import re
from snakelens.audit.analysis import pattern, norm

PAIRS = {"child":"children", "person":"people", "analysis":"analyses",
         "axis":"axes", "tooth":"teeth", "knife":"knives", "shelf":"shelves",
         "basis":"bases", "foot":"feet", "matrix":"matrices",
         "valve":"valves", "case":"cases", "bus":"buses", "gas":"gases"}
FIXED = {"glass","series","species","equipment","steel","news","water","stainless","aluminum"}

def forms(word):
    if word in FIXED or len(word)<3:
        return []
    if word in PAIRS:
        return [PAIRS[word]]
    if word in PAIRS.values():
        return [next(k for k,v in PAIRS.items() if v==word)]
    if re.search(r"[^aeiou]ies$",word):
        return [word[:-3]+"y"]
    if re.search(r"(ss|ch|sh|x|zz)es$",word):
        return [word[:-2]]
    if re.search(r"(ss|ch|sh|x|zz)$",word):
        return [word+"es"]
    if word.endswith(("us","is")):
        return []
    if word.endswith("s"):
        return [word[:-1]]
    if re.search(r"[^aeiou]y$",word):
        return [word[:-1]+"ies"]
    return [word+"s"]


def expand(term, mode, config):
    key = norm(term)
    out = []
    if mode in ("词形","本地增强") and re.fullmatch("[a-z]+(?: [a-z]+)*",key):
        prefix,_,last = key.rpartition(" ")
        out.extend(pattern(prefix+" "+w) for w in forms(last))
    if mode in ("短语","本地增强"):
        parts = re.split(r"[\s‐‑–—_/-]+",key)
        if len(parts)>1 and all(parts):
            out.append(pattern(" ".join(parts)).replace(r"\s+",r"[\s‐‑–—_/-]+"))
    if mode in ("行业","本地增强"):
        for label, aliases in config.get("行业词典",{}).items():
            if norm(label)==key:
                out.extend(pattern(v) for v in aliases if v.strip())
    if mode=="乱序":
        words = key.split()
        if 2<=len(words)<=4 and all(w.isalpha() for w in words):
            out.extend(pattern(" ".join(seq)) for seq in permutations(words) if list(seq)!=words)
    if mode=="型号" and re.fullmatch(r"[a-z]{1,8}[- ]?\d{2,8}[a-z]?",key):
        code = re.sub("[- ]","",key)
        a,b = re.fullmatch(r"([a-z]+)(\d+[a-z]?)",code).groups()
        out.append(r"(?<![a-z0-9_])"+a+r"[- ‑]?"+b+r"(?![a-z0-9_]|[-.]\d)")
    return list(dict.fromkeys(out))
