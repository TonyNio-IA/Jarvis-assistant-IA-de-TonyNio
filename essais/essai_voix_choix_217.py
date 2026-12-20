# -*- coding: utf-8 -*-
"""2.17 (objectif 15) : « parle avec une voix de femme » était pris pour « réponds à voix haute » (Jarvis répondait qu'il
parlait déjà). Le choix de voix est fait ; « réponds-moi à voix haute » garde sa réponse. Bac à sable (réglage de voix
remplacé par un témoin)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_reglages as R
VOIX = []
R._regler_voix = lambda voix=None, **k: VOIX.append(voix)
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del VOIX[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""

for p, v in (("parle avec une voix de femme", "denise"), ("réponds-moi avec une voix féminine", "denise"),
             ("parle-moi avec une voix d'homme", "henri")):
    r = dit(p)
    verifier(VOIX == [v], f"« {p} » → {v}", (VOIX, r))
for p in ("réponds-moi avec ta voix", "j'aimerais que tu me répondes à voix haute"):
    r = dit(p)
    verifier(not VOIX and "voix haute" in r, f"« {p} » : réponse « je parle déjà » gardée", (VOIX, r))
for phrase, voix in (("6. Prends une voix d'homme.", "henri"), ("2. Prends une voix de femme.", "denise")):
    rep = dit(phrase)
    verifier(VOIX == [voix], "numéro parasite et commande explicite", (VOIX,rep))
for phrase in ("6. Ne prends pas une voix de femme", "6. Elle prend une voix de femme"):
    dit(phrase)
    verifier(not VOIX, "aucun changement hors commande")
import jarvis_caractere as K
from unittest.mock import patch
with patch.object(K, "actif", return_value=True), patch.object(K, "_enfant", return_value=False), patch.object(K,"niveau",return_value=2):
    for perso in ("henri","denise"):
        for vouvoie in (False,True):
            with patch.object(K,"personnage",return_value=perso), patch.object(K,"vouvoie",return_value=vouvoie):
                rep=dit("Je n'ai pas envie de travailler aujourd'hui, motive-moi avec un peu d'humour.")
                verifier(bool(rep) and (("vous" if vouvoie else "tu") in rep.lower().split()), perso+" registre",rep)
                verifier(("ensemble" in rep) == (perso=="denise") and bool(rep), perso+" ton",rep)
                rep2=dit("Service, je n'ai pas envie de travailler aujourd'hui, motive moi avec un peu d'humour.")
                verifier(bool(rep2) and ("ensemble" in rep2)==(perso=="denise"), "vocatif mal transcrit",rep2)
                for degré in ("beaucoup d'humour", "une touche d'humour", "plein d'humour"):
                    rep3=dit("Jarvis, je n'ai pas envie de travailler aujourd'hui, motive-moi avec "+degré+".")
                    verifier(bool(rep3) and ("ensemble" in rep3)==(perso=="denise") and ("vous" if vouvoie else "tu") in rep3.lower().split(), perso+" "+degré,rep3)
                verifier(not VOIX,"sans changer la voix")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
