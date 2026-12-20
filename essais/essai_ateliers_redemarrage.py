# -*- coding: utf-8 -*-
"""Un atelier en cours survit à un redémarrage de Jarvis, et un atelier arrêté ne revient pas.
Dans le bac à sable : le vrai fichier des ateliers en cours n'est ni lu ni écrit."""
import importlib, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_ateliers as a
assert Path(a.FICHIER_EN_COURS).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve()), "chemin hors du bac à sable"
_notes = []


def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print("OK   " if cond else "RATÉ", nom, "" if cond else repr(detail)[:200])


d = os.path.join(b.DOSSIER, "ateliers_essai"); p = {"id": "essai_redemarrage", "enfant": True, "prenom": ""}
r = a.traiter("on fait de la dictée", p, d)
verifier("la dictée démarre", bool((r or {}).get("reponse")) and a.en_cours("essai_redemarrage"), r)
a = importlib.reload(a)                       # comme un redémarrage de Jarvis
verifier("reprise après redémarrage", a.en_cours("essai_redemarrage"))
r2 = a.traiter("chat", p, d)
verifier("la réponse de l'enfant est traitée", bool((r2 or {}).get("reponse")), r2)
a.arreter("essai_redemarrage"); a = importlib.reload(a)
verifier("après l'arrêt, rien ne revient", not a.en_cours("essai_redemarrage"))
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
