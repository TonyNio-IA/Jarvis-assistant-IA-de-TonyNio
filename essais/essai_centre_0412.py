# -*- coding: utf-8 -*-
"""Essai (04/12/2026, vu dans le Centre de contrôle) : « mets-toi en pause » / « mets tout en standby » remettent Jarvis
en veille (PC 4c2f22), et « ouvre GML » est Gmail (PC 0b1577). Rien n'est ouvert : seules les règles sont vérifiées."""
import os
import re
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_centre_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


import jarvis_comprendre as C

for p in ("mets-toi en pause", "mets toi en pause.", "jarvis, mets-toi en pause", "mets-toi en veille", "mets tout en standby.",
          "mets tout en stand-by", "mets-toi en stand by", "mettez-vous en veille", "mets-toi en mode veille", "va dormir"):
    r = C.dors(p)
    verifie(f"« {p} » : Jarvis se met en veille", bool(r) and "veille" in r and C.prendre_veille(), str(r))
for p in ("mets en pause", "mets la musique en pause", "mets la vidéo en pause", "mets tout en ordre", "mets le pc en veille",
          "mets la télé en veille", "quelle heure est-il"):
    verifie(f"« {p} » : pas pour la veille de Jarvis", C.dors(p) is None)
source = open(os.path.join(RACINE, "jarvis_commandes.py"), encoding="utf-8").read()
debut = source.index("chaine = (")
verifie("regardé en tête des commandes", source.index('("dors", lambda: __import__("jarvis_comprendre").dors(t))', debut)
        < source.index('("proche",', debut))
base = open(os.path.join(RACINE, "jarvis_commandes_base.py"), encoding="utf-8").read()
m = re.search(r'\(r"([^"]*)", "Gmail", "https://mail\.google\.com"\)', base)
motif = re.compile(r"\b(?:" + (m.group(1) if m else "x^") + r")\b")
for p in ("gmail", "gml", "g mail", "g m l"):
    verifie(f"« {p} » : Gmail", bool(motif.search(p)))
for p in ("html", "gmal du bas", "xml"):
    verifie(f"« {p} » : pas Gmail", not motif.search(p))

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
sys.exit(1 if rates else 0)
