# -*- coding: utf-8 -*-
"""JARVIS 2 - lecture et écriture des fichiers de données (nouveau module de la refonte).

Avant, chaque module ouvrait ses fichiers JSON à sa façon. Ici, une seule façon de faire pour tout Jarvis :
  - lire_json(nom, defaut)  : jamais d'exception ; fichier absent ou abîmé -> la valeur par défaut ;
  - ecrire_json(nom, valeur) : écriture atomique (fichier .tmp puis remplacement), jamais de fichier
                               à moitié écrit si le PC s'éteint pendant l'écriture.
2.23 : un fichier OCCUPÉ (antivirus, sauvegarde) est relu plusieurs fois ; s'il le reste, rien n'est écrit par-dessus tant
qu'il n'a pas été relu (avant : lu comme « vide », puis réécrit vide). Un fichier ABÎMÉ est remplacé par sa dernière bonne
copie (jarvis_copies) ; sans copie, il est gardé à côté avant d'être réécrit.
Un nom relatif passe TOUJOURS par jarvis_config.chemin : quand un essai redirige Jarvis vers un dossier
temporaire (jarvis_config.chemin ou DOSSIER remplacés), les données suivent.
"""
import json
import os
import shutil
import sys
import threading
import time

_VERROU = threading.Lock()
_ATTENTES = (0.02, 0.04, 0.08, 0.15)     # fichier occupé : nouvelles tentatives (0,3 s au plus)
_NON_LUS = {}                             # chemin -> heure de la lecture ratée (occupé)
_DELAI_NON_LU = 60                        # au-delà, l'écriture est de nouveau permise (le contenu gêné est gardé à côté)


def _plein(nom):
    if os.path.isabs(nom):
        return nom
    cfg = sys.modules.get("jarvis_config")
    if cfg is not None and hasattr(cfg, "chemin"):
        return cfg.chemin(nom)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), nom)


_TEXTES = {}      # chemin -> (date, taille, texte) : un fichier inchangé n'est pas relu sur le disque


def lire_json(nom, defaut=None, signaler=True):
    """Contenu du fichier JSON, ou « defaut » s'il est absent ou illisible. Chaque appel renvoie un objet NEUF
    (le texte est gardé en mémoire tant que le fichier ne change pas : plus de lecture du disque à chaque phrase)."""
    f = _plein(nom)
    try:
        etat = os.stat(f)
        garde = _TEXTES.get(f)
        # (un fichier modifié il y a moins de 2 s est toujours relu : deux écritures très rapprochées peuvent garder
        #  la même date et la même taille, et certains modules écrivent encore leurs fichiers eux-mêmes)
        if (garde is not None and garde[0] == etat.st_mtime_ns and garde[1] == etat.st_size
                and time.time() - etat.st_mtime > 2):
            texte = garde[2]
        else:
            texte = _lire_texte(f)
            if len(_TEXTES) > 200:
                _TEXTES.clear()
            _TEXTES[f] = (etat.st_mtime_ns, etat.st_size, texte)
        _NON_LUS.pop(f, None)
        try:
            return json.loads(texte)
        except ValueError:
            _TEXTES.pop(f, None)
            if not _reparer(f):
                raise
            return json.loads(_lire_texte(f))
    except FileNotFoundError:
        _TEXTES.pop(f, None)
        _NON_LUS.pop(f, None)
        return defaut
    except (OSError, ValueError) as erreur:
        if isinstance(erreur, OSError):
            _NON_LUS[f] = time.monotonic()
        if signaler:
            print(os.path.basename(f), "illisible (", erreur, ") : valeur par défaut utilisée.")
        return defaut


def _lire_texte(f):
    """Le texte du fichier ; occupé par un autre programme : quelques nouvelles tentatives avant l'erreur."""
    for attente in _ATTENTES:
        try:
            with open(f, encoding="utf-8-sig") as e:
                return e.read()
        except PermissionError:
            time.sleep(attente)
    with open(f, encoding="utf-8-sig") as e:
        return e.read()


def _reparer(f):
    """Fichier abîmé pendant que Jarvis tourne : True si sa dernière bonne copie vient d'être remise."""
    try:
        import jarvis_copies
        return jarvis_copies.reparer(f, os.path.dirname(_plein("config.json")))
    except Exception as erreur:
        print("Copies des fichiers :", type(erreur).__name__, erreur)
        return False


def _remplacer(tmp, f):
    for attente in _ATTENTES:
        try:
            return os.replace(tmp, f)
        except PermissionError:
            time.sleep(attente)
    os.replace(tmp, f)


def proteger(f):
    """Avant d'écrire. Lève OSError si le contenu actuel n'a pas pu être lu (on l'effacerait sans le savoir). Un contenu
    abîmé est gardé à côté, une seule fois (« .abime »)."""
    quand = _NON_LUS.get(f)
    if quand is not None and time.monotonic() - quand < _DELAI_NON_LU:
        raise OSError("fichier occupé à la dernière lecture : rien n'est écrit par-dessus")
    try:
        texte = _lire_texte(f)
    except FileNotFoundError:
        return
    except ValueError:                      # octets illisibles
        texte = None
    abime = quand is not None               # jamais relu depuis : gardé à côté par prudence
    if not abime:
        try:
            json.loads(texte or "")
        except ValueError:
            abime = texte is None or bool(texte.strip())
    if abime:
        shutil.copyfile(f, f + ".abime")
        print(os.path.basename(f), ": l'ancien contenu est gardé à côté (.abime).")
    _NON_LUS.pop(f, None)


def ecrire_json_ou_erreur(nom, valeur, indent=1):
    """Comme ecrire_json, mais lève OSError si l'écriture échoue (pour les modules qui attendaient l'erreur de open())."""
    if not ecrire_json(nom, valeur, indent):
        raise OSError(f"{os.path.basename(_plein(nom))} : écriture impossible")


def ecrire_json(nom, valeur, indent=1):
    """Écrit le fichier JSON de façon atomique. Renvoie True si c'est fait."""
    f = _plein(nom)
    tmp = f + ".tmp"
    try:
        with _VERROU:
            os.makedirs(os.path.dirname(f) or ".", exist_ok=True)
            proteger(f)
            with open(tmp, "w", encoding="utf-8") as s:
                json.dump(valeur, s, ensure_ascii=False, indent=indent)
                s.flush()
                os.fsync(s.fileno())
            _remplacer(tmp, f)
            _TEXTES.pop(f, None)
        return True
    except OSError as erreur:
        print(os.path.basename(f), "non enregistré :", erreur)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False
