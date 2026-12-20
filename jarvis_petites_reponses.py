# -*- coding: utf-8 -*-
"""JARVIS - petites réponses locales (1.86, bilan des rapports du 01/12/2026).

Des phrases simples partaient vers Claude ou Gemini, qui répondaient à côté ou promettaient l'impossible :
  « tu entends mal », « il entend mal »               (PC c28b57, questionnaire « il entend mal »)
  « je peux choisir la voix ? », « quelles voix as-tu ? » (PC d8eb81)
  « peux-tu changer ton mot de réveil ? »              (PC d8eb81 : « change la commande Jarvis par Eva »)
  « c'est tout pour l'instant », « merci c'est tout »  (PC f8cd24)
  « sors de veille »                                   (PC 571a6e)
Ne fait rien sur le PC : seulement une réponse juste, qui dit la phrase à employer."""
import re
import unicodedata


def _norm(t):
    t = (t or "").lower().replace("’", "'")
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").strip()


def _tu(tu, vous):
    try:
        import jarvis_comprendre
        return jarvis_comprendre._tu(tu, vous)
    except Exception:
        return tu


_ENTEND_MAL = re.compile(r"^\W*(?:jarvis\W+)?(?:tu|il|jarvis|t')\s*(?:m'|ne m'|n')?(?:entends?|entend)"
                         r"(?: pas)? (?:mal|rien|pas bien|pas tres bien|de travers)\b|"
                         r"^\W*(?:jarvis\W+)?tu (?:ne )?m'entends? (?:pas|mal)\b|\bjarvis (?:entend|comprend) mal\b")
# 2.17 : en trouver, en télécharger, en installer une autre (texte sans accents : voir _norm)
_NOUVELLE_VOIX = (r"|\b(?:trouve|cherche|telecharge|installe|ajoute|rajoute)\w*(?:-moi| moi)?\s+"
                  r"(?:une |des |de |d')?(?:nouvelles? |autres? )?voix\b")
_INSTALLER_VOIX = re.compile(r"\b(?:trouve|cherche|telecharge|installe|ajoute|rajoute)\w*\b|\bnouvelles?\b")
_VOIX_NOMMEE = re.compile(r"\b(?:femme|homme|feminine|masculine|fille|garcon|henri|denise)\b")
_VOIX_DES_GENS = re.compile(r"\b(?:ignore\w*|entend\w*|ecoute\w*|reconna\w+|micro\w*|personnes?|gens|enfants?|famille)\b")
_VOIX = re.compile(r"\b(?:quelles?|combien de) voix\b|\b(?:liste|choix) des voix\b|"
                   r"\b(?:je peux|peut-on|on peut|est-ce que je peux|puis-je) (?:choisir|changer) (?:ta|la|de) voix\b|"
                   r"\bquelles? sont tes voix\b|\btu as (?:quelles|combien de) voix\b"
                   # 2.17 (objectifs 1, 15, 17) : autres formes de la même question, qui partaient vers l'IA ou vers une
                   # recherche de fichier (« trouve-moi de nouvelles voix », « tu as d'autres voix ? »)
                   r"|\b(?:d'autres|des autres|de nouvelles|des nouvelles|nouvelles|plusieurs|plus de) voix\b"
                   r"|\bvoix (?:disponibles?|possibles?|que tu (?:as|connais|proposes?))\b"
                   r"|\b(?:liste|montre|donne)(?:-moi| moi)? (?:les|tes) voix\b"
                   + _NOUVELLE_VOIX)
_MOT_APPEL = re.compile(r"\b(?:change|changer|modifie|modifier)\b.{0,15}\b(?:mot|nom) (?:de reveil|d'appel|pour t'appeler)\b|"
                        r"\b(?:peux|pourrais|est-ce que)\b.{0,25}\b(?:t'appeler autrement|changer ton (?:nom|mot de reveil|mot d'appel))\b|"
                        r"\bje (?:peux|pourrais) t'appeler autrement\b")
_C_EST_TOUT = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:ok|merci|bon|d'accord)\W+)?(?:c'est tout|ce sera tout|ca sera tout|ca ira)"
                         r"(?: pour (?:l'instant|le moment|aujourd'hui|maintenant|ce soir))?(?:\W+(?:merci|stop))?\W*$|"
                         r"^\W*(?:jarvis\W+)?(?:ok\W+)?c'est tout(?: un)? stop\W*$")
_SORS_VEILLE = re.compile(r"^\W*(?:jarvis\W+)?(?:sors?|sort) (?:de )?(?:la )?veille\W*$")


_PERSONNAGE = r"(?:toi|jarvis|(?:la voix (?:de |d')|celle (?:de |d'))?(?:henr[iy]|denise)|(?:la )?voix (?:masculine|feminine))"
_COMPARER_VOIX = re.compile(
    r"(?:(?:peux[- ]tu |tu peux )?(?:compare[r]?|comparaison (?:de|entre))|"
    r"(?:quelle(?:s)? (?:est |sont )?(?:la |les )?)?differences? entre) "
    + _PERSONNAGE + r" (?:et|avec|a) " + _PERSONNAGE)
_PRESENTATION = re.compile(
    r"(?:presente[- ]toi(?: et (?:explique|decris)[- ]moi ton caractere)?|"
    r"(?:parle[- ]moi de|explique[- ]moi|decris[- ]moi) (?:ton caractere|ta personnalite))")


def commande(t):
    n = _norm(t)
    if not n or len(n) > 90:
        return None
    sujet = re.sub(r"^(?:(?:jarvis|henr[iy]|denise)[, ]+)+", "", n.strip(" .!?"))
    if _COMPARER_VOIX.fullmatch(sujet):
        return ("Henri a un humour de majordome pince-sans-rire. Denise a une voix plus posée et un humour complice. "
                "Les deux ont les mêmes capacités et partagent les réglages du profil.")
    if _PRESENTATION.fullmatch(sujet):
        import jarvis_caractere as caractere
        import jarvis_personnalite
        nom = "Denise" if caractere.personnage() == "denise" else "Henri"
        return f"Je suis Jarvis, avec la voix de {nom}. " + jarvis_personnalite._etat()
    if _ENTEND_MAL.search(n):
        return _tu("Pardon. Pour que je t'entende mieux, parle à environ un mètre du micro, sans musique forte autour. "
                   "Je peux aussi apprendre ta voix en une minute : dis « apprends ma voix ».",
                   "Pardon. Pour que je vous entende mieux, parlez à environ un mètre du micro, sans musique forte autour. "
                   "Je peux aussi apprendre votre voix en une minute : dites « apprends ma voix ».")
    if (_VOIX.search(n) and not _VOIX_DES_GENS.search(n)
            and not (_INSTALLER_VOIX.search(n) and _VOIX_NOMMEE.search(n))):   # « cherche une voix de femme » : on change
        if _INSTALLER_VOIX.search(n):            # 2.17 : on ne fait pas croire qu'on en installe
            return _tu("Je ne peux pas installer d'autres voix pour l'instant. J'en ai deux : une voix d'homme, Henri, et "
                       "une voix de femme, Denise. Dis « prends une voix de femme » ou « prends une voix d'homme ».",
                       "Je ne peux pas installer d'autres voix pour l'instant. J'en ai deux : une voix d'homme, Henri, et "
                       "une voix de femme, Denise. Dites « prends une voix de femme » ou « prends une voix d'homme ».")
        return _tu("Oui : j'ai une voix d'homme, Henri, et une voix de femme, Denise. Dis « prends une voix de femme » ou "
                   "« prends une voix d'homme ».",
                   "Oui : j'ai une voix d'homme, Henri, et une voix de femme, Denise. Dites « prends une voix de femme » ou "
                   "« prends une voix d'homme ».")
    if _MOT_APPEL.search(n):
        return _tu("Oui : dis par exemple « appelle-toi Eva ». Je t'apprendrai ce nom en plus, et « Jarvis » marchera toujours.",
                   "Oui : dites par exemple « appelle-toi Eva ». J'apprendrai ce nom en plus, et « Jarvis » marchera toujours.")
    if _C_EST_TOUT.match(n):
        return _tu("D'accord. Dis « Jarvis » si tu as besoin de moi.", "D'accord. Dites « Jarvis » si vous avez besoin de moi.")
    if _SORS_VEILLE.match(n):
        return _tu("Je suis là, je t'écoute.", "Je suis là, je vous écoute.")
    return None
