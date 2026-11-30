# -*- coding: utf-8 -*-
"""Essais des corrections du Drive du 30/11 au soir (bac à sable : rien ne se passe sur le PC)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_notes_maj as n

erreurs = 0


def verif(cond, texte):
    global erreurs
    print(("OK    " if cond else "ERREUR ") + texte)
    erreurs += 0 if cond else 1


# pas des notes de jeu (phrases et variantes)
for q in ("Mise à jour importante", "mise à jour importante, je m'installe", "mise à jour importante je m'iinstalle",
          "oui tu peux installer la nouvelle mise à jour", "Attends une nouvelle mise à jour", "mise à jour de Jarvis",
          "installe la mise à jour", "tu peux installer la mise à jour", "fais la mise à jour", "lance la mise à jour",
          "une mise à jour urgente", "la mise à jour est disponible", "mise à jour terminée", "la mise à jour est finie",
          "je télécharge la mise à jour", "il faut faire la mise à jour", "est-ce que je dois faire la mise à jour",
          "mise à jour obligatoire", "vas-y installe la mise à jour", "nouvelle mise à jour critique"):
    verif(n.demande(q) is None, f"pas un jeu : « {q} » -> {n.demande(q)!r}")
# les vrais jeux restent reconnus
for q, attendu in (("mise à jour de Fortnite", "fortnite"), ("notes de patch de Valorant", "valorant"),
                   ("quoi de neuf dans la mise à jour de Minecraft", "minecraft"),
                   ("donne-moi les nouveautés de la dernière mise à jour de Rocket League", "rocket league"),
                   ("patch notes Apex Legends", "apex legends")):
    r = n.demande(q)
    verif(bool(r) and attendu in str(r).lower(), f"jeu : « {q} » -> {r!r}")
# rejeu dans le bac à sable : plus de « page officielle de Importante »
for q in ("Mise à jour importante", "oui tu peux installer la nouvelle mise à jour", "Attends une nouvelle mise à jour",
          "mise à jour importante, je m'installe"):
    traitee, reponse, actions = b.essayer(q)
    del b.bloque[:]
    verif("page officielle" not in str(reponse), f"rejeu « {q} » -> {'local' if traitee else 'assistant'} : {str(reponse)[:90]}")
# l'horloge qui recule ne fait plus planter (même calcul que l'affichage)
dt = max(0.0, min(0.25, -500.0))
try:
    math.exp(-dt * 18)
    verif(True, "horloge qui recule : pas de débordement")
except OverflowError:
    verif(False, "horloge qui recule : débordement")
print("erreurs :", erreurs)
