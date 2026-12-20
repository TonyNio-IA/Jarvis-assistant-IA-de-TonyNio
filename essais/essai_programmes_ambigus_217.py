# -*- coding: utf-8 -*-
"""2.17 (objectif 8) : plusieurs programmes portent le nom demandé (« ouvre python » : Python 3.14 et 3.15) : Jarvis ne
devine pas, mais ne dit plus « introuvable » : il les nomme et demande lequel. Un seul : il l'ouvre (inchangé).
Bac à sable (rien n'est ouvert), menu Démarrer FICTIF."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

MENU = {"zorbapy 3 14 64 bit": ("Zorbapy 3.14 (64-bit)", r"C:\fictif\z314.lnk"),
        "zorbapy 3 15 64 bit": ("Zorbapy 3.15 (64-bit)", r"C:\fictif\z315.lnk"),
        "idle zorbapy 3 15 64 bit": ("IDLE Zorbapy 3.15 (64-bit)", r"C:\fictif\idle.lnk"),
        "kalimux studio": ("Kalimux Studio", r"C:\fictif\kali.lnk"),
        "plume cmd": ("Plume CMD", r"C:\fictif\p1.lnk"), "plume gui": ("Plume GUI", r"C:\fictif\p2.lnk"),
        "plume bash": ("Plume Bash", r"C:\fictif\p3.lnk"), "plume aide": ("Plume aide", r"C:\fictif\p4.lnk"),
        "plume web": ("Plume web", r"C:\fictif\p5.lnk"), "plume docs": ("Plume docs", r"C:\fictif\p6.lnk")}
c._menu_demarrer = lambda *a, **k: dict(MENU)
c._application_windows = lambda *a, **k: None
c._programme_sans_raccourci = lambda *a, **k: None
ouverts = []
c.os.startfile = lambda chemin, *a, **k: ouverts.append(chemin)
# applications déjà ouvertes par le passé : une seule, fictive, au nom court (« Imou » faisait ouvrir « kalimux »)
import tempfile
_lnk = os.path.join(tempfile.mkdtemp(prefix="essai-ambigus-"), "Imou.lnk")
open(_lnk, "w").close()
c.applications_connues = lambda: {"Imou": {"chemin": _lnk}}

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

r = dit("ouvre zorbapy")
verifier("plusieurs" in r and "Zorbapy 3.14" in r and "Zorbapy 3.15" in r and not ouverts,
         "« ouvre zorbapy » : les deux nommés, rien ouvert", (r, ouverts))
verifier(r.index("Zorbapy 3.14") < r.index("IDLE") if "IDLE" in r else True, "ceux qui commencent par le nom d'abord", r)
r = dit("ouvre zorbapy 3.15")
verifier(ouverts and ouverts[-1].endswith("z315.lnk"), "« ouvre zorbapy 3.15 » : celui-là", (r, ouverts))
del ouverts[:]
r = dit("ouvre kalimux")
verifier(ouverts and ouverts[-1].endswith("kali.lnk"), "un seul programme : ouvert comme avant", (r, ouverts))
del ouverts[:]
r = dit("ouvre plume")
verifier("plusieurs" not in r and not ouverts, "trop de programmes (6) : pas de liste interminable, rien ouvert", (r, ouverts))
r = dit("ouvre zorglub")
verifier("ne trouve pas" in r and not ouverts, "nom inconnu : toujours introuvable", r)
del ouverts[:]
r = dit("ouvre immo")
verifier(ouverts == [_lnk], "« ouvre immo » (mal entendu) : Imou, comme avant", (r, ouverts))
verifier(c._candidats_ambigus("ab", MENU) == [], "mot trop court : jamais de liste")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
