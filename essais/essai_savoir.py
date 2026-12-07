# -*- coding: utf-8 -*-
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys, datetime
sys.path.insert(0, _RACINE)
import jarvis_savoir as S

AUJ = datetime.date(2026, 11, 25)       # mercredi
echecs = 0


def verif(q, attendu, **kw):
    global echecs
    r = S.commande(q, q, aujourdhui=AUJ)
    ok = (r is None) if attendu is None else (r is not None and all(a in r for a in attendu))
    if not ok:
        echecs += 1
    print(("OK   " if ok else "ECHEC"), q, "->", r)


# --- doit répondre (réponses vérifiées à la main)
verif("quel mois sommes-nous", ["novembre 2026"])
verif("en quelle année sommes-nous", ["2026"])
verif("quelle saison sommes-nous", ["automne"])
verif("quand commence l'été", ["21 juin 2027", "208 jours"])
verif("quel jour était le 1er janvier 2000", ["samedi"])           # 1er janvier 2000 : samedi
verif("quel jour tombe le 14 juillet 2030", ["dimanche"])          # 14 juillet 2030 : dimanche
verif("quel jour sera le 25 décembre 2026", ["vendredi"])
verif("quel jour était le 25 novembre 2026", ["aujourd'hui", "mercredi"])
verif("la moitié de 90", ["45"])
verif("combien font le double de 45", ["90"])
verif("le carré de 12", ["144"])
verif("le cube de 3", ["27"])
verif("quelle est la racine carrée de 144", ["12"])
verif("la racine carrée de 2", ["1,41"])
verif("combien y a-t-il de jours en février 2028", ["29"])
verif("le tiers de 30", ["10"])
verif("le triple de quinze", ["45"])
verif("combien de secondes dans une heure", ["3600"])
verif("combien de minutes dans une journée", ["1440"])
verif("combien d'heures dans une semaine", ["168"])
verif("combien de jours dans une année", ["365"])
verif("combien de jours dans février 2028", ["29"])
verif("combien de jours dans février 2027", ["28"])
verif("combien de jours en avril", ["30"])
verif("combien de mois dans une année", ["12"])
verif("combien de litres dans un gallon", ["3,785"])
verif("combien de centimètres dans 5 pouces", ["12,7"])
verif("combien de mètres dans un kilomètre", ["1000"])
verif("quel est le signe astrologique du 3 mars", ["Poissons"])
verif("quel est le signe du 21 mars", ["Bélier"])
verif("quel est le signe du 5 janvier", ["Capricorne"])
verif("quel âge a quelqu'un né en 1990", ["35 ou 36"])
verif("quel âge a une personne née le 3 mars 1990", ["36 ans"])
verif("quelle est la capitale de la France", ["Paris"])
verif("quelle est la capitale du Japon", ["Tokyo"])
verif("quelle est la capitale de l'Australie", ["Canberra"])
verif("quelle est la capitale de la Nouvelle-Zélande", ["Wellington"])
verif("quelle est la capitale du Congo", ["Brazzaville", "Kinshasa"])
verif("quelle est la capitale d'Israël", ["Jérusalem", "Tel-Aviv"])
verif("quelle est la capitale du Canada", ["Ottawa"])
verif("qui t'a créé", ["TonyNio"])
verif("quel âge as-tu", ["programme"])
# --- ne doit PAS répondre (continue vers Claude / assistant / autres commandes)
verif("quel mois sera le prochain anniversaire de Paul", None)
verif("quelle est la capitale de l'Atlantide", None)
verif("explique-moi un trou noir en une phrase simple", None)
verif("quelle est la capitale économique du monde", None)
verif("combien de temps pour aller à Paris en voiture", None)
verif("la moitié de quoi", None)
verif("le double de ton intelligence", None)
verif("combien de jours dans une vie", None)
verif("quel jour est férié en mai", None)
verif("raconte-moi l'histoire de la capitale du Japon", None)
print("\nECHECS :", echecs)
sys.exit(1 if echecs else 0)
