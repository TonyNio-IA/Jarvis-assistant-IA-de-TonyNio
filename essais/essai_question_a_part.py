# -*- coding: utf-8 -*-
"""La question de premiers pas est dite à part, après la réponse (rien n'est réellement prononcé : parler est remplacé)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys
sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
import jarvis_claude as jc

dits, echecs = [], 0
jc.PAUSE_AVANT_QUESTION = 0
Q = "Au fait, tu préfères que je parle avec une voix d'homme ou une voix de femme ?"


def verifier(titre, ok, detail=""):
    global echecs
    echecs += not ok
    print(("OK    " if ok else "ECHEC ") + titre + (("  ->  " + str(detail)) if detail != "" else ""))


def parler(texte, toujours=False):
    dits.append(texte)
    return False


jc.parler = parler
appels = []
jc.jarvis_accueil.question = lambda: (appels.append(1) or Q)
jc.jarvis_foyer.a_ajouter_apres = lambda *a: ""

r = jc._poser_question_accueil("Il est 13 heures 27.", False)
verifier("réponse normale : la question est dite seule, à part", dits == [Q] and r is False, dits)
dits.clear(); appels.clear()
r = jc._poser_question_accueil("Il est 13 heures 27.", True)
verifier("réponse interrompue : aucune question, et elle n'est pas marquée comme posée", dits == [] and appels == [] and r is True, (dits, appels))
r = jc._poser_question_accueil("Je ne trouve pas cette application.", False)
verifier("après « je ne trouve pas » : aucune question", dits == [] and appels == [] and r is False, (dits, appels))
from unittest.mock import patch
with patch.object(jc.jarvis_commandes, "_attente", None):
    actions = []
    jc.jarvis_commandes.demander_confirmation(lambda: actions.append("unique") or "fait")
    for annonce in ("J’attends votre accord.", "Dis oui pour confirmer.", "Dites oui pour confirmer."):
        jc._poser_question_accueil(annonce, False)
    verifier("aucune question concurrente", not dits and not appels and not actions, dits)
    jc.jarvis_commandes._commande_alimentation("oui")
    verifier("un seul accord pour la bonne action", actions == ["unique"] and not jc.jarvis_commandes.confirmation_en_attente())
    dits.clear()
    appels.clear()
    for annonce in ("Dis oui pour confirmer.", "Dites oui pour confirmer.", "Dites simplement oui."):
        jc._poser_question_accueil(annonce, False)
    verifier("pas de question après une invitation à confirmer", not dits and not appels, dits)
    dits.clear()
    appels.clear()
jc.jarvis_accueil.question = lambda: ""
r = jc._poser_question_accueil("Il est 13 heures 27.", False)
verifier("aucune question en attente : rien n'est dit", dits == [] and r is False, dits)
jc.jarvis_foyer.a_ajouter_apres = lambda *a: " Tu as gagné trois étoiles cette semaine."
r = jc._poser_question_accueil("Il est 13 heures 27.", False)
verifier("profil enfant : le mot des étoiles est dit à part lui aussi", dits == ["Tu as gagné trois étoiles cette semaine."], dits)
dits.clear()
jc.jarvis_accueil.question = lambda: Q
jc.parler = lambda texte, toujours=False: (dits.append(texte) or True)
r = jc._poser_question_accueil("Il est 13 heures 27.", False)
verifier("question interrompue par « stop » : renvoie True", r is True and dits == [Q], dits)
jc.jarvis_maj.lancee = True
dits.clear()
r = jc._poser_question_accueil("Je lance la mise à jour.", False)
verifier("mise à jour lancée : aucune question", dits == [] and r is False, dits)
import jarvis_demandes207 as courtes
for demande in ("paramètre", "parametres", "réglages"):
    verifier("réglages seuls", courtes.commande(demande, lambda x: x) == "ouvre tes paramètres")
for demande in ("peux-tu redémarrer", "tu peux redémarrer ?"):
    verifier("aucun redémarrage implicite", "ordinateur ou une application" in str(courtes.commande(demande)))
with patch.object(jc.jarvis_commandes, "_attente", None):
    for demande in ("étteint l'ordinateur", "arrêt du système"):
        rep = jc.jarvis_commandes._commande_alimentation(demande)
        verifier("confirmation avant extinction", "confirmer" in str(rep) and jc.jarvis_commandes.confirmation_en_attente())
        jc.jarvis_commandes._annuler_confirmation()
    for demande in ("oui eteint", "pas d'arrêt du système", "comment étteint l'ordinateur"):
        jc.jarvis_commandes._commande_alimentation(demande)
        verifier("aucune extinction ambiguë", not jc.jarvis_commandes.confirmation_en_attente())
print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
