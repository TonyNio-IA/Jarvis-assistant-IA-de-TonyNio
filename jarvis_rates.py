# -*- coding: utf-8 -*-
"""Jarvis 2.22 : reconnaître une demande ratée. Une seule règle, utilisée par l'audio des demandes ratées (jarvis_extraits) et par
l'outil privé du créateur : avant, Jarvis n'en voyait que quelques-unes, et leur extrait n'était jamais envoyé.
Textes seulement : aucun fichier, aucun réseau, rien n'est gardé."""
import difflib
import re
import unicodedata


def simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


_R = lambda *m: re.compile("|".join(m))
_NON_COMPRISE = _R(
    r"\bje n'ai pas (?:bien |tout )?(?:compris|entendu|saisi|reconnu)", r"\bje ne (?:comprends|saisis|reconnais) pas", r"\bpas (?:sure?|certaine?) d(?:'avoir|e) (?:bien )?(?:sais|compr)",
    r"\bje ne sais pas de quoi", r"\bje ne vois pas de quoi", r"\b(?:phrase|demande|clavier|correcteur|transcription|formulation|formule)\b.{0,60}\b(?:coupee?|echappe|libertes|siennes|tour|mystere|deformee?)",
    r"\breformuler\b", r"\b(?:redire|redis|redites|repeter|repete)\b.{0,40}\b(?:demande|cela|autrement|phrase)", r"\bpouvez-vous repeter|\bpeux-tu repeter", r"\bpas de question en attente",
    r"\bne (?:me )?saisi\w* pas\b", r"\bpas entendu la fin", r"\becharpe d'incomprehension")
_NON_FAITE = _R(
    r"\bje n'ai pas (?:reussi|pu|su|trouve|tout fait)", r"\bje ne connais pas cette action", r"\bje ne sais pas (?:encore )?(?:le )?faire", r"\baction n'est pas possible|\bpas possible pour le moment|\bpas encore disponible",
    r"\bje ne trouve pas\b", r"\bje n'arrive pas a\b", r"\bje n'ai (?:rien (?:ferme|ouvert|lance)|pas de reponse locale)", r"\best encore ouverte\b", r"\bn'est pas ouvert, il n'y a rien a fermer",
    r"\bje ne (?:peux|puis) (?:malheureusement |helas |concretement )?pas\b(?! (?:verifier|m'empecher))", r"\bje ne vois aucun", r"\bje crains (?:que|de).{0,90}\b(?:limites?|domaine|hors de portee|inaccessible|confine|impossible|ne (?:puis|pouvoir))",
    r"\bne suis qu'un\b", r"\bje suis (?:pour l'instant )?confine")
_ASSISTANT = _R(r"\bassistants? ne peuvent pas repondre", r"\ba atteint sa limite|\ba sa limite\b", r"\bj'ai besoin de claude, qui n'est pas", r"\bsans claude\b.{0,60}\bdis\w* «", r"\bn'est toujours pas relie",
                r"\bseul claude peut la faire", r"\bje n'ai pas reconnu (?:cette|de) commande", r"\bje ne sais pas repondre seul")
# Ces refus-là sont normaux : la personne a répondu non, ou Jarvis demande son accord
_NORMAL = _R(r"^d'accord, j'annule", r"\bdites? oui pour confirmer", r"\bdis oui")
_PROTESTE = _R(
    r"^(?:jarvis,? )?(?:non|nan|mais non|ah non)\b(?!.{0,6}\bmerci)", r"\bpas (?:ca|cela)\b", r"\bc'est pas\b.{0,20}\bque\b", r"\bje t'ai (?:pas )?(?:dit|demande)", r"\bquand je te dis\b", r"\bje te disais\b",
    r"\barrete d'", r"\btu (?:n'as|as) (?:rien|mal|pas) compris", r"\b(?:ca|cela) (?:ne )?(?:marche|fonctionne) pas", r"\bpas l'air d'avoir fonctionne", r"\brien ne s'affiche", r"\bil n'apparait pas", r"\bmais je te vois pas",
    r"\bpas tes\b", r"\bpas l'appli", r"\bquand meme\b.{0,3}$")
_PLAINTE = _R(
    r"\bt'es (?:long|lent|nul|bete|ou\b)|\btu es (?:long|lent)", r"\bje (?:ne )?te vois pas", r"\btu (?:ne )?m'enten\w* (?:toujours )?pas", r"\bil (?:ne )?m'ecoul?\w* pas", r"\bpourquoi (?:tu|est-ce que tu)\b.{0,60}\b(?:pas|bouge\w*|revien\w*|latence\w*)",
    r"\bagacant|\benervant|\bca m'enerve", r"\bputain\b|\bandouille\b|\bcasse[- ]?pieds?\b", r"\btu reagis pas|\bne reagis\w* pas", r"\b(?:tu|jarvis) (?:bug|plante|lag|accrase)\w*", r"\bfait \d+ fois que je\b", r"\bta propre voix\b",
    r"\btu ne sembles? pas\b", r"\barrete de me demander")
_POLI = _R(r"\bmerci\b", r"\bbravo\b", r"^non,? (?:c'est bon|merci|ca va|pas pour l'instant|pas maintenant)")
_REPETABLES = _R(r"^(?:oui|non|ok|d'accord|annule|stop|jarvis|bonjour|salut|suivant|pause|encore|plus fort|moins fort)\W*$", r"\b(?:meteo|quel temps|quelle heure|heure est|tu m'entends|envoie ton rapport)\b")
# modules qui AGISSENT : une longue phrase qui déclenche un réglage est presque toujours un contresens
_AGIT = ("volume", "ouvrir", "fermer", "fenetres", "maj", "reglages", "lecture", "musique", "alimentation", "aiguilleur", "demandes", "pratique.volume", "placement", "minuteur", "extras")
_POSSESSIF = re.compile(r"\bson (?!(?:a|de|du|au|en|est|sur|trop|plus|moins|du pc|et|ou|pour|des|tres|un|s'il|stp|svp)\b|\d|$)[a-z]{3,}")


def _mots(t):
    return {m for m in re.findall(r"[a-z0-9]{3,}", simple(t)) if m not in ("jarvis", "que", "les", "des", "une", "mon", "mes", "sur", "pour", "est", "plait", "peux", "avec", "dans")}


_CONTRAIRES = [(r"\b(?:ouvr|lanc|demarr)", r"\b(?:ferm|arret|quitt)"), (r"\b(?:mont|augment)", r"\b(?:baiss|diminu)"), (r"\ballum", r"\b(?:etein|eteign)"),
               (r"\bactiv", r"\bdesactiv"), (r"\b(?:met[st]?|ajout)\b", r"\b(?:enlev|retir|supprim)"), (r"\bagrandi", r"\b(?:redui|retreci)")]


def _proches(a, b):
    a, b = (simple(re.sub(r"\[[^\]]*\]", " ", str(x or ""))) for x in (a, b))
    if not a or not b or _REPETABLES.search(a):
        return False
    for x, y in _CONTRAIRES:                                 # « ouvre X » puis « ferme X » : deux demandes différentes
        if re.search(x, a) and re.search(y, b) or re.search(y, a) and re.search(x, b):
            return False
    if difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.8:
        return True
    x, y = _mots(a), _mots(b)
    return len(x) >= 2 and len(y) >= 2 and len(x & y) / min(len(x), len(y)) >= 0.75


def _contresens(d, r, module):
    mots = len(d.split())
    m = simple(module)
    if m == "volume" and (_POSSESSIF.search(d) and "volume" not in d or mots >= 9 or "?" in d):
        return "le volume a changé alors que la phrase parlait d'autre chose"
    if m == "volume":
        n, v = re.search(r"\b(?:a|sur) (\d{1,3})", d), re.search(r"volume a (\d{1,3})", r)
        if n and v and n.group(1) != v.group(1):
            return f"volume demandé à {n.group(1)}, mis à {v.group(1)}"
    if m == "discord" and "invitation" in r and re.search(r"\bouvr\w*\b.{0,12}\bdiscord\b", d) and "serveur" not in d:
        return "l'invitation s'ouvre au lieu de l'application Discord"
    if re.search(r"\bparametres?\b.{0,20}\b(?:windows|pc|ordi\w*)\b", d) and "mes reglages" in r:
        return "les réglages de Jarvis s'ouvrent au lieu de ceux de Windows"
    if re.search(r"\b(?:sauf|a part|excepte|hormis)\b", d) and re.search(r"\best ferme\b|\bje ferme\b", r):
        return "« sauf » n'a pas été respecté"
    if re.search(r"\bton (?:widget|reacteur|cercle)\b", d) and "la fenetre" in r:
        return "l'action a visé une fenêtre au lieu du réacteur"
    if re.search(r"\bet (?:tu )?(?:ecri\w*|note\w*|tape\w*)\b|\best ecrit?s?\b.{0,12}\b(?:dedans|je|j')", d) and re.search(r"\bj'ouvre le bloc-notes", r) and "ecri" not in r:
        return "le bloc-notes s'ouvre, mais rien n'est écrit"
    if mots >= 14 and m.startswith(_AGIT) and re.search(r"\b(?:j'ouvre|je ferme|je lance|volume a|je suis (?:deja )?a jour|passe en|c'est fait)\b", r):
        return "une longue phrase a déclenché une action"
    return ""


def motif(demande, reponse, module=""):
    """« incomprise », « contestee » (mal ou pas exécutée) ou "" : ce que la réponse dit à elle seule."""
    dem, rep = simple(demande), simple(reponse)
    if _PLAINTE.search(dem) and not _POLI.search(dem):
        return "contestee"
    if _NON_COMPRISE.search(rep):
        return "incomprise"
    return "contestee" if _contresens(dem, rep, module) or _NON_FAITE.search(rep) or _ASSISTANT.search(rep) else ""


def motif_suite(avant, apres):
    """La phrase d'après montre-t-elle que la réponse d'avant était ratée ? « contestee », « redite » ou ""."""
    s = simple(apres)
    if s and not _POLI.search(s) and (_PROTESTE.search(s) or _PLAINTE.search(s)):
        return "contestee"
    return "redite" if _proches(avant, apres) else ""
