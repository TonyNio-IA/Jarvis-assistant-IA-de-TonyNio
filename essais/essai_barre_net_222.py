# -*- coding: utf-8 -*-
"""Essai 2.22 : la barre NET va de gauche à droite pour l'envoi, de droite à gauche pour la réception. Aussi : « ferme la
fenêtre des réglages ». Aucune fenêtre ouverte, aucun réseau."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_net_222_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")
import pygame
import jarvis_affichage as A
import jarvis_demandes as D
import jarvis_reglages_ui as G
import jarvis_systeme as Y

bons = rates = 0


def verifier(cond, nom, detail=""):
    global bons, rates
    bons += bool(cond)
    rates += not cond
    print(("OK    " if cond else "RATÉ  ") + nom + ("" if cond else "  | " + str(detail)[:200]))


classe = next(c for c in vars(A).values() if isinstance(c, type) and hasattr(c, "_parts_jauge"))


class Faux:
    def __init__(self):
        self._jauges = {}


def parts(envoye, recu, nom="NET", lisse=0.0, dt=10):
    with patch.dict(Y.mesures, reseau_envoye=envoye, reseau_recu=recu):
        return classe._parts_jauge(Faux(), nom, lisse, 100.0, 200.0, dt)


verifier(parts(40, 0) == [(100.0, 1, 80.0), (300.0, -1, 0.0)], "envoi seul : la barre part de la gauche vers la droite", parts(40, 0))
verifier(parts(0, 60) == [(100.0, 1, 0.0), (300.0, -1, 120.0)], "réception seule : la barre part de la droite vers la gauche", parts(0, 60))
e, r = parts(30, 50)
verifier(e[0] + e[2] <= r[0] - r[2], "les deux à la fois : chacun de son côté, sans se recouvrir", (e, r))
e, r = parts(90, 90)
verifier(abs(e[2] + r[2] - 200) < 1e-6, "les deux à fond : ils se rejoignent, sans dépasser la barre", (e, r))
verifier(all(p[2] == 0 for p in parts(0, 0)), "aucun trafic : barre vide")
verifier(parts(0, 0, "CPU", 25) == [(100.0, 1, 50.0)], "les autres jauges ne changent pas (gauche vers droite)")
f = Faux()
with patch.dict(Y.mesures, reseau_envoye=0.0, reseau_recu=0.0):
    classe._parts_jauge(f, "NET", 0, 0.0, 100.0, 0.05)
with patch.dict(Y.mesures, reseau_envoye=0.0, reseau_recu=100.0):
    suite = [classe._parts_jauge(f, "NET", 0, 0.0, 100.0, 0.05)[1][2] for _ in range(40)]
verifier(suite == sorted(suite) and 0 < suite[0] < 50 and suite[-1] > 95, "la barre glisse au lieu de sauter", suite[:3])

for ouverte in (True, False):
    for phrase in ("jarvis ferme la fenêtre des réglages", "ferme la fenêtre des réglages", "ferme tes réglages", "ferme la fenêtre de tes réglages", "ferme les réglages de jarvis",
                   "ferme la page des réglages", "ferme-moi les réglages", "ferme les paramètres de jarvis", "ferme tes paramètres"):
        with patch.dict(G._fenetre, {"ouverte": ouverte}), patch.object(G, "fermer", lambda: G._fenetre.get("ouverte")):
            rep = next((x for x in (getattr(D, n)(phrase) for n in ("commande", "repondre", "traiter") if callable(getattr(D, n, None))) if x), None)
        verifier(rep == "Je ferme mes réglages." if ouverte else rep != "Je ferme mes réglages.", f"réglages {'ouverts' if ouverte else 'fermés'} : « {phrase} »", rep)
for phrase in ("ferme les paramètres", "ferme la fenêtre", "ferme la fenêtre de discord", "règle la fenêtre"):
    with patch.dict(G._fenetre, {"ouverte": True}), patch.object(G, "fermer", lambda: True):
        rep = next((x for x in (getattr(D, n)(phrase) for n in ("commande", "repondre", "traiter") if callable(getattr(D, n, None))) if x), None)
    verifier(rep != "Je ferme mes réglages.", f"rien de deviné : « {phrase} »", rep)
import jarvis_caractere as K
verifier(not any("{x} est fermé" in v for groupe in K._SIMPLES for v in groupe[1] + groupe[2]), "plus de « mes réglages est fermé »")
print(f"{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
