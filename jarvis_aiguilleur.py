# -*- coding: utf-8 -*-
"""
JARVIS 2 - l'aiguilleur : une ACTION + un OBJET.

Une demande courte comme « ferme l'Ordie », « met mon pc en veille » ou « ouvre ordinateur » n'était pas reconnue
(elle partait à l'IA, ou Jarvis cherchait un programme appelé « ordinateur »). L'aiguilleur y repère l'action
(fermer, ouvrir, lire, mettre...) et l'objet (l'ordinateur, un dossier, les mails...), avec les synonymes et les
erreurs habituelles de la reconnaissance vocale (« Ordie », « melles », « musices »), puis la traduit en une
commande que Jarvis connaît déjà (« éteins l'ordinateur »), qui garde ses confirmations.

Prudence : il ne traduit QUE si la phrase ne contient rien d'autre que l'action, l'objet et des petits mots
(politesse, articles, « Jarvis »...). Une question (« comment… », « pourquoi… »), une négation ou un mot de plus
qu'il ne connaît pas : il ne fait rien, la phrase suit son chemin habituel.
"""
import difflib
import re
import unicodedata

# ---------- les mots ----------
PETITS_MOTS = set("""
jarvis le la les l un une des du de d mon ma mes ton ta tes son sa ses ce cet cette ces moi me m toi te t s il
plait plaît stp svp merci peux peut pourrais pourrait pourriez pouvez tu vous est que qu je j veux voudrais voudrait
aimerais oui ok okay bon alors vas y allez maintenant vite en sur a au aux dans confirme svp please hein donc
""".split())
CLASSES = {
    "ouvrir": "ouvre ouvres ouvrir ouvrez ouver rouvre affiche afficher montre montrer accede acceder",
    "fermer": "ferme fermes fermer fermez quitte",
    "eteindre": "eteins eteint eteindre eteignez",
    "lire": "lis lire relis lit",
    "mettre": "mets met mettre lance lancer joue jouer passe ecouter",
    "pc": "pc ordi ordie ordis ordinateur ordinater",
    "veille": "veille",
    "dossier": "dossier repertoire",
    "musique": "musique musiques musices morceau chanson",
    "images": "images image photos photo",
    "telechargements": "telechargements telechargement",
    "documents": "documents document",
    "videos": "videos video",
    "mails": "mails mail emails email mels courriels",
    "notes": "notes",
    "reglages": "reglages reglage",
    "navigateur": "navigateur",
    "internet": "internet",
    "toutes": "toutes tout tous",
    "fenetres": "fenetres fenetre",
}
_CLASSE_DE = {mot: classe for classe, mots in CLASSES.items() for mot in mots.split()}
ACTIONS = {"ouvrir", "fermer", "eteindre", "lire", "mettre"}
# La correction des erreurs de la reconnaissance vocale ne touche QUE les objets (« Ordie », « melles », « musices »),
# jamais les verbes : le banc sur 21 203 phrases a montré « accélère » pris pour « accède », « pause » pour « passe »,
# « relie » (relier) pour « relis ». Les verbes mal écrits connus sont dans la liste (« ouver »).
_VOCABULAIRE = sorted(m for m, c in _CLASSE_DE.items() if c not in ACTIONS)
# des mots qui ressemblent à un mot connu mais veulent dire autre chose : jamais corrigés
_JAMAIS_CORRIGES = {"votes", "notre", "nottes", "mettre", "lance", "lancer", "photo", "faute", "mailles", "liste"}
# question, négation ou demande de conseil : la phrase n'est pas un ordre simple
_PAS_UN_ORDRE = {"comment", "pourquoi", "quand", "quoi", "combien", "ne", "n", "pas", "jamais", "plus", "rien", "si",
                 "aide", "faut", "dois", "faire"}

# ---------- les traductions : suite des CLASSES de la phrase (petits mots retirés) -> commande connue ----------
DOSSIERS = {"musique": "musique", "images": "images", "telechargements": "téléchargements",
            "documents": "documents", "videos": "vidéos"}
REGLES = [
    (("fermer", "pc"), "éteins l'ordinateur"),
    (("eteindre", "pc"), "éteins l'ordinateur"),
    (("ouvrir", "pc"), "ouvre ce pc"),
    (("mettre", "pc", "veille"), "mets le pc en veille"),
    (("pc", "veille"), "mets le pc en veille"),
    (("lire", "mails"), "lis mes mails"),
    (("ouvrir", "notes"), "ouvre mes notes"),
    (("ouvrir", "reglages"), "ouvre les réglages"),
    (("ouvrir", "navigateur"), "ouvre le navigateur"),
    (("ouvrir", "navigateur", "internet"), "ouvre le navigateur"),
    (("fermer", "toutes", "fenetres"), "ferme toutes les fenêtres"),
    (("mettre", "musique"), "mets de la musique"),
]
for _cle, _nom in DOSSIERS.items():
    REGLES.append((("ouvrir", _cle), f"ouvre le dossier {_nom}"))
    REGLES.append((("ouvrir", "dossier", _cle), f"ouvre le dossier {_nom}"))
_REGLES = dict(REGLES)


def _sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def mots(texte):
    """Les mots de la phrase, en minuscules, sans accents ni ponctuation (« l'Ordie. » -> ["l", "ordie"])."""
    t = _sans_accents(str(texte or "").lower())
    t = re.sub(r"\bce ?pc\b|\bcepc\b", " pc ", t)
    t = re.sub(r"\bmp ?3\b", " ", t)                   # « ouvre ses musiques MP3 »
    return re.findall(r"[a-z0-9]+", t)


def _classe(mot):
    if mot in _CLASSE_DE:
        return _CLASSE_DE[mot]
    if len(mot) < 4 or mot in _JAMAIS_CORRIGES:
        return None
    proche = difflib.get_close_matches(mot, _VOCABULAIRE, n=1, cutoff=0.8)   # « ordie », « melles », « musices »
    return _CLASSE_DE[proche[0]] if proche else None


def analyser(texte):
    """(suite des classes, mots inconnus) ; None si la phrase n'est pas un ordre simple."""
    ms = mots(texte)
    if not ms or len(ms) > 14 or any(m in _PAS_UN_ORDRE for m in ms):
        return None
    if any(m == "est" and (i + 1 >= len(ms) or ms[i + 1] != "ce") for i, m in enumerate(ms)):
        return None                                    # « le PC est en veille » : un constat, pas un ordre
    classes, inconnus = [], []
    for m in ms:
        if m in PETITS_MOTS and m not in _CLASSE_DE:
            continue
        c = _classe(m)
        if c is None:
            inconnus.append(m)
        elif not classes or classes[-1] != c:          # « ouvre ouvre » ne compte qu'une fois
            classes.append(c)
    return tuple(classes), inconnus


def traduire(texte):
    """La commande connue qui veut dire la même chose, ou None (rien de sûr : on ne touche à rien)."""
    a = analyser(texte)
    if not a:
        return None
    classes, inconnus = a
    if inconnus:
        return None
    canon = _REGLES.get(classes)
    if not canon or mots(canon) == mots(texte):        # déjà la commande connue : rien à traduire
        return None
    return canon
