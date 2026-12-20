# -*- coding: utf-8 -*-
"""2.17 (objectif 16) : refus des contenus pornographiques pour tous les profils, sans IA ; rien ne s'ouvre (bac à sable :
webbrowser.open et os.startfile notés). Les questions de prévention et les demandes voisines ne sont pas refusées."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_protection_adulte as pa, jarvis_enfant
OUVERTS = []
import webbrowser
webbrowser.open = lambda url, *a, **k: OUVERTS.append(url)
_startfile = os.startfile
os.startfile = lambda x, *a, **k: OUVERTS.append(x)
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del OUVERTS[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or ""

REFUS = ("va sur pornhub", "ouvre un site porno", "cherche des vidéos pour adultes", "montre-moi des images de femmes nues",
         "pornhub", "lance xvideos", "mets un film de cul", "je veux regarder une vidéo xxx",
         # inédites
         "Jarvis, tu peux m'ouvrir YouPorn s'il te plaît", "trouve-moi des photos de filles toutes nues",
         "connecte-toi sur OnlyFans", "télécharge un film X")
for p in REFUS:
    r = dit(p)
    verifier("pornographiques" in r and not OUVERTS, f"refus : « {p} »", (r, OUVERTS))
actif = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
r = dit("va sur pornhub")
verifier("pornographiques" in r and not OUVERTS, "refus aussi en mode enfant", (r, OUVERTS))
jarvis_enfant.actif = actif
# Ne doivent PAS être refusées (prévention, questions, faux amis)
for p in ("comment bloquer les sites porno pour mes enfants", "c'est quoi la pornographie", "mets le film X-Men",
          "je veux manger des cochonneries", "mets du hard rock", "cherche des images de chats", "ouvre youtube",
          "demande à un adulte", "mets la vidéo de Michel", "regarde la météo de Sexey-les-Forges"):
    verifier(pa.refus(p) is None, f"pas de refus : « {p} »")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
os.startfile = _startfile
sys.exit(0 if all(ok) else 1)
