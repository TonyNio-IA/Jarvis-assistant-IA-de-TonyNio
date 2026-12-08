# -*- coding: utf-8 -*-
"""JARVIS - les infos du jour, lues par Jarvis lui-même (07/12/2026).

Vu dans les conversations : « Peux-tu me mettre les infos ? » lançait une vidéo YouTube sur le cépage,
Gemini et l'IA locale répondaient « je ne peux pas consulter les actualités », et Claude donnait des articles
de plusieurs jours. Jarvis lit donc directement les titres du jour (flux RSS de franceinfo et du Monde,
voir jarvis_sources : seulement les titres de moins de 30 heures) et les dit avec leur heure.
« les infos sur X / de X » (un sujet, une ville) restent à jarvis_recherche_web."""
import datetime
import re
import time

_POLI = r"(?:(?:est-ce que |est ce que )?(?:tu peux|peux-tu|peux tu|pourrais-tu|tu pourrais|tu veux bien|veux-tu)\s+)?"
_VERBE = (r"(?:(?:me |nous )?(?:mettre|mets|mets-moi|met|mais|lire|lis|lis-moi|dire|dis|dis-moi|donner|donne|"
          r"donne-moi|raconter|raconte|raconte-moi|annoncer|annonce|r[ée]sume|r[ée]sume-moi|fais-moi|fais)\s+)?")
# 08/12/2026 : « donne-moi les news », « les gros titres », « résume-moi l'actualité », « c'est quoi les infos
# aujourd'hui », « quoi de neuf dans le monde » (ce dernier donnait les nouveautés de Jarvis).
_QUOI = (r"(?:les |des |l'|la |le |un |une )?(?:infos?|informations|actualit[ée]s?|actus?|nouvelles|titres|news|"
         r"gros titres|journal|flash info|point (?:sur l'|de l')actualit[ée]|r[ée]sum[ée] de l'actualit[ée]|"
         r"derni[èe]res nouvelles)")
_FIN = (r"(?:\s+(?:du jour|d'aujourd'hui|aujourd'hui|de (?:ce )?(?:matin|midi|soir)|ce (?:matin|soir)|de la journée|"
        r"du moment|en france|dans le monde|en ce moment|s'il te pla[îi]t|stp))*")
INFOS = re.compile(r"^\W*(?:jarvis\W+)?(?:bonjour\W+)?" + _POLI + _VERBE + _QUOI + _FIN + r"\W*$")
QUESTION = re.compile(r"^\W*(?:jarvis\W+)?(?:quelles sont les|c'est quoi les|qu'est-ce qu'il y a (?:comme|dans les)|"
                      r"quoi de neuf dans les|il y a quoi (?:comme|dans les))\s+" + r"(?:infos?|informations|actualit[ée]s|actus?|nouvelles|news)"
                      + _FIN + r"\W*$|"   # « quoi de neuf ? » seul : la nouveauté de Jarvis (jarvis_maj), pas les infos
                      r"^\W*(?:jarvis\W+)?(?:qu'est-ce qui se passe|que se passe-t-il|quoi de neuf|quoi de nouveau|"
                      r"qu'est-ce qu'il y a de neuf) (?:dans le monde|en france|dans l'actualit[ée])(?: aujourd'hui)?\W*$")
NOMBRE = 5


def _titres():
    """[(moment, titre, média)] de moins de 30 heures, les plus récents d'abord ; [] sans Internet."""
    import jarvis_sources
    import email.utils
    import xml.etree.ElementTree as ET
    vus, tous = set(), []
    limite = time.time() - jarvis_sources.HEURES_ACTU * 3600
    for url in jarvis_sources.ACTUALITES:
        nom = "franceinfo" if "francetvinfo" in url else ("Le Monde" if "lemonde" in url else
                                                           re.sub(r"^https?://(?:www\.)?", "", url).split("/")[0])
        try:
            racine = ET.fromstring(jarvis_sources.lire(url).encode("utf-8"))
        except Exception as erreur:
            print("Infos illisibles :", url, erreur)
            continue
        for item in racine.iter("item"):
            titre = jarvis_sources._propre(item.findtext("title"))
            try:
                moment = email.utils.parsedate_to_datetime(item.findtext("pubDate")).timestamp()
            except Exception:
                continue                       # sans date, on ne sait pas si c'est d'aujourd'hui : on ne le dit pas
            cle = re.sub(r"\W+", "", titre.lower())[:40]
            if not titre or moment < limite or cle in vus:
                continue
            vus.add(cle)
            tous.append((moment, titre.rstrip(". "), nom))
    tous.sort(reverse=True)
    return tous


def _quand(moment):
    d = datetime.datetime.fromtimestamp(moment)
    heure = f"{d.hour} h {d.minute:02d}" if d.minute else f"{d.hour} h"
    if d.date() == datetime.date.today():
        return "à " + heure
    if d.date() == datetime.date.today() - datetime.timedelta(days=1):
        return "hier à " + heure
    return f"le {d.day}/{d.month} à {heure}"


def infos_du_jour():
    titres = _titres()
    if not titres:
        return "Je n'arrive pas à lire les actualités pour le moment. Vérifie la connexion Internet, puis redemande-moi."
    choisis = titres[:NOMBRE]
    medias = sorted({m for _, _, m in choisis})
    morceaux = [f"{titre}, {_quand(moment)}" for moment, titre, _ in choisis]
    return ("Voici les derniers titres de " + " et de ".join(medias) + " : " + " ; ".join(morceaux) + ".")


def commande(t):
    t = str(t or "").lower().replace("’", "'").strip()
    if INFOS.match(t) or QUESTION.match(t):
        return infos_du_jour()
    return None
