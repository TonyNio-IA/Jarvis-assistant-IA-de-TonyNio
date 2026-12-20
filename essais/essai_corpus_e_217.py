# -*- coding: utf-8 -*-
"""2.17 (objectif 1, corpus E) : demandes simples dites autrement qui partaient à l'IA ou au mauvais module.
L'heure (« par hasard », « tu pourrais me dire »), le volume au quart / aux trois quarts, « la machine » (jamais la
machine à laver), « en mode veille », la calculette, « c'est quoi le code du garage » (seulement ce qui a été retenu),
la liste de courses « au supermarché », « envoie un peu de musique », la date de demain, « j'aimerais aller sur
YouTube », « ouvre le site de Météo-France » (le site, pas la vigilance), toutes les fenêtres, le plein écran, le nom.
Bac à sable (aucune action réelle, pas de réseau), données dans un dossier provisoire, faits FICTIFS."""
import contextlib, io, os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_memoire as M
from unittest.mock import patch
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

def module():
    return c.DERNIER_MODULE.get("nom")

verifier(os.path.abspath(M.FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "mémoire dans un dossier provisoire", M.FICHIER)

from unittest.mock import patch as modifier_horloge
import jarvis_commandes_base as base_heure
import time as horloge_systeme
for p in ("t'aurais l'heure par hasard", "tu pourrais me dire l'heure", "pourriez-vous me dire l'heure s'il vous plaît"):
    for h, minute, attendu in ((0, 7, "il est minuit 7"), (12, 0, "il est midi"), (16, 8, "il est 16 heures 8")):
        with modifier_horloge.object(base_heure, "time", wraps=horloge_systeme) as horloge:
            horloge.localtime.return_value = horloge_systeme.struct_time((2026, 12, 20, h, minute, 0, 6, 354, -1))
            r = dit(p)
        verifier(attendu in r.casefold(), f"« {p} » : {attendu}", r)
r = dit("tu pourrais me dire l'heure du match")
verifier(not re.search(r"\bil est (?:\d|midi\b|minuit\b)", r, re.I), "« l'heure du match » : pas l'heure qu'il est", r)

for p, valeur in (("mets le volume au quart", "25"), ("mets le son aux trois quarts", "75"), ("mets le volume à moitié", "50")):
    r = dit(p)
    verifier(module() == "volume" and valeur in r, f"« {p} » : {valeur} %", (module(), r))

for p, mot in (("tu peux éteindre la machine", "éteindre"), ("passe l'ordinateur en mode veille stp", "veille"),
               ("redémarre la machine", "redémarrer")):
    with patch("jarvis_personnalite.reglages", return_value=dict(vous=False)):
        r = dit(p)
        verifier(mot in r and "Dis oui" in r, f"« {p} » : {mot}, après confirmation", r)
    with patch("jarvis_personnalite.reglages", return_value=dict(vous=True)):
        r = dit(p)
        verifier(mot in r and "Dites oui" in r, f"« {p} » : {mot}, après confirmation (vous)", r)
for p in ("éteins la machine à laver", "relance la machine à café"):
    r = dit(p)
    verifier("ordinateur" not in r, f"« {p} » : jamais l'ordinateur", r)

dit("j'ai besoin de la calculette")
verifier(module() == "ouvrir", "« j'ai besoin de la calculette » : la calculatrice", module())
r = dit("j'ai besoin de toi")
verifier(module() != "ouvrir", "« j'ai besoin de toi » : rien à ouvrir", (module(), r))

dit("retiens que le code du portillon est 5807")
dit("retiens que le code postal de mamie est 31000")
r = dit("c'est quoi le code du portillon")
verifier("5807" in r and "31000" not in r, "« c'est quoi le code du portillon » : le bon souvenir seulement", r)
r = dit("quel est le code du coffre")
verifier("5807" not in r and "31000" not in r, "code jamais retenu : rien d'inventé", r)

dit("vide la liste de courses")
dit("ajoute des tomates à la liste de courses")
for p in ("qu'est-ce qu'il me faut au supermarché", "il nous faut quoi pour les courses"):
    r = dit(p)
    verifier("tomates" in r, f"« {p} » : la liste de courses", r)

dit("envoie un peu de musique")
verifier(module() == "musique", "« envoie un peu de musique » : la musique", module())
r = dit("envoie la musique à Paul")
verifier(module() != "musique", "« envoie la musique à Paul » : pas lancé ici", (module(), r))

r = dit("c'est quoi la date de demain")
verifier(r.startswith("Demain, nous serons le"), "« c'est quoi la date de demain »", r)

for p, site in (("j'aimerais aller sur youtube", "YouTube"), ("je voudrais aller sur netflix", "Netflix")):
    r = dit(p)
    verifier(site.lower() in r.lower(), f"« {p} » : {site}", r)
r = dit("je voudrais aller sur mars")
verifier(module() not in ("ouvrir", "site"), "« je voudrais aller sur Mars » : pas un site", (module(), r))

for p in ("ouvre le site de météo france", "va sur météo france"):
    r = dit(p)
    verifier("site" in r.lower() and module() == "site", f"« {p} » : le site", (module(), r))
dit("y a-t-il une vigilance météo france")
verifier(module() == "vigilance", "« vigilance Météo-France » : toujours la vigilance", module())

for p in ("cache toutes les fenêtres", "réduis toutes les fenêtres", "réduis mes fenêtres"):
    r = dit(p)
    # (le bac ne montre pas le bureau : on vérifie que la demande va aux fenêtres et n'en réduit pas une seule)
    verifier(module() == "fenetres" and "Je réduis" not in r, f"« {p} » : le bureau", (module(), r))
dit("fais prendre tout l'écran à cette fenêtre")
verifier(module() == "fenetres", "« fais prendre tout l'écran à cette fenêtre » : agrandir", module())

r = dit("tu t'appelles comment déjà")
verifier("Jarvis" in r, "« tu t'appelles comment déjà »", r)

print(f"\n{sum(ok)}/{len(ok)} vérifications réussies.")
sys.exit(0 if all(ok) else 1)
