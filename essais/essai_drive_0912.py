# -*- coding: utf-8 -*-
"""Demandes vues sur le Drive le 08/12/2026 (PC d8365c), faites par Jarvis seul depuis le 09/12/2026 :
« ouvre le player de Windows » ouvre le lecteur de Windows ; « Lance moi sur YouTube <vidéo> » cherche la vidéo.
Tout passe par le bac à sable (rien n'est lancé sur le PC, pas d'Internet)."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import bac_a_sable as B

ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


def dit(phrase):
    _traitee, r, actions = B.essayer(phrase)
    return str(r or ""), actions


for p in ("ouvre le player de Windows.", "Ouvre le player de Windows", "ouvre le lecteur Windows", "ouvre le lecteur multimédia",
          "lance le lecteur multimedia", "ouvre le media player"):
    r, a = dit(p)
    verifier(f"« {p} » -> le lecteur de Windows", any("mswindowsmusic:" in x for x in a))
r, a = dit("ouvre windows media player")
verifier("« ouvre windows media player » -> l'ancien Windows Media Player", not any("mswindowsmusic:" in x for x in a)
         and "Media Player" in r)
for p, attendu in (("Lance moi sur YouTube Damien 16 Château de Brume", "damien%2016%20ch%C3%A2teau%20de%20brume"),
                   ("lance-moi sur YouTube la vidéo de Squeezie", "squeezie")):
    r, a = dit(p)
    verifier(f"« {p} » -> YouTube, sans « plusieurs étapes »", "plusieurs étapes" not in r
             and any("youtube.com" in x and attendu in x for x in a))
r, a = dit("lance moi un minuteur de 5 minutes")
verifier("« lance moi un minuteur de 5 minutes » -> un minuteur, pas YouTube", "5 minutes" in r and not any("youtube" in x for x in a))
print(f"\n{ok} OK, {ko} RATÉ(S)")
sys.exit(1 if ko else 0)
