# -*- coding: utf-8 -*-
"""Essai du circuit complet commande_instantanee (comme quand on parle a Jarvis)."""
import os, sys, io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import jarvis_commandes as c

PHRASES = [
    "racine carrée de deux", "Racine carrée de 2.", "la racine carrée de deux", "racine carré de deux",
    "quelle est la racine carrée de deux", "racine carrée de seize",
    "quel jour était le premier janvier deux mille", "Quel jour était le 1er janvier 2000 ?",
    "quel jour était le quatorze juillet mille sept cent quatre-vingt-neuf",
    "quel jour sera le 25 décembre 2030", "quel jour est le 14 juillet", "quel jour sommes-nous",
    "quel jour était hier", "combien de jours a février deux mille dix-huit",
    "combien de jours dans un février de 2018", "combien de jours dans février deux mille vingt-quatre",
]
for p in PHRASES:
    try:
        print("%-70s -> %r" % (p, c.commande_instantanee([p])))
    except Exception as e:
        print("%-70s -> ERREUR %s: %s" % (p, type(e).__name__, e))
