# -*- coding: utf-8 -*-
"""
JARVIS - « qu'est-ce que j'ai manqué ? » et « efface les notifications » (1.78).

Les annonces de Jarvis (nouveautés, mises à jour, messages) sont dites une fois à voix haute puis gardées dans
Réglages, onglet « Notifications » (jarvis_annonces). Ce module les rend accessibles à la voix :
  « qu'est-ce que j'ai manqué ? », « mes notifications », « j'ai des notifications ? »  -> lit les non lues (trois d'un coup)
  « relis mes notifications », « les dernières notifications »                          -> relit les plus récentes
  « marque mes notifications comme lues »                                              -> sans rien effacer
  « efface les notifications », « vide mes notifications »                             -> après un « oui »
Les réglages du téléphone, de Windows ou d'une application (« désactive les notifications ») ne sont pas concernés.
"""

import re
import unicodedata

PAR_LECTURE = 3
MAX_CARACTERES = 220


def _n(t):
    t = unicodedata.normalize("NFD", (t or "").lower().replace("\u2019", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[-_]", " ", t)
    t = re.sub(r"[^\w' ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _tv(tu, vous):
    try:
        import jarvis_demandes175
        return jarvis_demandes175._tv(tu, vous)
    except Exception:
        return tu


_NOTIF = re.compile(r"\bnotifications?\b")
_AUTRE = re.compile(r"\b(?:desactive|desactiver|active|activer|reactive|reactiver|remets|remettre|rallume|retablis|"  # 2.17
                    r"debloque|coupe|couper|bloque|bloquer|autorise|autoriser|parametre|"
                    r"reglage|reglages|mode|ne pas deranger|silencieux|windows|chrome|telephone|tablette|youtube|whatsapp|"
                    r"mail|mails|messages?|sms|facebook|instagram|discord|steam|ps5|bluetooth)\b")
_EFFACER = re.compile(r"\b(?:efface|effacer|supprime|supprimer|vide|vider|nettoie|nettoyer|enleve|enlever|retire|retirer|"
                      r"debarrasse|elimine)\b")
_LUES = re.compile(r"\b(?:marque|marquer|passe|mets|met)\b.*\b(?:lues?|vues?)\b")
_RELIRE = re.compile(r"\b(?:relis|relire|derniere|dernieres|recentes?)\b")
_MANQUE = re.compile(r"\bqu'est ce que j'ai (?:manque|rate)\b|\bj'ai (?:manque|rate) (?:quelque chose|qqch|des choses|des trucs)\b|"
                     r"\bai je (?:manque|rate) (?:quelque chose|qqch|des choses)\b|\bdis moi ce que j'ai (?:manque|rate)\b|"
                     r"\bce que j'ai (?:manque|rate)\b")


def _court(texte):
    texte = re.sub(r"\s+", " ", str(texte or "")).strip()
    if len(texte) <= MAX_CARACTERES:
        return texte
    coupe = texte[:MAX_CARACTERES].rsplit(" ", 1)[0]
    return coupe.rstrip(" ,;:") + "..."


def _fin_de_phrase(texte):
    return texte if texte[-1:] in ".!?" else texte + "."


def commande(t, demander_confirmation=None, enfant=False, invite=False):
    """La phrase à dire si la demande concerne les notifications de Jarvis, sinon None."""
    n = _n(t)
    if not n or len(n) > 200:
        return None
    manque = bool(_MANQUE.search(n))
    if not manque:
        if not _NOTIF.search(n) or _AUTRE.search(n):
            return None
    if enfant or invite:
        return None
    try:
        import jarvis_annonces
    except Exception:
        return None
    if not manque and _EFFACER.search(n):
        total = len(jarvis_annonces.historique())
        if not total:
            return _tv("Tu n'as aucune notification à effacer.", "Vous n'avez aucune notification à effacer.")

        def faire():
            jarvis_annonces.effacer()
            if jarvis_annonces.historique():
                return "Je l\'ai lancé, mais il reste des notifications."
            return "C\'est fait, j\'ai effacé tes notifications."
        if demander_confirmation:
            demander_confirmation(faire)
            return _tv(f"J'efface tes {total} notification{'s' if total > 1 else ''} ? Dis oui.",
                       f"J'efface vos {total} notification{'s' if total > 1 else ''} ? Dites oui.")
        return faire()
    if not manque and _LUES.search(n):
        jarvis_annonces.marquer_lu()
        if jarvis_annonces.non_lues():
            return "Je l\'ai lancé, mais des notifications ne sont pas marquées comme lues."
        return "C\'est fait, tes notifications sont marquées comme lues."
    historique = jarvis_annonces.historique()                       # la plus récente en premier
    if not historique:
        return _tv("Tu n'as aucune notification.", "Vous n'avez aucune notification.")
    if _RELIRE.search(n) and not manque:
        choix = list(reversed(historique[:PAR_LECTURE]))             # les plus récentes, dites dans l'ordre d'arrivée
        reste = 0
    else:
        non_lues = [a for a in reversed(historique) if not a.get("lu")]     # les plus anciennes d'abord : on rattrape dans l'ordre
        if not non_lues:
            return _tv("Tu n'as manqué aucune notification : tout est lu.", "Vous n'avez manqué aucune notification : tout est lu.")
        choix = non_lues[:PAR_LECTURE]
        reste = len(non_lues) - len(choix)
    morceaux = []
    for a in choix:
        morceaux.append(_fin_de_phrase(_court(a.get("texte"))))
    for a in choix:
        jarvis_annonces.marquer_lu(a.get("id"))
    debut = f"Tu as {len(choix)} notification{'s' if len(choix) > 1 else ''}" if reste == 0 else \
        f"Voici les {len(choix)} plus anciennes sur {len(choix) + reste}"
    texte = f"{debut} : " + " ".join(morceaux)
    if reste > 0:
        texte += _tv(f" Il en reste {reste}. Redis « mes notifications » pour la suite.",
                     f" Il en reste {reste}. Redites « mes notifications » pour la suite.")
    return texte