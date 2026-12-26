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

import datetime
_h = datetime.datetime.now().hour                    # l'essai ne dépend plus de l'heure où il tourne
_soir = "vers 20 heures" if _h < 20 else "vers 23 heures"
for demande, heure, attendu in (("rappelle-moi demain d'appeler maman", "à 9 heures", "appeler maman"),
                                ("rappelle-moi demain d'appeler maman", "9h30", "appeler maman"),
                                # inédites
                                ("rappelle-moi ce soir de sortir la poubelle", _soir, "sortir la poubelle"),
                                ("Jarvis, préviens-moi demain de payer la cantine", "midi", "payer la cantine")):
    if "ce soir" in demande and _h >= 23:
        continue
    q = dit(demande)
    r = dit(heure)
    verifier("à quelle heure" in q.lower() and "noté" in r and attendu in dernier(),
             f"« {demande} » puis « {heure} »", (q, r, dernier()))
avant = len(c._lire_rappels())
q = dit("rappelle-moi demain d'appeler maman")
r = dit("ouvre youtube")
verifier(len(c._lire_rappels()) == avant and "YouTube" in r, "autre demande au lieu de l'heure : pas de rappel, la demande est faite",
         (len(c._lire_rappels()), r))
r = dit("rappelle-moi demain à 9h30 d'appeler maman")
verifier("noté" in r and dernier() == "Rappel : appeler maman.", "« à 9h30 d'appeler maman » garde son texte", dernier())
for p in ("appelle maman", "téléphone à mon frère", "appelle Pierre sur WhatsApp"):
    r = dit(p)
    verifier("pas passer d'appel" in r, f"« {p} » : limite dite honnêtement", r)
for p in ("appelle-moi Tony",):
    verifier("pas passer d'appel" not in dit(p), f"« {p} » n'est pas un appel")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
