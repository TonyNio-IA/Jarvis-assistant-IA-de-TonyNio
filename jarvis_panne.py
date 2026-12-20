# -*- coding: utf-8 -*-
"""JARVIS 2.17 (objectif 17) - dire la vraie raison quand l'IA ne répond pas.

Avant : « Je n'arrive pas à joindre Claude » ou « Claude ne m'a pas répondu », que la cause soit Internet coupé ou le
service de l'IA en panne. Les cas « limite atteinte », « compte non relié », « compte gratuit » et « Claude absent » avaient
déjà leurs messages (jarvis_claude._MSG_COMPTE) ; ce module distingue les deux derniers cas : Internet coupé (le PC ne joint
rien du tout) ou service en panne (Internet marche). Vérification rapide (au plus ~2 s), sans rien envoyer : une simple
ouverture de connexion vers deux adresses publiques connues, refermée aussitôt.
"""
import socket

_GENERIQUES = ("Je n'arrive pas à joindre Claude.", "Claude ne m'a pas répondu.", "Claude met trop de temps à répondre.",
               "Claude a rencontré un problème avec cette demande.",
               "Claude met trop de temps à répondre, j'abandonne cette demande.")
_ESSAIS = (("1.1.1.1", 443), ("8.8.8.8", 53), ("9.9.9.9", 443))


def internet_ok(delai=0.7):
    """Vrai si au moins une adresse publique répond ; Faux si aucune (Internet coupé ou bloqué)."""
    for hote, port in _ESSAIS:
        try:
            with socket.create_connection((hote, port), timeout=delai):
                return True
        except OSError:
            continue
    return False


def preciser(reponse, tu=True):
    """La réponse d'erreur générique, précisée ; toute autre réponse est rendue telle quelle."""
    if reponse not in _GENERIQUES:
        return reponse
    if not internet_ok():
        return ("Internet ne répond pas, donc je ne peux pas joindre l'IA. Les commandes de l'ordinateur marchent toujours : "
                + ("vérifie ta box ou ton Wi-Fi, puis redemande-moi." if tu else
                   "vérifiez votre box ou votre Wi-Fi, puis redemandez-moi."))
    if reponse.startswith("Claude met trop de temps à répondre"):
        return reponse + (" Internet marche : c'est le service de Claude qui est lent. Réessaie dans un moment." if tu else
                          " Internet marche : c'est le service de Claude qui est lent. Réessayez dans un moment.")
    return ("Internet marche, mais le service de Claude ne répond pas en ce moment : c'est de son côté. "
            + ("Réessaie dans quelques minutes, ou dis « branche Gemini » pour une IA gratuite." if tu else
               "Réessayez dans quelques minutes, ou dites « branche Gemini » pour une IA gratuite."))
