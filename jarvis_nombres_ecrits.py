# -*- coding: utf-8 -*-
"""JARVIS - nombres écrits en lettres -> chiffres (07/12/2026).

Parakeet écrit souvent les nombres en lettres (« le trois mars mille neuf cent quatre-vingt-dix », « le tiers de trente »),
alors que les commandes de Jarvis attendent des chiffres (Whisper les écrivait en chiffres). Ce module les convertit :
« trois mars mille neuf cent quatre-vingt-dix » -> « 3 mars 1990 ». « un » et « une » seuls restent des articles
(« mets une vidéo »), et « neuf » seul reste un adjectif possible (« un PC neuf »)."""
import re

_UNITES = {"zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
           "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
           "seize": 16}
_DIZAINES = {"vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60}
_MOTS = set(_UNITES) | set(_DIZAINES) | {"cent", "cents", "mille", "quatre-vingt", "quatre-vingts", "et"}
_SEUL_INTERDIT = {"un", "une", "neuf", "et"}          # seuls, ce sont (souvent) des mots ordinaires
_SPAN = re.compile(r"\b(?:" + "|".join(sorted((re.escape(m) for m in _MOTS if m != "et"), key=len, reverse=True))
                   + r")(?:[\s-]+(?:et[\s-]+)?(?:" + "|".join(sorted((re.escape(m) for m in _MOTS if m != "et"),
                                                                        key=len, reverse=True)) + r"))*\b", re.I)


def _decouper(texte):
    mots = []
    for morceau in re.split(r"[\s]+", texte.lower()):
        if morceau.startswith("quatre-vingt"):
            reste = morceau[len("quatre-vingt"):].lstrip("s").lstrip("-")
            mots.append("quatre-vingt")
            mots.extend(x for x in reste.split("-") if x)
        else:
            mots.extend(x for x in morceau.split("-") if x)
    return mots


# 2.23 (n° 240) : UN nombre à la fois, avec la vraie grammaire. Avant, deux nombres dits à la suite étaient additionnés :
# « zéro six douze trente-quatre » devenait 52, « un et deux » devenait 3.
_D = dict(_DIZAINES)
_D.update({"septante": 70, "huitante": 80, "octante": 80, "nonante": 90})
_U = _UNITES
_MOTS_NOMBRE = set(_U) | set(_D) | {"cent", "cents", "mille", "quatre-vingt", "quatre-vingts"}
_ALT = "|".join(sorted((re.escape(m) for m in _MOTS_NOMBRE), key=len, reverse=True))
_SUITE = re.compile(rf"\b(?:{_ALT})(?:[\s-]+(?:et[\s-]+)?(?:{_ALT}))*\b", re.I)
def _lire99(m, i):
    """Un nombre de 0 a 99 a partir de i : (valeur, suivant) ou None."""
    if i >= len(m): return None
    if m[i] == "quatre-vingt" or (m[i] == "quatre" and i + 1 < len(m) and m[i + 1] in ("vingt", "vingts")):
        i += 1 if m[i] == "quatre-vingt" else 2; base = 80
    elif m[i] in _D: base = _D[m[i]]; i += 1
    elif m[i] in _U:
        v = _U[m[i]]; i += 1
        if v == 10 and i < len(m) and _U.get(m[i]) in (7, 8, 9): return 10 + _U[m[i]], i + 1
        return v, i
    else: return None
    j = i + 1 if i < len(m) and m[i] == "et" else i
    if j < len(m) and m[j] in _U:
        v = _U[m[j]]; ok = 1 <= v <= 9 or (base in (60, 80) and 10 <= v <= 16)
        if j > i and v not in ((1, 11) if base == 60 else (1,)): ok = False      # « et » : seulement vingt et un, soixante et onze
        if ok:
            if v == 10 and j + 1 < len(m) and _U.get(m[j + 1]) in (7, 8, 9): return base + 10 + _U[m[j + 1]], j + 2
            return base + v, j + 1
    return base, i
def _lire999(m, i):
    if i < len(m) and m[i] in ("cent", "cents"): c, i = 100, i + 1
    else:
        r = _lire99(m, i)
        if not r: return None
        if 2 <= r[0] <= 9 and r[1] < len(m) and m[r[1]] in ("cent", "cents"): c, i = r[0] * 100, r[1] + 1
        else: return r
    r = _lire99(m, i) if i < len(m) and m[i] != "et" and m[i] not in ("zéro", "zero") else None
    if r and not (r[1] < len(m) and m[r[1]] in ("cent", "cents")): return c + r[0], r[1]
    return c, i
def _lire(m, i):
    if m[i] == "mille": v, i = 1000, i + 1
    else:
        r = _lire999(m, i)
        if not r: return None
        if r[0] >= 2 and r[1] < len(m) and m[r[1]] == "mille": v, i = r[0] * 1000, r[1] + 1
        else: return r
    r = _lire999(m, i) if i < len(m) and m[i] != "et" and m[i] not in ("zéro", "zero") else None
    return (v + r[0], r[1]) if r else (v, i)
def convertir(texte):
    def rempl(x):
        brut = x.group(0); m = _decouper(brut)
        if len(m) == 1 and m[0] in _SEUL_INTERDIT: return brut
        s, i, nb = [], 0, 0
        while i < len(m):
            if m[i] == "et": s.append("et"); i += 1; continue
            r = _lire(m, i)
            if not r: return brut
            s.append(str(r[0])); i = r[1]; nb += 1
        t = " ".join(s)
        return re.sub(r"\b0 (\d) (\d\d) (\d\d) (\d\d) (\d\d)\b", r"0\1 \2 \3 \4 \5", t)
    t = _SUITE.sub(rempl, texte or "")
    return re.sub(r"\b(\d+|un) (?:point|virgule) (\d+)\b", lambda m: ("1" if m.group(1) == "un" else m.group(1)) + ("." if "point" in m.group(0) else ",") + m.group(2), t)


if __name__ == "__main__":
    for x in ("Quel âge a une personne née le trois mars mille neuf cent quatre-vingt-dix?", "le tiers de trente",
              "mon fils est né le quatre décembre deux mille dix-huit", "mets une vidéo", "un PC neuf",
              "un point quatre-vingt-trois", "combien font cent dollars en euros", "soixante et onze",
              "Mais France deux sur la télé", "dans vingt-cinq minutes", "deux mille vingt-huit", "quatre-vingt-dix-sept"):
        print(x, "->", convertir(x))
