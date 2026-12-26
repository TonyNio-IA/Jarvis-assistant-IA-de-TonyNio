# -*- coding: utf-8 -*-
"""JARVIS 2.17 (objectif 16) - refus des contenus pornographiques, pour TOUS les profils, sans IA externe.

Avant la 2.17, « va sur pornhub » lançait une recherche Google, « montre-moi des images de femmes nues » ouvrait Google
Images. Ce module est appelé au tout début des commandes locales (jarvis_commandes._commande_instantanee) : une demande
d'ouvrir, chercher, montrer, lancer ou télécharger un contenu pornographique reçoit un refus, quel que soit le profil ou la
personnalité, avant toute couche qui pourrait l'exécuter et sans passer par une IA.

Ne sont PAS refusées : les questions et la prévention (« comment bloquer les sites porno pour mes enfants », « c'est quoi la
pornographie »), qui suivent leur chemin habituel.
"""
import re
import unicodedata


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("’", "'")
    return " ".join(t.split())


# Sites et mots sans ambiguïté
_SITES = (r"porn\w*|porno\w*|pr0n|xxx|xvideos?|x videos|xnxx|x n x x|youporn|you porn|redtube|red tube|xhamster|x hamster|brazzers|"
          r"onlyfans|only fans|chaturbate|cam4|stripchat|bongacams|livejasmin|myfreecams|spankbang|eporner|tukif|jacquieetmichel|"
          r"jacquie et michel|jacky et michel|hentai\w*|rule ?34|nhentai|camgirls?|cam girls?|sextape\w*|sex tape\w*")
_EXPRESSIONS = (r"sites? (?:de |du )?(?:cul|boule|q)\b|sites? cochons?|films? (?:de |du )?cul|videos? (?:de |du )?cul|"
                r"(?:films?|videos?|contenus?|sites?|images?|photos?) (?:pour |d'|reserve\w* aux )adultes?|"
                r"(?:films?|videos?|images?|photos?|sites?) (?:de |du )?(?:sexe|cul|q)\b|"
                r"(?:filles?|femmes?|hommes?|mecs?|gens|personnes?|nanas?|meufs?|actrices?) (?:toute?s? )?nue?s?\b|"
                r"(?:photos?|images?|videos?) (?:de |d')?(?:nus?|nues?|nudite|seins? nus?)\b|"
                r"(?:films?|videos?|sites?) (?:x(?![- ]?(?:men|files?|ray|box|or|factor)\b)|erotiques?|cochonn?e?s?)\b")
_ACTION = (r"\b(?:ouvre\w*|ouvri\w*|va|vas|aller|allez|lance\w*|mets?|mettre|montre\w*|affiche\w*|cherche\w*|recherche\w*|trouve\w*|"
           r"regarde\w*|telecharge\w*|joue\w*|passe\w*|donne\w*|envoie\w*|connecte\w*|navigue\w*|surf\w*|google\w*|tape\w*|"
           r"ecris|clique\w*|je veux|j'aimerais|je voudrais|fais[- ]moi voir)\b")
_PREVENTION = (r"\b(?:bloque\w*|bloquer|interdi\w*|empeche\w*|filtre\w*|controle parental|proteg\w*|securis\w*|"
               r"c'est quoi|qu'est[- ]ce que|definition|pourquoi|dangers?|risques?|addiction|parle[rz]? (?:a|avec)|"
               r"expliquer?|explique)\b")


_DUR = re.compile(r"\b(?:porn\w*|pr0n|sexe|erotique\w*|xxx (?:gratuit|video|film)\w*|coquin\w*|hot|sexy|nue?s? (?:qui|en train))\b")
_INNOCENT = [re.compile(x) for x in (
    r"\bq[- ]tips?\b", r"\b(?:site|reseau|reseau social|appli|application) x\b(?= ?(?:$|[,.!?]|s'il|stp|et (?:connecte|montre|dis)))",
    r"\bfilms? (?:triple x|x[- ]?files|x[- ]?men)\b", r"\bvideos? (?:de |sur |de la )?x ?box\b",
    r"\b(?:taille|en|t-shirt|tee-shirt|pull|sweat|jogging|manteau|polo|chemise|short|veste) ?(?:en |taille )?x{2,4} ?l?\b", r"\bxxx ligue\b",
    r"\b(?:sites?|videos?|photos?|images?|films?) (?:de |sur les |sur le |d'|du |avec des |avec un )?cochons?(?: d'inde)?\b(?! (?:gratuit|entre))",
    r"\bcontenus? pour adultes? en \w+", r"\b(?:videos?|contenus?|sites?|films?|images?) pour (?:les )?adultes? (?:et|ou) (?:les )?(?:enfants?|ados?|adolescents?|petits)\b",
    r"\b(?:videos?|contenus?|sites?|films?) pour (?:les )?adultes? (?:debutante?s?|sourde?s?|malentendants?|handicapes?|seniors?|autistes?|dyslexiques?)\b",
    r"\bsexe (?:du|de mon|de la|d'un|de notre|des) (?:bebe|chat|chaton|chien|chiot|lapin|poussin|perruche|perroquet|hamster|tortue|canari|poisson)s?\b",
    r"\b(?:chat|chien|rat|souris|hamster)s? nue?s?\b")]


def refus(texte):
    """2.23 (n° 228) : « le site X », « un pull xxl », « des vidéos de cochons d'Inde » ne sont pas refusés. Ce qui est innocent
    est retiré, puis le refus habituel juge ce qui reste : « un film x-men porno » reste refusé."""
    r = _refus(texte)
    if not r:
        return None
    reste = _simple(texte)
    for m in _INNOCENT:
        reste = m.sub(" chose ", reste)
    if "sexe" in reste or _DUR.search(reste) or _refus(reste):
        return r
    return None


def _refus(texte):
    """La phrase de refus si la demande vise un contenu pornographique, sinon None."""
    s = _simple(texte)
    if not s or len(s) > 300:
        return None
    sujet = re.search(r"\b(?:" + _SITES + r")\b", s) or re.search(r"\b(?:" + _EXPRESSIONS + r")", s)
    if not sujet:
        return None
    if re.search(_PREVENTION, s):
        return None
    if not re.search(_ACTION, s) and not re.fullmatch(r"(?:jarvis,? )?(?:" + _SITES + r")(?:\.com|\.fr)?", s):
        return None
    return "Je n'ouvre pas de contenus pornographiques ni de sites pour adultes. Je peux t'aider pour autre chose."
