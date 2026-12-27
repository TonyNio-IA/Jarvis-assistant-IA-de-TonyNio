# -*- coding: utf-8 -*-
"""2.23 (n° 20, 76) : la recherche des réglages, classée. Le résultat le plus proche passe en premier ; les mots d'un débutant
(« il ne m'entend pas », « le rond est trop gros ») mènent à la bonne page ; une petite faute de frappe ne gêne pas."""
import ast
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


# ---------- 2.24 : tous les mots des pages, lus dans leur code ----------
# Lire le code, pas l'écran : seuls les textes écrits par nous entrent dans la recherche. Ce qui est propre à la personne
# (adresse mail, prénom, nom d'appareil, souvenir) est une variable : il devient « … » et n'est jamais indexé.
_TROU = "\0"
_APPELS = {"Label": (), "Button": (), "Checkbutton": (), "bouton": (1,), "Bouton": (2,), "titre": (1,), "carte": (0, 1, 2), "carte_action": (0, 1, 2),
           "texte": (1,), "appareil": (0,)}
_BOUTONS = ("bouton", "Bouton", "Button", "Checkbutton")


class Fiche:
    """Un texte d'une page. texte : ce que montre le résultat ; section et cible : où descendre ; mots : ce qui se cherche."""
    __slots__ = ("texte", "page", "section", "cible", "mots", "racines")

    def __init__(self, texte, page, section, cible, contenu):
        self.texte, self.page, self.section, self.cible = texte, page, section, cible
        self.mots = mots(contenu)
        self.racines = {_racine(x) for x in self.mots}


def _textes(e, noms):
    """Les textes possibles d'une expression du code ; une partie calculée devient un trou."""
    if isinstance(e, ast.Constant):
        return [e.value] if isinstance(e.value, str) else [_TROU]
    if isinstance(e, ast.JoinedStr):
        return ["".join(v.value if isinstance(v, ast.Constant) else _TROU for v in e.values)]
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
        return [a + b for a in _textes(e.left, noms) for b in _textes(e.right, noms)][:16]
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mod):
        return [re.sub(r"%[ds]", _TROU, a) for a in _textes(e.left, noms)]
    if isinstance(e, ast.IfExp):
        return _textes(e.body, noms) + _textes(e.orelse, noms)
    if isinstance(e, (ast.Name, ast.Attribute)):
        v = noms.get(e.id if isinstance(e, ast.Name) else e.attr)
        return [v] if isinstance(v, str) else list(v) if isinstance(v, list) and all(isinstance(x, str) for x in v) else [_TROU]
    return [_TROU]


def _valeurs(e, noms):
    """Les éléments d'une liste écrite dans le code, ou d'une constante connue (NUIT_AUTO, COINS…)."""
    if isinstance(e, ast.Call) and getattr(e.func, "id", "") == "list" and e.args:
        return _valeurs(e.args[0], noms)
    if isinstance(e, (ast.List, ast.Tuple)):
        return [t for x in e.elts for t in _textes(x, noms)]
    if isinstance(e, (ast.Name, ast.Attribute)):
        v = noms.get(e.id if isinstance(e, ast.Name) else e.attr)
        return list(v) if isinstance(v, (list, tuple, dict)) else []
    return []


def _propre(t):
    return " ".join(t.replace(_TROU, "…").strip("✓✖⏳⏸←▾▸ \n").split())


def lire_pages(chemins, fonction_page, cles=(), connus=None, departs=None, ailleurs=None):
    """(fiches, sections des réglages) : chaque texte montré par les pages, avec sa page et sa section.
    fonction_page : fonction -> page ; cles : les clés de REGLAGES ; connus : constantes utiles ; departs : fonction -> section où
    elle dessine ; ailleurs : section qui n'est pas toujours à l'écran -> section où descendre."""
    fiches, ou, vues = [], {}, set()
    departs, ailleurs = departs or {}, ailleurs or {}

    def ajouter(e, contenu, seul, bouton=False):
        section = ailleurs.get(e["section"], e["section"])
        propre = _propre(contenu)
        if contenu.startswith("←") or len(re.sub(r"[^a-zà-ÿ]", "", propre.lower())) < 3 or (propre.endswith("…") and not bouton):
            return
        entier = seul and _TROU not in contenu and len(propre) <= 80 and section == e["section"]
        nom = ((section or e["page"]) + " › " + propre if section or bouton else propre) if entier else section
        if (nom, e["page"], propre) not in vues:
            vues.add((nom, e["page"], propre))
            fiches.append(Fiche(nom, e["page"], section, propre if entier else None, section + " " + propre))

    def visiter(n, e, noms):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            dedans = dict(e)
            if n.name in fonction_page:
                dedans.update(page=fonction_page[n.name], section=departs.get(n.name, ""), si=False)
            noms = dict(noms)
            for x in n.body:
                visiter(x, dedans, noms)
            return
        if isinstance(n, ast.If):
            visiter(n.test, e, noms)
            avant, e["si"] = e["si"], True
            for x in n.body + n.orelse:
                visiter(x, e, noms)
            e["si"] = avant
            return
        if isinstance(n, ast.For):
            source, cible = _valeurs(n.iter, noms), n.target
            if isinstance(cible, ast.Name):
                noms[cible.id] = [x for x in source if isinstance(x, str)]
            elif isinstance(cible, ast.Tuple):
                for i, c in enumerate(cible.elts):
                    noms[getattr(c, "id", "")] = [x[i] for x in source if isinstance(x, tuple) and len(x) > i and isinstance(x[i], str)]
        if isinstance(n, ast.Assign) and e["page"] and isinstance(n.targets[0], ast.Name):      # detail = "…" puis Label(text=detail)
            noms[n.targets[0].id] = _textes(n.value, noms)
        if isinstance(n, ast.Constant) and e["page"] and n.value in cles:
            ou.setdefault(n.value, (e["page"], e["section"]))
        if isinstance(n, ast.Call) and e["page"]:
            nom = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if nom in ("section", "groupe") and n.args and isinstance(n.args[0], ast.Constant):
                e["section"], e["libelle"] = str(n.args[0].value), ""
                s = ailleurs.get(e["section"], e["section"])
                fiches.append(Fiche(s, e["page"], s, None, e["section"]))
            elif nom == "remise_page":
                fiches.append(Fiche(e["page"] + " › Remettre cette page par défaut", e["page"], "", "Remettre cette page par défaut",
                                    e["page"] + " remettre cette page par défaut"))
                return
            elif nom == "choix" and len(n.args) > 2 and e["libelle"]:
                options = [x for x in _valeurs(n.args[2], noms) if isinstance(x, str) and _TROU not in x]
                if options:
                    s = e["section"]
                    fiches.append(Fiche(s + " › " + e["libelle"], e["page"], s, e["libelle"], s + " " + e["libelle"] + " " + " ".join(options)))
            elif nom in _APPELS:
                quoi = [n.args[i] for i in _APPELS[nom] if len(n.args) > i] or [k.value for k in n.keywords if k.arg == "text"]
                for x in quoi:
                    lus = _textes(x, noms)
                    for t in lus:
                        fixe = len(lus) == 1 or isinstance(x, ast.Name)
                        ajouter(e, t, nom != "titre" and fixe and (nom in _BOUTONS or not e["si"]), nom in _BOUTONS)
                    if nom in ("Label", "appareil") and len(lus) == 1 and _TROU not in lus[0] and len(lus[0]) <= 80:
                        e["libelle"] = _propre(lus[0])
        for x in ast.iter_child_nodes(n):
            visiter(x, e, noms)

    for chemin in chemins:
        try:
            with open(chemin, encoding="utf-8") as f:
                arbre = ast.parse(f.read())
        except (OSError, SyntaxError, ValueError):
            continue
        noms = dict(connus or {})
        for n in arbre.body:                          # les textes rangés en haut du fichier (la page du soutien)
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
                lus = _valeurs(n.value, noms) or _textes(n.value, noms)
                noms.setdefault(n.targets[0].id, [x for x in lus if isinstance(x, str) and _TROU not in x])
        visiter(arbre, {"page": None, "section": "", "libelle": "", "si": False}, noms)
    return fiches, ou


# Libellés statiques seulement. Les recherches et les résultats des membres ne
# sont pas gardés. Les pages autorisées sont recalculées avant chaque appel.
from functools import lru_cache


@lru_cache(maxsize=3)
def _repertoire_mots(index, fiches):
    exact, racines, initiales, tailles = {}, {}, {}, []
    for i, liste in enumerate([mots(t) for t, _ in index] + [f.mots for f in fiches]):
        tailles.append(len(liste))
        for mot in set(liste):
            exact.setdefault(mot, []).append(i)
            racines.setdefault(_racine(mot), []).append(i)
    for mot in exact:
        initiales.setdefault(mot[0], []).append(mot)
    return exact, racines, initiales, tailles


def _poids_224(voulus, index, fiches):
    # Même hiérarchie que _note. Un mot commun à plusieurs lignes est
    # rapproché une seule fois du mot recherché, dans le même sens.
    try:
        exact, racines, initiales, tailles = _repertoire_mots(tuple(index), tuple(fiches))
    except TypeError:  # liste mutable fournie par un ancien appel
        exact, racines, initiales, tailles = _repertoire_mots.__wrapped__(index, fiches)
    scores = {}
    for mot in voulus:
        note = dict.fromkeys(exact.get(mot, ()), 1.0)
        for i in racines.get(_racine(mot), ()):
            note.setdefault(i, 0.9)
        if len(mot) >= 4:
            for candidat in initiales.get(mot[0], ()):
                if candidat == mot:
                    continue
                if candidat.startswith(mot):
                    valeur = 0.7
                elif (len(mot) >= 5 and abs(len(mot) - len(candidat)) <= 2 and
                      difflib.SequenceMatcher(None, mot, candidat).ratio() >= 0.78):
                    valeur = 0.6
                else:
                    continue
                for i in exact[candidat]:
                    if note.get(i, 0) < valeur:
                        note[i] = valeur
        for i, score in note.items():
            scores[i] = scores.get(i, 0.0) + score
    return scores, tailles


def chercher(requete, index, pages_connues=None, fiches=()):
    """[(texte, page)] du plus proche au moins proche, sans doublon. index : [(texte, page)], les commandes de l'aide en « Aide ».
    fiches (2.24) : les autres textes des pages ; ils passent après les réglages et les mots-clés."""
    index = list(index)
    pages_connues = pages_connues or {p for _, p in index}
    termes = mots(requete)
    phrase = " ".join(termes)
    trouves = [(3 - i * 0.001, t, p) for i, (motif, p, t) in enumerate(_SOUCIS) if p in pages_connues and motif.search(phrase)]
    voulus = [m for m in termes if m not in _INUTILES and len(m) > 1] or [m for m in termes if m not in _VIDES] or termes
    if voulus:
        fiches = tuple(fiches)
        scores, tailles = _poids_224(voulus, index, fiches)
        for i in sorted(scores):
            points = scores[i]
            if i < len(index):
                texte, page = index[i]
                if points >= 0.6 * max(1, len(voulus) - 1):
                    poids = 0.45 if page == "Aide" and i and "«" in texte else 1.0
                    trouves.append((poids * points / len(voulus) * (1 + 0.35 / (1 + tailles[i] / 4)) - i * 1e-5, texte, page))
            elif points >= 0.6 * len(voulus):
                k = i - len(index)
                f = fiches[k]
                trouves.append((0.6 * points / len(voulus) * (1 + 0.35 / (1 + tailles[i] / 4)) - k * 1e-5, f.texte, f.page))
    vus, sortie = set(), []
    for _, texte, page in sorted(trouves, key=lambda x: -x[0]):
        if (texte, page) not in vus:
            vus.add((texte, page))
            sortie.append((texte, page))
    return sortie
