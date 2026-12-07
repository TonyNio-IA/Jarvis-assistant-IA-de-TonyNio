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


def _valeur(mots):
    """Valeur d'une suite de mots-nombres (déjà découpés), ou None si elle n'a pas de sens."""
    total, courant = 0, 0
    i = 0
    while i < len(mots):
        m = mots[i]
        if m == "et":
            i += 1
            continue
        if m in ("quatre", ) and i + 1 < len(mots) and mots[i + 1] in ("vingt", "vingts"):
            courant += 80
            i += 2
            continue
        if m in ("quatre-vingt", "quatre-vingts"):
            courant += 80
        elif m in _UNITES:
            courant += _UNITES[m]
        elif m in _DIZAINES:
            courant += _DIZAINES[m]
        elif m in ("cent", "cents"):
            courant = (courant or 1) * 100
        elif m == "mille":
            total += (courant or 1) * 1000
            courant = 0
        else:
            return None
        i += 1
    return total + courant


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


def convertir(texte):
    def remplacer(m):
        brut = m.group(0)
        mots = _decouper(brut)
        if len(mots) == 1 and mots[0] in _SEUL_INTERDIT:
            return brut
        valeur = _valeur(mots)
        if valeur is None:
            return brut
        return str(valeur)
    texte = _SPAN.sub(remplacer, texte or "")
    # « un point 83 » (un numéro de version) -> « 1.83 »
    return re.sub(r"\b(\d+|un) (?:point|virgule) (\d+)\b", lambda m: ("1" if m.group(1) == "un" else m.group(1))
                  + ("." if "point" in m.group(0) else ",") + m.group(2), texte)


if __name__ == "__main__":
    for x in ("Quel âge a une personne née le trois mars mille neuf cent quatre-vingt-dix?", "le tiers de trente",
              "mon fils est né le quatre décembre deux mille dix-huit", "mets une vidéo", "un PC neuf",
              "un point quatre-vingt-trois", "combien font cent dollars en euros", "soixante et onze",
              "Mais France deux sur la télé", "dans vingt-cinq minutes", "deux mille vingt-huit", "quatre-vingt-dix-sept"):
        print(x, "->", convertir(x))
