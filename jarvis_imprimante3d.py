# -*- coding: utf-8 -*-
"""JARVIS - imprimantes 3D et connexion d'une imprimante (1.82, vu dans les rapports du PC 7912fb).

  - Imprimante 3D (Anycubic, Creality, Bambu Lab, Prusa, Elegoo...) : Jarvis ne sait pas la piloter ; il le dit
    clairement et ouvre le logiciel de l'imprimante s'il est installé (Anycubic Slicer Next, Bambu Studio...).
  - « Connecte-toi à mon imprimante » (papier) : Jarvis ouvre « Imprimantes et scanners » de Windows.
Rien n'est imprimé, rien n'est envoyé à l'imprimante.
"""
import glob
import os
import re

# marque ou modèle -> (nom à dire, mots du logiciel à chercher dans le menu Démarrer)
MARQUES = (
    (r"any ?cubic|kobra|photon|vyper|mega ?[sx]?\b", "Anycubic", ("anycubic",)),
    (r"creality|ender|\bk1\b|cr-?\d|halot", "Creality", ("creality",)),
    (r"bambu|\bx1c?\b|\bp1[ps]\b|\ba1\b", "Bambu Lab", ("bambu",)),
    (r"prusa|\bmk[34]s?\b", "Prusa", ("prusa",)),
    (r"elegoo|neptune|saturn|mars \d", "Elegoo", ("elegoo",)),
    (r"flashforge|adventurer", "Flashforge", ("flashforge", "flashprint")),
    (r"artillery|sidewinder|genius", "Artillery", ("artillery",)),
    (r"qidi", "Qidi", ("qidi",)),
    (r"sovol", "Sovol", ("sovol",)),
)
CONSEILS = {"Anycubic": "Anycubic Slicer Next sur le PC, ou l'application Anycubic sur le téléphone",
            "Creality": "Creality Print sur le PC, ou l'application Creality Cloud",
            "Bambu Lab": "Bambu Studio sur le PC, ou l'application Bambu Handy",
            "Prusa": "PrusaSlicer sur le PC, ou l'application Prusa",
            "Elegoo": "ElegooSlicer ou Chitubox sur le PC"}
LOGICIELS_GENERAUX = ("orcaslicer", "orca slicer", "ultimaker cura", "cura", "prusaslicer", "superslicer", "octoprint")

_TROIS_D = re.compile(r"\bimprimante(?:s)? (?:en )?3 ?d\b|\bimpression(?:s)? (?:en )?3 ?d\b|\b3 ?d printer\b|"
                      + "|".join(m[0] for m in MARQUES))
_CONNECTER = re.compile(r"\b(?:connecte|connecter|connectes|conncte|connect|connexion|relie|relier|relies|branche|brancher|"
                        r"associe|associer|ajoute|ajouter|installe|installer|pilote|piloter|contr[ôo]le|contr[ôo]ler|"
                        r"communique|communiquer|acc[eè]de|acc[eé]der|trouve|vois|d[eé]tecte|lance une impression|"
                        r"imprime|imprimer|g[eè]re|g[eé]rer|utilise|utiliser|parle)\b|\bo[uù] en est\b|\bavancement\b")
_IMPRIMANTE = re.compile(r"\b(?:imprimante|impression)\b")
_PAS_POUR_MOI = re.compile(r"\b(?:c'est quoi|qu'est-ce qu|comment (?:ça|ca) marche|prix|co[uû]te|acheter|meilleure?|conseill|"
                           r"choisir|comparer|avis)\b")      # culture générale, achat, conseils : pour l'assistant
_PAPIER_CONNECTER = re.compile(r"\b(?:connecte|connecter|conncte|connexion|relie|relier|branche|brancher|associe|associer|"
                               r"ajoute|ajouter|installe|installer|configure|configurer)\b.{0,40}\bimprimante\b|"
                               r"\bimprimante\b.{0,25}\b(?:connect[ée]e?|reli[ée]e?|ajout[ée]e?|install[ée]e?)\b.{0,10}\b(?:pc|ordi|ordinateur)\b")
_PAS_LE_LOGICIEL = re.compile(r"d[ée]sinstall|uninstall|aide|help|manual|readme|site web|website")
DOSSIERS_MENU = (os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
                 os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"))
ouvrir = None          # essais : remplace os.startfile
_raccourcis = None     # essais : liste de chemins de raccourcis


def raccourcis():
    if _raccourcis is not None:
        return list(_raccourcis)
    return [f for d in DOSSIERS_MENU if d and os.path.isdir(d)
            for f in glob.glob(os.path.join(d, "**", "*.lnk"), recursive=True)]


def logiciel(mots):
    """Le raccourci du menu Démarrer d'un logiciel d'impression 3D (désinstalleurs et aides exclus), ou None."""
    for chemin in raccourcis():
        nom = os.path.splitext(os.path.basename(chemin))[0].lower()
        if any(m in nom for m in mots) and not _PAS_LE_LOGICIEL.search(nom):
            return chemin
    return None


def _ouvrir(chemin):
    (ouvrir or os.startfile)(chemin)


def _trois_d(t):
    marque, mots = next(((nom, mots) for motif, nom, mots in MARQUES if re.search(motif, t)), ("", ()))
    debut = (f"Je ne sais pas encore piloter une imprimante 3D{' ' + marque if marque else ''} : je ne peux ni m'y "
             "connecter, ni lancer ou suivre une impression.")
    chemin = (logiciel(mots) if mots else None) or logiciel(LOGICIELS_GENERAUX)
    if chemin:
        try:
            _ouvrir(chemin)
            nom = os.path.splitext(os.path.basename(chemin))[0]
            return f"{debut} J'ouvre {nom}, le logiciel de l'imprimante : c'est par lui qu'elle se connecte au PC."
        except OSError as erreur:
            print("Imprimante 3D :", erreur)
    conseil = CONSEILS.get(marque, "le logiciel de la marque (le « slicer »)")
    return (f"{debut} Pour la relier au PC, passe par {conseil}. Une fois le logiciel installé, "
            "dis-moi « ouvre » suivi de son nom, et je le lance.")


def _papier():
    try:
        _ouvrir("ms-settings:printers")
    except OSError as erreur:
        print("Imprimantes et scanners :", erreur)
        return "Je n'arrive pas à ouvrir les réglages des imprimantes de Windows."
    return ("J'ouvre « Imprimantes et scanners » de Windows. Il suffit d'allumer l'imprimante, puis de cliquer sur "
            "« Ajouter un appareil » : Windows la cherche sur le Wi-Fi et l'installe.")


def commande(t):
    """t : la demande. Renvoie la phrase à dire, ou None si ce n'est pas pour ce module."""
    t = t.replace("’", "'").lower()
    trois_d = _TROIS_D.search(t)
    if trois_d and (_CONNECTER.search(t) or _IMPRIMANTE.search(t)):
        return None if _PAS_POUR_MOI.search(t) else _trois_d(t)
    if _PAPIER_CONNECTER.search(t) and not trois_d:
        return _papier()
    return None
