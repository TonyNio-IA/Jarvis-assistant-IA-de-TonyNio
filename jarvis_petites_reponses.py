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
_VOIX = re.compile(r"\b(?:quelles?|combien de) voix\b|\b(?:liste|choix) des voix\b|"
                   r"\b(?:je peux|peut-on|on peut|est-ce que je peux|puis-je) (?:choisir|changer) (?:ta|la|de) voix\b|"
                   r"\bquelles? sont tes voix\b|\btu as (?:quelles|combien de) voix\b")
_MOT_APPEL = re.compile(r"\b(?:change|changer|modifie|modifier)\b.{0,15}\b(?:mot|nom) (?:de reveil|d'appel|pour t'appeler)\b|"
                        r"\b(?:peux|pourrais|est-ce que)\b.{0,25}\b(?:t'appeler autrement|changer ton (?:nom|mot de reveil|mot d'appel))\b|"
                        r"\bje (?:peux|pourrais) t'appeler autrement\b")
_C_EST_TOUT = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:ok|merci|bon|d'accord)\W+)?(?:c'est tout|ce sera tout|ca sera tout|ca ira)"
                         r"(?: pour (?:l'instant|le moment|aujourd'hui|maintenant|ce soir))?(?:\W+(?:merci|stop))?\W*$|"
                         r"^\W*(?:jarvis\W+)?(?:ok\W+)?c'est tout(?: un)? stop\W*$")
_SORS_VEILLE = re.compile(r"^\W*(?:jarvis\W+)?(?:sors?|sort) (?:de )?(?:la )?veille\W*$")


def commande(t):
    n = _norm(t)
    if not n or len(n) > 90:
        return None
    if _ENTEND_MAL.search(n):
        return _tu("Pardon. Pour que je t'entende mieux, parle à environ un mètre du micro, sans musique forte autour. "
                   "Je peux aussi apprendre ta voix en une minute : dis « apprends ma voix ».",
                   "Pardon. Pour que je vous entende mieux, parlez à environ un mètre du micro, sans musique forte autour. "
                   "Je peux aussi apprendre votre voix en une minute : dites « apprends ma voix ».")
    if _VOIX.search(n):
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
