# -*- coding: utf-8 -*-
"""JARVIS 2.23 - ce que Jarvis dit quand il ne sait pas répondre et qu'aucune IA n'est branchée (problème n° 299).

Avant : « Je ne sais pas encore faire ça sans Claude… branche Gemini » à CHAQUE demande non comprise. Maintenant : l'invitation
à brancher une IA gratuite deux fois par jour au plus ; le reste du temps, une réponse courte et variée qui n'en parle pas.
Jamais d'invitation à un enfant, à un invité, si une IA est déjà branchée, ou si la personne a dit « ne me le répète plus »."""
import re

INVITATION = ("Là, je ne sais pas répondre seul. Avec une IA gratuite comme Gemini, je pourrais. Dis « branche Gemini » et je te guide.",
              "Là, je ne sais pas répondre seul. Avec une IA gratuite comme Gemini, je pourrais. Dites « branche Gemini » et je vous guide.")
COURTES = (("Je n'ai pas compris. Tu peux le dire autrement ?", "Je n'ai pas compris. Vous pouvez le dire autrement ?"),
           ("Ça, je ne sais pas encore le faire.", "Ça, je ne sais pas encore le faire."),
           ("Désolé, je ne vois pas de quoi il s'agit. Dis-le avec d'autres mots.", "Désolé, je ne vois pas de quoi il s'agit. Dites-le avec d'autres mots."),
           ("Je n'ai pas compris cette demande. Dis « qu'est-ce que tu sais faire » pour voir la liste.",
            "Je n'ai pas compris cette demande. Dites « qu'est-ce que tu sais faire » pour voir la liste."))
# une demande bien comprise, mais qu'il faut inventer : le dire franchement, sans prétendre ne pas avoir compris
CREER = (
    (r"\bdict[ée]es?\b", ("Je ne sais pas inventer une dictée tout seul. Je peux te faire réviser : dis « interroge-moi sur les tables de multiplication ».",
                         "Je ne sais pas inventer une dictée tout seul. Je peux vous faire réviser : dites « interroge-moi sur les tables de multiplication ».")),
    (r"\brecettes?\b", ("Je ne sais pas écrire une recette tout seul. Dis « cherche la recette », avec le nom du plat, et je t'ouvre la recherche.",
                       "Je ne sais pas écrire une recette tout seul. Dites « cherche la recette », avec le nom du plat, et je vous ouvre la recherche.")),
    (r"\b(?:quiz|qcm|questionnaire)\b", ("Je ne sais pas inventer un quiz tout seul. Je peux te faire réviser : dis « interroge-moi sur les tables de multiplication ».",
                                         "Je ne sais pas inventer un quiz tout seul. Je peux vous faire réviser : dites « interroge-moi sur les tables de multiplication ».")),
    (r"\b(?:po[èe]mes?|po[ée]sie|chansons?|histoires?|contes?)\b", ("Je ne sais pas en inventer tout seul. Je peux te raconter une blague ou une anecdote.",
                                                                  "Je ne sais pas en inventer tout seul. Je peux vous raconter une blague ou une anecdote.")),
    (r"\b(?:lettres?|mail|discours|r[ée]daction|texte|article|cv)\b", ("Je ne sais pas rédiger un texte tout seul. Je peux garder une note si tu me la dictes : dis « note que… ».",
                                                                     "Je ne sais pas rédiger un texte tout seul. Je peux garder une note si vous me la dictez : dites « note que… ».")))
_INVENTER = re.compile(r"^\W*(?:jarvis\W+)?(?:s'il te pla[iî]t\W+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|tu pourrais) (?:me |m')?|je (?:veux|voudrais) )?"
                       r"(?:[ée]cri[st]?|[ée]crire|r[ée]cite[rz]?|invente[rz]?|raconte[rz]?|compose[rz]?|r[ée]dige[rz]?|fais|faire|donne[rz]?|propose[rz]?|chante[rz]?|pr[ée]pare[rz]?|un|une|la recette)\b", re.I)


def creer(demande, vous=False):
    """La phrase franche pour une recette, un quiz ou un texte à inventer ; None pour toute autre demande."""
    t = str(demande or "").replace("’", "'")
    if len(t) > 160 or not _INVENTER.search(t):
        return None
    return next((p[1 if vous else 0] for motif, p in CREER if re.search(motif, t, re.I)), None)


ECART_S = 12 * 3600               # deux fois par jour au plus
_n = [0]


def est(reponse):
    """Vrai si ce texte est l'une de ces réponses."""
    return str(reponse or "") in TOUTES


TOUTES = frozenset(INVITATION) | frozenset(x for c in COURTES for x in c) | frozenset(x for _, p in CREER for x in p)


def courte(vous=False):
    r = COURTES[_n[0] % len(COURTES)][1 if vous else 0]
    _n[0] += 1
    return r


def phrase(vous, inviter, demande=""):
    """« inviter » : fonction() -> vrai si l'invitation peut être dite maintenant (elle est alors comptée)."""
    return INVITATION[1 if vous else 0] if inviter() else (creer(demande, vous) or courte(vous))
