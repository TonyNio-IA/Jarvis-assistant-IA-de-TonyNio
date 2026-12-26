# -*- coding: utf-8 -*-
"""2.23 (lot 51) : aucun nom oublié dans le code (« threading » manquait : « est-ce que j'ai Internet » plantait),
texte des rappels gardé, « rappel … disque plein » reste un rappel."""
import builtins
import datetime
import glob
import os
import symtable
import sys
import bac_a_sable
import jarvis_quand as Q
RACINE = os.path.dirname(os.path.abspath(Q.__file__))
rates = 0


def ok(nom, vrai, detail=""):
    global rates
    rates += not vrai
    print(("  ok   " if vrai else "  RATE ") + nom + ("" if vrai else "  -> " + str(detail)[:300]))


# 1. chaque nom utilisé par une fonction existe : dans le fichier, ou dans Python
def noms_oublies(fichier):
    with open(fichier, encoding="utf-8-sig") as f:
        source = f.read()
    if "import *" in source or "globals()" in source:
        return []
    haut = symtable.symtable(source, fichier, "exec")
    connus = {s.get_name() for s in haut.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    connus |= set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__class__", "__spec__"}
    utilises = set()

    def voir(t):
        for s in t.get_symbols():
            if s.is_global() and s.is_assigned():
                connus.add(s.get_name())
            elif s.is_global() and s.is_referenced():
                utilises.add(s.get_name())
        for e in t.get_children():
            voir(e)
    voir(haut)
    return sorted(utilises - connus)


oublis = {os.path.basename(f): n for f in glob.glob(os.path.join(RACINE, "jarvis*.py")) for n in [noms_oublies(f)] if n}
ok("aucun nom oublié dans les fichiers de Jarvis", not oublis, oublis)

# 2. le texte d'un rappel n'est plus perdu
LUNDI = datetime.datetime(2026, 12, 21, 8, 0)
for phrase, texte, moment in (
        ("mets un rappel dans six minutes essai arrêt brutal", "essai arrêt brutal", LUNDI + datetime.timedelta(minutes=6)),
        ("mets un rappel dans dix minutes essai disque plein", "essai disque plein", LUNDI + datetime.timedelta(minutes=10)),
        ("mets un rappel demain à 9 heures dentiste", "dentiste", datetime.datetime(2026, 12, 22, 9)),
        ("mets un rappel pour demain à 9 heures rendez-vous dentiste", "rendez-vous dentiste", datetime.datetime(2026, 12, 22, 9)),
        ("rappel dentiste demain à 9 heures", "dentiste", datetime.datetime(2026, 12, 22, 9)),
        ("mets un rappel à 18 heures piscine des enfants", "piscine des enfants", datetime.datetime(2026, 12, 21, 18)),
        ("mets un rappel jeudi à 14 heures contrôle technique", "contrôle technique", datetime.datetime(2026, 12, 24, 14)),
        ("mets un rappel à 18 heures demain la piscine", "la piscine", datetime.datetime(2026, 12, 22, 18)),
        ("rappelle-moi dans une heure et quart de sortir le plat", "sortir le plat", LUNDI + datetime.timedelta(minutes=75)),
        ("mets un rappel dans une heure et 20 minutes", "", LUNDI + datetime.timedelta(minutes=80)),
        ("mets un rappel dans 10 minutes s'il te plaît", "", LUNDI + datetime.timedelta(minutes=10)),
        ("mets un rappel demain à 9 heures", "", datetime.datetime(2026, 12, 22, 9)),
        ("mets un rappel à 9 heures demain matin", "", datetime.datetime(2026, 12, 22, 9)),
        ("mets un rappel tous les lundis à 9 heures", "", None),
        ("mets un rappel à 9 heures tous les lundis poubelles", "poubelles", None)):
    q = Q.analyser(phrase, LUNDI)
    ok(phrase, q.texte == texte and (moment is None or q.moment == moment), q)

import jarvis_demandes175 as D
ok("un rappel n'est pas un disque plein", D.liberer_place("mets un rappel dans dix minutes essai disque plein") is None)
import jarvis_vouvoyer as V
for tu, vous in (("nettoies", "nettoyez"), ("appelles", "appelez"), ("achètes", "achetez"), ("répètes", "répétez"), ("jettes", "jetez"), ("oublies", "oubliez"), ("manges", "mangez")):
    ok(f"tu {tu}, vous {vous}", V._verbe_vous(tu) == vous, V._verbe_vous(tu))
# un fichier de mémoire tenu un instant (antivirus) : Jarvis réessaie au lieu de perdre le souvenir
import tempfile
from unittest.mock import patch
import jarvis_memoire as M
vrai, refus = os.replace, []


def tenu_un_instant(a, b):
    if len(refus) < 2:
        refus.append(1)
        raise PermissionError(13, "Accès refusé")
    return vrai(a, b)


with tempfile.TemporaryDirectory() as d, patch.object(os, "replace", tenu_un_instant):
    cible = os.path.join(d, "memoire.json")
    with open(cible, "w", encoding="utf-8") as f:
        f.write("{}")
    M._ecrire_ensemble([(cible, {"faits": ["gardé"]})])
    with open(cible, encoding="utf-8") as f:
        ok("mémoire tenue un instant : écrite quand même", "gardé" in f.read() and len(refus) == 2, refus)
print("TOUT EST BON" if not rates else f"{rates} RATÉ(S)")
sys.exit(1 if rates else 0)
