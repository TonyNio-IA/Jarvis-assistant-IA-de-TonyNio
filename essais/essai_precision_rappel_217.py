# -*- coding: utf-8 -*-
"""2.17 : « rappelle-moi demain d'appeler maman » (sans heure) partait à l'IA : Jarvis demande l'heure, puis enregistre le
rappel complet. « à 9h30 d'appeler maman » perdait le texte du rappel. « appelle maman » : limite dite honnêtement.
Bac à sable : rappels dans un dossier provisoire, rien d'envoyé."""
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

def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""

def dernier():
    r = c._lire_rappels()
    return r[-1].get("message", "") if r else ""
for p, action in (("fais-moi penser à acheter du pain","acheter du pain"),("rappelle-moi de partir à Paris","partir à paris"),("rappelle-moi d'appeler maman","appeler maman")):
    avant = len(c._lire_rappels())
    q = dit(p)
    verifier("quelle heure" in q and len(c._lire_rappels())==avant,p,q)
    r = dit("à 9 heures")
    verifier(len(c._lire_rappels())==avant+1 and action in dernier().lower(),action,r)
for autre in ("ouvre youtube", "non", "quelle heure est-il", "annule", None):
    avant = len(c._lire_rappels())
    dit("rappelle-moi demain de payer la cantine")
    if autre:
        dit(autre)
    else:
        import jarvis_contexte
        jarvis_contexte.nouvelle_conversation()
    dit("9h30")
    verifier(len(c._lire_rappels())==avant,str(autre))
for p in ("rappelle-moi le nom de mon frère","rappelle-moi d'où je viens","rappelle-moi de rien","ne me rappelle pas de partir"):
    verifier("quelle heure" not in dit(p),p)
print(sum(ok),len(ok))
sys.exit(0 if all(ok) else 1)
