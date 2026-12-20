# -*- coding: utf-8 -*-
"""Essai du circuit complet commande_instantanee (comme quand on parle a Jarvis)."""
import datetime, os, re, sys, io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import jarvis_commandes as c

JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
AUJ = datetime.date.today()


def jour(*dates):
    """Le nom du jour attendu (plusieurs années possibles quand la phrase n'en dit pas)."""
    return r"\b(?:" + "|".join(JOURS[d.weekday()] for d in dates) + r")\b"


D = datetime.date
QUATORZE = [D(a, 7, 14) for a in (AUJ.year - 1, AUJ.year, AUJ.year + 1)]
PHRASES = [                                   # (phrase, ce que la réponse doit contenir)
    ("racine carrée de deux", r"1,41"), ("Racine carrée de 2.", r"1,41"), ("la racine carrée de deux", r"1,41"),
    ("racine carré de deux", r"1,41"), ("quelle est la racine carrée de deux", r"1,41"), ("racine carrée de seize", r"\b4\b"),
    ("quel jour était le premier janvier deux mille", jour(D(2000, 1, 1))), ("Quel jour était le 1er janvier 2000 ?", jour(D(2000, 1, 1))),
    ("quel jour était le quatorze juillet mille sept cent quatre-vingt-neuf", jour(D(1789, 7, 14))),
    ("quel jour sera le 25 décembre 2030", jour(D(2030, 12, 25))),
    ("quel jour est le 14 juillet", jour(*QUATORZE) + r"|aujourd'hui"), ("quel jour sommes-nous", jour(AUJ)),
    ("quel jour était hier", jour(AUJ - datetime.timedelta(days=1))), ("combien de jours a février deux mille dix-huit", r"\b28\b"),
    ("combien de jours dans un février de 2018", r"\b28\b"), ("combien de jours dans février deux mille vingt-quatre", r"\b29\b"),
]
_notes = []
for p, attendu in PHRASES:
    try:
        r = c.commande_instantanee([p])
    except Exception as e:
        r = "ERREUR %s: %s" % (type(e).__name__, e)
    _notes.append(not str(r).startswith("ERREUR") and bool(re.search(attendu, str(r or ""))))
    print("%-5s%-70s -> %r" % ("OK" if _notes[-1] else "RATÉ", p, r))
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
