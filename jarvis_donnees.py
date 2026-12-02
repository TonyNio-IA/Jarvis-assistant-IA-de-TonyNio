# -*- coding: utf-8 -*-
"""JARVIS 2 - lecture et écriture des fichiers de données (nouveau module de la refonte).

Avant, chaque module ouvrait ses fichiers JSON à sa façon. Ici, une seule façon de faire pour tout Jarvis :
  - lire_json(nom, defaut)  : jamais d'exception ; fichier absent ou abîmé -> la valeur par défaut ;
  - ecrire_json(nom, valeur) : écriture atomique (fichier .tmp puis remplacement), jamais de fichier
                               à moitié écrit si le PC s'éteint pendant l'écriture.
Un nom relatif passe TOUJOURS par jarvis_config.chemin : quand un essai redirige Jarvis vers un dossier
temporaire (jarvis_config.chemin ou DOSSIER remplacés), les données suivent.
"""
import json
import os
import sys
import threading
import time

_VERROU = threading.Lock()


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
            with open(f, encoding="utf-8-sig") as e:
                texte = e.read()
            if len(_TEXTES) > 200:
                _TEXTES.clear()
            _TEXTES[f] = (etat.st_mtime_ns, etat.st_size, texte)
        return json.loads(texte)
    except FileNotFoundError:
        _TEXTES.pop(f, None)
        return defaut
    except (OSError, ValueError) as erreur:
        if signaler:
            print(os.path.basename(f), "illisible (", erreur, ") : valeur par défaut utilisée.")
        return defaut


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
            with open(tmp, "w", encoding="utf-8") as s:
                json.dump(valeur, s, ensure_ascii=False, indent=indent)
                s.flush()
                os.fsync(s.fileno())
            os.replace(tmp, f)
            _TEXTES.pop(f, None)
        return True
    except OSError as erreur:
        print(os.path.basename(f), "non enregistré :", erreur)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False
