# -*- coding: utf-8 -*-
"""Santé du PC sur le VRAI PC (lecture seule) : temps de réponse de chaque commande. N'ouvre rien."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_sante_pc as S
for nom, f in (("bilan", S.bilan), ("gourmands", S.gourmands), ("Jarvis", S.consommation_jarvis),
               ("accélérer", S.accelerer), ("RAM", lambda: S.accelerer(True)), ("faible", S.composant_faible),
               ("configuration", S.configuration), ("démarrage", S.demarrage)):
    t = time.time()
    r = f()
    print(f"{nom:13} {time.time() - t:4.1f} s | {r}")
print("type de disque :", S._type_disque() or "inconnu")
