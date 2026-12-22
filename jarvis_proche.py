# -*- coding: utf-8 -*-
"""« Tu voulais dire : monte le son ? » : quand une phrase courte n'est comprise par aucune commande mais
ressemble de TRÈS près à une commande connue (un mot mal entendu par Whisper), Jarvis la propose, et ne la fait
qu'après un « oui ». Règles pour ne jamais faire de fausse proposition :
- seulement des phrases courtes (2 à 7 mots), jamais une question ouverte ;
- une ressemblance très forte (lettres ET mots), et nettement meilleure que la deuxième commande la plus proche ;
- seulement des commandes sans danger (rien qui éteint, efface ou envoie quelque chose)."""
import difflib
import re
import time
import unicodedata

# Commandes sûres, dites telles qu'un utilisateur les dirait. Chacune est vérifiée dans le bac à sable
# (tests\essai_proche_166.py) : Jarvis doit vraiment la traiter seul.
COMMANDES = [
    "monte le son", "baisse le son", "coupe le son", "remets le son", "mets le son à fond", "parle plus fort",
    "parle moins fort", "parle plus vite", "parle moins vite", "mets en pause", "reprends la lecture",
    "musique suivante", "musique précédente", "quelle heure est-il", "quel temps fait-il", "donne-moi la météo",
    "quelle est la date", "mets-toi à jour", "ouvre les réglages", "règle ton micro", "coupe le micro",
    "active le wifi", "désactive le wifi", "zoom avant", "zoom arrière", "fais une capture d'écran",
    "réduis la fenêtre", "agrandis la fenêtre", "ferme la fenêtre", "ouvre l'explorateur de fichiers",
    "ouvre le panneau de configuration", "ouvre le navigateur", "vide la corbeille", "verrouille l'ordinateur",
    "lis mes mails", "quels sont mes rappels", "qu'est-ce que tu sais faire", "active le bluetooth",
    "désactive le bluetooth", "augmente la luminosité", "baisse la luminosité", "mets le mode nuit",
]

_QUESTION = re.compile(r"^(?:qui|que|quoi|qu'|quel(?:le)?s? |comment|pourquoi|combien|ou |est ce|c'est quoi|dis moi)")
_DEBUT = re.compile(r"^(?:jarvis |s'il te plait |stp |euh |alors |bon |hey |ok )+")


def _norme(texte):
    t = unicodedata.normalize("NFD", (texte or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9' ]+", " ", t.replace("-", " "))
    t = re.sub(r"\s+", " ", t).strip()
    t = _DEBUT.sub("", t)
    return re.sub(r" (?:s'il te plait|stp|jarvis)$", "", t).strip()


_NORMES = [(_norme(c), c) for c in COMMANDES]


def _score(a, b):
    lettres = difflib.SequenceMatcher(None, a, b).ratio()
    mots = difflib.SequenceMatcher(None, a.split(), b.split()).ratio()
    return 0.7 * lettres + 0.3 * mots


_dernier_classement = ("", None)


def _classement(s):
    """Les commandes connues classées de la plus proche à la moins proche. Refonte : gardé pour la dernière phrase,
    car plus_proche() puis deux_proches() sont appelées sur la même phrase (avant : 2 fois le même calcul)."""
    global _dernier_classement
    if _dernier_classement[0] != s:
        _dernier_classement = (s, sorted(((_score(s, n), n, c) for n, c in _NORMES), reverse=True))
    return _dernier_classement[1]


def plus_proche(phrase):
    """La commande connue la plus proche, ou None si rien n'est assez sûr."""
    s = _norme(phrase)
    mots = s.split()
    if not 2 <= len(mots) <= 7:
        return None
    scores = _classement(s)
    meilleur, n, commande = scores[0]
    second = scores[1][0]
    if s == n:
        return None                       # déjà dite telle quelle : si elle n'a pas marché, la reproposer n'aide pas
    if _QUESTION.match(s) and not _QUESTION.match(n):
        return None                       # une question ne devient jamais un ordre
    if abs(len(mots) - len(n.split())) > 1:
        return None
    lettres = difflib.SequenceMatcher(None, s, n).ratio()
    # au moins le premier mot (le verbe, le plus souvent) doit se ressembler
    if difflib.SequenceMatcher(None, mots[0], n.split()[0]).ratio() < 0.6:
        return None
    if meilleur >= 0.80 and lettres >= 0.82 and meilleur - second >= 0.08:
        return commande
    return None


def deux_proches(phrase):
    """(commande 1, commande 2) quand la phrase ressemble autant à deux commandes connues qu'on ne peut pas choisir
    (« mets le son » : « remets le son » ou « mets le son à fond » ?), sinon None. Mêmes garde-fous que plus_proche."""
    s = _norme(phrase)
    mots = s.split()
    if not 2 <= len(mots) <= 7:
        return None
    scores = _classement(s)
    (m1, n1, c1), (m2, n2, c2) = scores[0], scores[1]
    if s == n1 or s == n2:
        return None
    if _QUESTION.match(s):
        return None                       # une question ne devient jamais un choix de commandes
    if min(m1, m2) < 0.78 or m1 - m2 >= 0.08:
        return None
    for n in (n1, n2):
        if abs(len(mots) - len(n.split())) > 2:
            return None
        if difflib.SequenceMatcher(None, mots[0], n.split()[0]).ratio() < 0.6:
            return None
    if difflib.SequenceMatcher(None, s, n1).ratio() < 0.78:
        return None
    return c1, c2


# ---------- « Tu veux X ou Y ? » : l'attente de la réponse ----------

DELAI_CHOIX_S = 25
_choix = {"options": None, "quand": 0.0, "executer": None, "redemande": False}
_PREMIER = {"premier", "premiere", "1", "un", "le premier", "la premiere", "celui la", "le un"}
_SECOND = {"deuxieme", "second", "seconde", "2", "deux", "le deuxieme", "la deuxieme", "le second", "la seconde", "l'autre",
           "l autre", "dernier", "derniere", "le dernier", "la derniere", "le deux"}
_RIEN = re.compile(r"^(?:non|nan|annule|laisse tomber|rien|aucun|aucune|ni l'un ni l'autre|peu importe|oublie|stop)\b")
_OUI = re.compile(r"^(?:oui|ouais|ok|d'accord|vas y|les deux|tous les deux|pareil|n'importe lequel)\b")


def _distinctifs(a, b):
    """Les mots de a qui n'ont aucun équivalent proche dans b."""
    mb = b.split()
    sortie = []
    for m in a.split():
        if not any(difflib.SequenceMatcher(None, m, x).ratio() >= 0.9 for x in mb):
            sortie.append(m)
    return sortie


def _retenir_choix(c1, c2, executer):
    _choix.update({"options": (c1, c2), "quand": time.time(), "executer": executer, "redemande": False})


def _oublier_choix():
    _choix.update({"options": None, "executer": None, "redemande": False})


def suite(t):
    """La phrase qui suit « Tu veux X ou Y ? » : choisit, redemande une fois, annule, ou laisse passer (None)."""
    if not _choix["options"]:
        return None
    if time.time() - _choix["quand"] > DELAI_CHOIX_S:
        _oublier_choix()
        return None
    c1, c2 = _choix["options"]
    n = _norme(t)
    n1, n2 = _norme(c1), _norme(c2)
    # Le verbe commun ne suffit pas si l'utilisateur nomme un autre appareil.
    n, n1, n2 = (re.sub(r"\bwi fi\b", "wifi", x) for x in (n, n1, n2))
    choisie = None
    if n in (n1, n2):
        choisie = c1 if n == n1 else c2
    elif n in _PREMIER:
        choisie = c1
    elif n in _SECOND:
        choisie = c2
    else:
        d1, d2 = _distinctifs(n1, n2), _distinctifs(n2, n1)
        mots_choix = re.sub(r"^(?:(?:oui|non|plutot|vas y|alors|la|le|celle|celui) )+", "", n)
        mots_choix = re.sub(r" (?:un peu|plutot)$", "", mots_choix)
        a = max([difflib.SequenceMatcher(None, m, x).ratio() for m in n.split() for x in d1] or [0.0])
        b = max([difflib.SequenceMatcher(None, m, x).ratio() for m in n.split() for x in d2] or [0.0])
        # « active » et « désactive » se ressemblent : on prend le mot qui colle le mieux, de nettement
        if (max(a, b) >= 0.8 and abs(a - b) >= 0.1
                and all(any(difflib.SequenceMatcher(None, mot, cible).ratio() >= 0.8
                            for cible in (n1 if a > b else n2).split()) for mot in mots_choix.split())):
            choisie = c1 if a > b else c2
    if choisie:
        executer = _choix["executer"]
        _oublier_choix()
        try:
            return executer([choisie]) or "Je n'ai pas réussi à le faire, redis-le-moi autrement."
        except Exception as erreur:
            print("Choix :", erreur)
            return None
    if _RIEN.match(n):
        _oublier_choix()
        return "D'accord, je ne fais rien."
    if _OUI.match(n) and not _choix["redemande"]:
        _choix["redemande"] = True
        _choix["quand"] = time.time()
        return f"Lequel : « {c1} » ou « {c2} » ?"
    _oublier_choix()                                   # autre chose : c'est une nouvelle demande
    return None


def proposer(textes, demander_confirmation, executer):
    """Propose la commande la plus proche ; « oui » la fait. Si deux commandes se valent, demande laquelle.
    Renvoie la phrase à dire, ou None."""
    for brut in textes:
        if not brut:
            continue
        commande = plus_proche(brut)
        if commande:
            demander_confirmation(lambda c=commande: executer([c]) or "Je n'ai pas réussi à le faire, redis-le-moi autrement.")
            return f"Tu voulais dire : « {commande} » ? Dis oui pour que je le fasse."
    for brut in textes:
        if not brut:
            continue
        deux = deux_proches(brut)
        if deux:
            _retenir_choix(deux[0], deux[1], executer)
            return f"Tu veux « {deux[0]} » ou « {deux[1]} » ?"
    return None
