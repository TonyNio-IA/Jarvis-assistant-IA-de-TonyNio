# -*- coding: utf-8 -*-
"""2.23 (n° 20, 76) : la recherche des réglages, classée. Le résultat le plus proche passe en premier ; les mots d'un débutant
(« il ne m'entend pas », « le rond est trop gros ») mènent à la bonne page ; une petite faute de frappe ne gêne pas."""
import difflib
import re
import unicodedata

_VIDES = set("le la les un une des de du d l mon ma mes ton ta tes a au aux et ou en pour sur dans avec je j tu comment est c ce".split())
_INUTILES = _VIDES | set("il ne me m n pas plus trop que qui se s sa jarvis veux voudrais changer change mettre regler modifier faire fais quand cette cet ces tout "
                         "tous toute etre avoir ai as suis vous votre vos peut on y t".split())
_FINS = ("issements", "issement", "oiement", "ements", "ement", "ations", "ation", "oyer", "euses", "euse", "eurs", "eur", "ees", "ee", "er", "es", "e", "s", "x")
# soucis et mots de débutant -> page, texte montré
_SOUCIS = tuple((re.compile(m), p, t) for m, p, t in (
    (r"\b(?:entend|ecoute|comprend|capte)\w*\b.*\b(?:pas|mal|rien)\b|\bm entend|\bparler plus fort", "Son", "Micro"),
    (r"\bparl\w+ (?:trop$|trop (?:longtemps)?$|beaucoup|longtemps)|\btrop (?:long|bavard)|\breponses? (?:trop )?longues?|\breponses? courtes?", "Profils", "Caractère et longueur des réponses"),
    (r"\bparl\w+ (?:trop |plus |moins )?(?:vite|lentement)|\bvitesse (?:de )?(?:la )?(?:voix|parole)", "Son", "Voix : vitesse"),
    (r"\b(?:pas|plus) (?:de |le )?son\b|\bj entends (?:pas|rien)", "Son", "Volume et haut-parleur"),
    (r"\bvouvo\w+|\btuto(?:ie|ye|ient|iement|yer)\w*|\bme (?:dire|dise|dis) (?:tu|vous)", "Profils", "Tutoiement ou vouvoiement"),
    (r"\braccourcis?\b|\btouches?\b|\bclavier", "Aide", "Raccourcis du clavier"),
    (r"\bville\b|\bou j habite|\bmeteo de chez", "Profils", "Ma ville"),
    (r"\b(?:demarr\w+|lance\w*|ouvre) (?:pas )?(?:tout seul|avec (?:windows|le pc))|\bau demarrage", "Système", "Démarrage avec Windows"),
    (r"\bmise(?:s)? a jour|\bmettre a jour|\bversion", "À propos", "Mises à jour"),
    (r"\b(?:reacteur|cercle|rond)\b.*\b(?:grand|gros|petit)|\b(?:agrandir|rapetisser|reduire)\b.*\b(?:reacteur|cercle|rond)|\btaille du reacteur", "Réacteur", "Taille du réacteur"),
    (r"\benvo[iy]\w*|\bespionn\w+|\bvie privee|\bconfidentialite", "Rapports", "Ce que j'accepte d'envoyer"),
    (r"\bdeuxieme ecran|\bcache (?:mes|les) (?:icones|fenetres)|\bpremier plan", "Réacteur", "Réacteur au premier plan"),
    (r"\bdon$|\bdonner de l argent|\bpaypal|\bsoutenir", "Soutenir Jarvis", "Faire un don"),
    (r"\bsupprimer jarvis|\benlever jarvis|\bdesinstall", "À propos", "Désinstaller Jarvis")))


def mots(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t).lower().replace("’", "'").replace("œ", "oe")) if unicodedata.category(c) != "Mn")
    return [m for m in re.split(r"[^a-z0-9]+", t) if m]


def _racine(m):
    for f in _FINS:
        if m.endswith(f) and len(m) - len(f) >= 3:
            return m[:-len(f)]
    return m


def _note(m, ensemble, racines):
    if m in ensemble:
        return 1.0
    if _racine(m) in racines:
        return 0.9
    if len(m) >= 4 and any(x.startswith(m) for x in ensemble):
        return 0.7
    if len(m) >= 5 and any(abs(len(m) - len(x)) <= 2 and x[0] == m[0] and difflib.SequenceMatcher(None, m, x).ratio() >= 0.78 for x in ensemble):
        return 0.6
    return 0.0


def chercher(requete, index, pages_connues=None):
    """[(texte, page)] du plus proche au moins proche, sans doublon. index : [(texte, page)], les commandes de l'aide en « Aide »."""
    index = list(index)
    pages_connues = pages_connues or {p for _, p in index}
    phrase = " ".join(mots(requete))
    trouves = [(3 - i * 0.001, t, p) for i, (motif, p, t) in enumerate(_SOUCIS) if p in pages_connues and motif.search(phrase)]
    voulus = [m for m in mots(requete) if m not in _INUTILES and len(m) > 1] or [m for m in mots(requete) if m not in _VIDES] or mots(requete)
    if voulus:
        for k, (texte, page) in enumerate(index):
            ici = mots(texte)
            racines = {_racine(x) for x in ici}
            points = sum(_note(m, ici, racines) for m in voulus)
            if points and points >= 0.6 * max(1, len(voulus) - 1):
                poids = 0.45 if page == "Aide" and k and "«" in texte else 1.0
                trouves.append((poids * points / len(voulus) * (1 + 0.35 / (1 + len(ici) / 4)) - k * 1e-5, texte, page))
    vus, sortie = set(), []
    for _, texte, page in sorted(trouves, key=lambda x: -x[0]):
        if texte not in vus:
            vus.add(texte)
            sortie.append((texte, page))
    return sortie
