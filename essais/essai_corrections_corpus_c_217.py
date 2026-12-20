# -*- coding: utf-8 -*-
"""2.17 (objectif 20) : manques révélés par le corpus C, vérifiés ici avec D'AUTRES phrases (le corpus C reste réservé à la
mesure). Bac à sable : programmes, volume et réseau remplacés ; rien n'est fait sur le PC."""
import contextlib, io, os, socket, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_local as L
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p]) or ""
    return r, c.DERNIER_MODULE.get("nom", "")

for p in ("donne-moi la température du GPU", "combien de degrés pour le processeur"):
    r, m = dit(p)
    verifier("météo" not in r and "degrés" not in r.lower().replace("combien de degrés", "") or "puce" in r or "température" in r,
             f"« {p} » : pas la météo", (m, r))
    verifier(m != "local", f"« {p} » : pas le module météo", m)
r, m = dit("quelle température fera-t-il demain")
verifier(m == "local", "« quelle température fera-t-il demain » : toujours la météo", (m, r))
for p, attendu in (("pousse un peu le volume", "Volume à"), ("redonne du son", "remis")):
    r, m = dit(p)
    verifier(attendu in r, f"« {p} »", (m, r))
# la personnalité peut ajouter le prénom devant (« TonyNio, il est 6 heures ») : on cherche « il est <nombre> heure »
import re as _re
from unittest.mock import patch as modifier_horloge
import jarvis_commandes_base as base_heure
import time as horloge_systeme
for p in ("vous avez l'heure", "tu aurais l'heure s'il te plaît"):
    for h, minute, attendu in ((0, 7, "il est minuit 7"), (12, 0, "il est midi"), (16, 8, "il est 16 heures 8")):
        with modifier_horloge.object(base_heure, "time", wraps=horloge_systeme) as horloge:
            horloge.localtime.return_value = horloge_systeme.struct_time((2026, 12, 20, h, minute, 0, 6, 354, -1))
            r, m = dit(p)
        verifier(attendu in r.casefold(), f"« {p} » : {attendu}", r)
r, m = dit("tu as l'heure du rendez-vous")
verifier(not _re.search(r"\bil est (?:\d+ heure|midi\b|minuit\b)", r, _re.I), "« tu as l'heure du rendez-vous » : pas l'heure actuelle", (m, r))
r, m = dit("capture cette fenêtre")
verifier(m == "capture", "« capture cette fenêtre » : capture (tout l'écran, dit honnêtement)", (m, r))
src = open(os.path.join(RACINE, "jarvis_commandes_base.py"), encoding="utf-8").read()
verifier("Je ne sais pas encore capturer une seule fenêtre" in src, "la réponse dit que c'est tout l'écran")
for p in ("ma connexion ne fonctionne pas", "le wi-fi est en panne"):
    r, m = dit(p)
    verifier(m == "local" and "Internet" in r, f"« {p} » → vérification de la connexion", (m, r))
r, m = dit("active le wifi")
verifier(m != "local", "« active le wifi » reste un réglage (pas une vérification)", (m, r))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
