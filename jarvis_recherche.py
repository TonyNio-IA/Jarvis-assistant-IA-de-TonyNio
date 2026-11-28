# -*- coding: utf-8 -*-
"""
JARVIS - chercher tout seul la réponse à une question, sans Claude ni autre assistant (1.72).

Vu dans les rapports : « explique-moi le théorème de Pythagore », « combien mesure la tour Eiffel », « quelle est la
capitale de l'Australie », « qui a inventé l'imprimerie »... restaient sans réponse sans Claude. Jarvis cherche donc
lui-même dans Wikipédia en français (gratuit, sans compte ni clé) :
  - il repère le sujet de la question, et ce qu'on veut savoir dessus (la capitale, la hauteur, qui l'a inventé...) ;
  - il lit la phrase de l'article qui y répond, ou le début de l'article ;
  - il vérifie que l'article parle bien du sujet demandé : s'il n'est pas sûr, il ne dit rien (None), et Jarvis
    propose sa recherche Google habituelle.
Jamais pour une question sur la personne ou sur Jarvis (« tu », « je »), ni sur le moment présent (actualités, météo,
« qui est le président »...). Une seule question à la fois, cinq secondes au plus par appel à Wikipédia.
"""

import json
import re
import threading
import urllib.parse
import urllib.request

import jarvis_wikipedia as wiki

DELAI = 5
SOURCE = wiki.SOURCE                       # « C'est ce que dit Wikipédia. »

_DE = r"(?:de la |de l'|du |des |de |d'|en |au |aux |à |a )"
_DET = r"(?:le |la |les |l'|un |une |des |du |de |d')?"
_FIN = r"(?:\s+(?:comme si|en (?:quelques|deux|trois) mots|simplement|en gros|stp|s'il te pla[iî]t|s'il vous pla[iî]t)\b.*)?$"

# (motif, mots que la phrase de l'article doit contenir pour répondre, ou None : le début de l'article suffit)
_FORMES = [
    (r"(?:quelle est |c'est quoi |donne-moi |dis-moi )?la capitale " + _DE + r"(?P<s>.+)", ("capitale",)),
    (r"combien (?:d'habitants|de personnes) (?:y a-t-il |vivent |habitent |compte |a )?" + _DE + r"?(?P<s>.+)",
     ("habitants", "population")),
    (r"(?:quelle est |c'est quoi )?la population " + _DE + r"(?P<s>.+)", ("habitants", "population")),
    (r"combien (?:mesure|fait|pèse|pese|mesurent|pèsent) " + _DET + r"(?P<s>.+)",
     ("mètres", "metres", "mesure", "hauteur", "haut", "kilomètres", "kg", "kilogrammes", "tonnes", "longueur")),
    (r"(?:quelle est |c'est quoi )?la (?:hauteur|taille) " + _DE + r"(?P<s>.+)", ("mètres", "metres", "hauteur", "haut", "mesure")),
    (r"(?:quelle est |c'est quoi )?la (?:longueur) " + _DE + r"(?P<s>.+)", ("kilomètres", "km", "longueur", "long")),
    (r"(?:quelle est |c'est quoi )?la (?:superficie|surface) " + _DE + r"(?P<s>.+)", ("km2", "km²", "superficie", "kilomètres carrés")),
    (r"(?:quelle est |c'est quoi )?l'altitude " + _DE + r"(?P<s>.+)", ("altitude", "mètres", "metres")),
    (r"qui a (?P<v>inventé|invente|créé|cree|découvert|decouvert|écrit|ecrit|peint|composé|compose|construit|fondé|fonde|"
     r"réalisé|realise|conçu|concu) " + _DET + r"(?P<s>.+)", None),
    (r"(?:quand|en quelle année) (?:a été |est |fut |ont été |sont )?(?P<v>construite?s?|inventée?s?|née?|morte?|décédée?|"
     r"créée?s?|fondée?s?|découverte?s?|écrite?|peinte?|ouverte?|inaugurée?) " + _DET + r"(?P<s>.+)", None),
    (r"(?:quand|en quelle année) (?P<s>.+?) (?:a|ont) été (?P<v>construite?s?|inventée?s?|créée?s?|fondée?s?|découverte?s?|"
     r"écrite?|peinte?|ouverte?)", None),
    (r"(?:où|ou) (?:se trouve|se situe|est situé|est située|sont situés|est|sont) " + _DET + r"(?P<s>.+)",
     ("situé", "située", "se trouve", "situe", "dans", "au ", "en ")),
    (r"(?:explique(?:-moi| moi|-nous)?|expliquez(?:-moi)?|décris(?:-moi)?|décrivez(?:-moi)?)\s+(?:ce qu'est |ce que sont |ce que c'est |"
     r"comment fonctionne |comment marche )?" + _DET + r"(?P<s>.+)", None),
    (r"comment (?:fonctionne|marche|fonctionnent|marchent) " + _DET + r"(?P<s>.+)", None),
    (r"(?:à|a) quoi (?:sert|servent) " + _DET + r"(?P<s>.+)", None),
    (r"(?:raconte|dis|parle)(?:-moi| moi)? (?:l'histoire|tout) " + _DE + r"(?P<s>.+)", None),
    (r"(?:quel|quelle|quels|quelles) (?:est|sont|était|étaient) (?!(?:la |le |l')?(?:date|jour|heure|mois|année|saison|"
     r"température|meilleure?|pire|différence)\b)" + _DET + r"(?P<s>.+)", None),
    (r"(?:cherche|recherche|trouve)(?:-moi| moi)?(?: sur (?:internet|google|wikipédia|wikipedia))? (?:des informations |des infos |ce que c'est |)"
     r"(?:sur |à propos de |a propos de )?" + _DET + r"(?P<s>.+)", None),
]
_FORMES = [(re.compile(r"^\W*(?:jarvis\W+)?(?:est-ce que tu (?:peux|pourrais|sais) |tu (?:peux|pourrais|sais) |peux-tu |sais-tu |"
                       r"dis-moi |dites-moi |)?(?:" + m + r")" + _FIN, re.I), mots) for m, mots in _FORMES]

_INDICES_VERBE = {"invent": ("invent", "inventeur", "conçu", "mis au point", "créé"), "cré": ("créé", "créée", "créateur", "fondé", "fondateur"),
                  "cree": ("créé", "créateur", "fondé"), "découv": ("découv",), "decouv": ("découv",), "écri": ("écrit", "auteur", "roman"),
                  "ecri": ("écrit", "auteur"), "peint": ("peint", "peintre", "tableau"), "compos": ("compos",), "constr": ("constru", "bâti", "érigé"),
                  "fond": ("fondé", "fondée", "fondateur", "créé"), "réalis": ("réalis",), "realis": ("réalis",), "con": ("conçu", "concepteur"),
                  "né": ("né ", "née ", "naissance"), "nee": ("né ", "née "), "mort": ("mort", "décédé", "meurt", "mourut"),
                  "décéd": ("mort", "décédé", "meurt"), "ouvert": ("ouvert", "inaugur"), "inaugur": ("inaugur", "ouvert")}

# Questions sur la personne, sur Jarvis, ou sur le moment présent : pas pour une encyclopédie
_PERSONNEL = re.compile(r"\b(?:tu|toi|te|t'|ton|ta|tes|je|j'|moi|mon|ma|mes|nous|notre|nos|vous|votre|vos)\b", re.I)
_POLI = re.compile(r"\b(?:dis-moi|dites-moi|explique-moi|expliquez-moi|raconte-moi|parle-moi|décris-moi|décrivez-moi|cherche-moi|"
                   r"trouve-moi|est-ce que tu (?:peux|pourrais|sais)|tu (?:peux|pourrais|sais)|peux-tu|sais-tu|s'il te pla[iî]t|"
                   r"s'il vous pla[iî]t|comme si j'étais [^,.?!]+)", re.I)
_MOMENT = re.compile(r"\b(?:aujourd'hui|demain|hier|ce soir|ce matin|maintenant|actuel\w*|en ce moment|cette (?:année|semaine)|"
                     r"dernières? nouvelles|actualit\w+|météo|meteo|quel temps|heure|score|résultat du match|prix de|cours de)\b", re.I)
_VIDES = wiki._VIDES | {"est", "sont", "qui", "que", "quoi", "quel", "quelle", "quels", "quelles", "comment", "pourquoi", "combien",
                        "ou", "où", "quand", "c'est", "cest", "il", "elle", "y", "a", "t", "fait", "faire", "moi", "dis", "explique",
                        "raconte", "parle", "cherche", "trouve", "sur", "internet", "google", "stp", "plait", "plaît"}


def _demande_propre(brut):
    t = str(brut or "").replace("’", "'").strip()
    t = re.sub(r"\bc\s?est\b", "c'est", t, flags=re.I)
    t = re.sub(r"\bqu\s?est[- ]ce\b", "qu'est-ce", t, flags=re.I)
    return " ".join(t.split()).strip(" ?!.,;:«»\"")


def analyser(brut):
    """(sujet, mots qui répondent, verbe) pour une question de savoir, ou None."""
    t = _demande_propre(brut)
    if not t or len(t.split()) > 25 or _MOMENT.search(t):
        return None
    for motif, mots in _FORMES:
        m = motif.match(t)
        if m:
            s = m.group("s").strip(" ?!.,;:«»\"")
            s = re.sub(r"\s+(?:comme si|s'il te pla[iî]t|stp)\b.*$", "", s, flags=re.I).strip()
            if not s or len(s.split()) > 8 or _PERSONNEL.search(s) or _MOMENT.search(s):
                return None
            verbe = (m.groupdict().get("v") or "").lower()
            return s, mots, verbe
    s = wiki.sujet(t)                       # « qui est... », « c'est quoi... », « parle-moi de... »
    if s:
        return s, None, ""
    return None


def _phrases(texte):
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÊÀÂÎÔÛÇ0-9«])", texte or "") if p.strip()]


def _article(titre_ou_sujet, long=False):
    """(titre, texte de l'introduction) du meilleur article, sans résumer, ou None."""
    parametres = {"action": "query", "format": "json", "generator": "search", "gsrsearch": titre_ou_sujet, "gsrlimit": "1",
                  "gsrnamespace": "0", "prop": "extracts|pageprops", "exintro": "1", "explaintext": "1",
                  "exsentences": "20" if long else "4", "redirects": "1", "ppprop": "disambiguation"}
    requete = urllib.request.Request(wiki.ADRESSE + "?" + urllib.parse.urlencode(parametres), headers={"User-Agent": wiki.AGENT})
    with urllib.request.urlopen(requete, timeout=DELAI) as r:
        donnees = json.load(r)
    pages = list((donnees.get("query") or {}).get("pages", {}).values())
    if not pages or "disambiguation" in (pages[0].get("pageprops") or {}):
        return None
    titre, texte = str(pages[0].get("title") or ""), str(pages[0].get("extract") or "")
    if not titre or len(texte) < 40:
        return None
    voulu = [m for m in wiki._simple(titre_ou_sujet).split() if m not in wiki._VIDES and len(m) > 1]
    dans_titre = set(wiki._simple(titre).split())
    trouve = dans_titre | set(wiki._simple(texte).split())
    if not voulu or sum(1 for m in voulu if m in trouve) * 2 < len(voulu) or not any(m in dans_titre for m in voulu):
        return None                          # l'article ne parle pas du sujet demandé
    return titre, texte


_NUMERIQUES = {"mètres", "metres", "habitants", "population", "kilomètres", "km", "km2", "km²", "altitude", "kg", "tonnes", "longueur",
               "superficie", "hauteur", "mesure"}
_MESURE = re.compile(r"\d[\d\s,.]*\s*(?:m\b|mètres|metres|km|kilomètres|km²|km2|habitants|millions|milliards|kg|kilogrammes|tonnes)",
                     re.I)


_CAPITALE = re.compile(r"\b(?:est la capitale|a pour capitale|pour capitale|capitale (?:est|:)|sa capitale,? \w+|capitale f[ée]d[ée]rale est)",
                       re.I)
_PRONOM = re.compile(r"^(?:Son|Sa|Ses|Il|Elle|Ils|Elles|Celui-ci|Celle-ci)\b")


def _avec_sujet(phrase, titre):
    """« Son altitude est établie à 8 849 mètres » ne dit pas de quoi on parle : « Everest : son altitude... »."""
    if titre and _PRONOM.match(phrase):
        return f"{titre} : {phrase[0].lower()}{phrase[1:]}"
    return phrase


def _ciblee(s, cibles):
    """Une seconde recherche, avec le mot qu'on veut (« capitale Australie ») : la phrase qui contient à la fois le sujet
    et ce mot, dans le premier article trouvé (Canberra, Gutenberg...). None si rien de sûr."""
    try:
        parametres = {"action": "query", "format": "json", "generator": "search", "gsrsearch": f"{cibles[0]} {s}", "gsrlimit": "3",
                      "gsrnamespace": "0", "prop": "extracts|pageprops", "exintro": "1", "explaintext": "1", "exsentences": "8", "exlimit": "3",
                      "redirects": "1", "ppprop": "disambiguation"}
        requete = urllib.request.Request(wiki.ADRESSE + "?" + urllib.parse.urlencode(parametres), headers={"User-Agent": wiki.AGENT})
        with urllib.request.urlopen(requete, timeout=DELAI) as r:
            pages = sorted((json.load(r).get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    except Exception as erreur:
        print("Recherche ciblée :", type(erreur).__name__, erreur)
        return None
    voulu = [m for m in wiki._simple(s).split() if m not in wiki._VIDES and len(m) > 2]
    if not voulu:
        return None
    meme = wiki._simple(s)                  # l'article du sujet lui-même en dernier : on l'a déjà lu
    pages = sorted(pages[:3], key=lambda p: 1 if wiki._simple(str(p.get("title") or "")) == meme else 0)
    for page in pages:
        if "disambiguation" in (page.get("pageprops") or {}):
            continue
        for phrase in _phrases(str(page.get("extract") or "")):
            simple = wiki._simple(phrase)
            if "capitale" in cibles and not _CAPITALE.search(phrase):
                continue
            if all(m in simple for m in voulu) and any(c.lower() in phrase.lower() for c in cibles):
                propre = _nettoyer(phrase)
                if len(propre) > 20:
                    return str(page.get("title") or ""), propre[:450]
    return None


def _nettoyer(phrase):
    t = re.sub(r"\[[^\]]{0,12}\]", "", phrase)
    for _ in range(3):
        t = re.sub(r"\s*\([^()]*\)", "", t)
    return re.sub(r"\s+([,.;:])", r"\1", " ".join(t.split()))


def _indices(verbe):
    for debut, mots in _INDICES_VERBE.items():
        if verbe.startswith(debut):
            return mots
    return ()


def _chercher(analyse):
    s, mots, verbe = analyse
    trouve = _article(s, long=bool(mots or verbe))
    if not trouve:
        proposee = wiki._suggestion(s)       # faute de frappe ou de reconnaissance
        if proposee:
            trouve = _article(proposee, long=bool(mots or verbe))
    if not trouve:
        return None
    titre, texte = trouve
    cibles = tuple(mots or ()) + _indices(verbe)
    if cibles:
        candidates = [ph for ph in _phrases(texte) if any(c.lower() in ph.lower() for c in cibles)]
        if "capitale" in cibles:             # « la capitale australienne » ne dit pas laquelle c'est
            candidates = [ph for ph in candidates if _CAPITALE.search(ph)]
        if mots and any(c in _NUMERIQUES for c in mots):      # une mesure, un nombre : la phrase qui le donne d'abord
            candidates.sort(key=lambda ph: 0 if _MESURE.search(ph) else 1)
        for phrase in candidates:
            propre = _avec_sujet(_nettoyer(phrase), titre)
            if len(propre) > 20:
                return titre, propre[:450]
        autre = _ciblee(s, cibles)          # « capitale Australie » -> l'article Canberra, « inventeur imprimerie »...
        if autre:
            return autre
        if mots:                             # on voulait un chiffre précis et l'article ne le donne pas tout de suite
            return None
    return titre, wiki._resume(texte)


def repondre(brut, patienter=None):
    """La phrase à dire (avec la source), ou None : pas une question de savoir, rien de sûr, pas d'Internet."""
    analyse = analyser(brut)
    if not analyse:
        return None
    retour = {}

    def travail():
        try:
            retour["r"] = _chercher(analyse)
        except Exception as erreur:
            print("Recherche :", type(erreur).__name__, erreur)

    fil = threading.Thread(target=travail, daemon=True, name="recherche")
    fil.start()
    fil.join(wiki.DELAI_AVANT_PATIENCE)
    if fil.is_alive():
        try:
            (patienter or wiki.patienter or (lambda _p: None))(wiki.PHRASE_PATIENCE)
        except Exception:
            pass
    fil.join(DELAI * 2 + 1)
    resultat = retour.get("r")
    if not resultat or not resultat[1]:
        return None
    print("(Recherche : article «", resultat[0], "».)")
    return resultat[1] + SOURCE
