# -*- coding: utf-8 -*-
"""JARVIS 2.23 - mise à jour directe coupée au milieu (panne de courant, PC éteint) : problème n° 170.

jarvis_appliquer_maj.py copie d'abord TOUS les anciens fichiers, écrit un témoin (mise_a_jour_en_cours.json), puis remplace.
Si le témoin est encore là au démarrage, deux versions sont mélangées : l'ancienne est remise entière, et la mise à jour sera
proposée de nouveau. Peut être coupé et relancé autant de fois qu'il faut : le témoin n'est retiré qu'à la toute fin.
Ce module n'importe aucun autre module de Jarvis (ils peuvent être de deux versions différentes)."""
import hashlib
import json
import os
import shutil
import time

TEMOIN = "mise_a_jour_en_cours.json"
SAUVEGARDE = "mise_a_jour_sauvegarde"
RESULTAT = "mise_a_jour_directe.json"


def _empreinte(fichier):
    try:
        with open(fichier, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _travaille_encore(pid):
    """Vrai si la mise à jour qui a écrit le témoin tourne toujours."""
    try:
        import psutil
        return "jarvis_appliquer_maj" in " ".join(psutil.Process(int(pid)).cmdline())
    except Exception:
        return False


def _sur(rel):
    return bool(rel) and not rel.startswith(("/", "\\")) and ":" not in rel and ".." not in rel.replace("\\", "/").split("/")


def reparer(dossier, noter=print, travaille=_travaille_encore):
    """« rien », « en cours », « remis » (l'ancienne version est entière) ou « impossible »."""
    temoin = os.path.join(dossier, TEMOIN)
    if not os.path.exists(temoin):
        return "rien"
    try:
        with open(temoin, encoding="utf-8") as f:
            d = json.load(f)
        remplaces, nouveaux = dict(d["remplaces"]), list(d["nouveaux"])
    except (OSError, ValueError, KeyError, TypeError):
        noter("mise à jour coupée : témoin illisible, rien n'est changé.")
        return "impossible"
    if travaille(d.get("pid")):
        return "en cours"
    if not all(map(_sur, list(remplaces) + nouveaux)):
        noter("mise à jour coupée : témoin refusé.")
        return "impossible"
    copie = os.path.join(dossier, SAUVEGARDE)
    a_remettre = [rel for rel, h in remplaces.items() if _empreinte(os.path.join(dossier, *rel.split("/"))) != h]
    if any(_empreinte(os.path.join(copie, *rel.split("/"))) != remplaces[rel] for rel in a_remettre):
        noter("mise à jour coupée : la copie de l'ancienne version n'est pas entière, rien n'est changé.")
        return "impossible"
    for rel in a_remettre:
        cible = os.path.join(dossier, *rel.split("/"))
        os.makedirs(os.path.dirname(cible), exist_ok=True)
        shutil.copy2(os.path.join(copie, *rel.split("/")), cible + ".ancien")
        os.replace(cible + ".ancien", cible)
    for rel in nouveaux:
        for suffixe in ("", ".nouveau"):
            try:
                os.remove(os.path.join(dossier, *rel.split("/")) + suffixe)
            except OSError:
                pass
    for rel in remplaces:
        try:
            os.remove(os.path.join(dossier, *rel.split("/")) + ".nouveau")
        except OSError:
            pass
    try:
        with open(os.path.join(dossier, RESULTAT), "w", encoding="utf-8") as f:
            json.dump({"ok": False, "version": "", "erreur": "mise à jour coupée (PC éteint) : ancienne version remise, à refaire",
                       "quand": int(time.time())}, f, ensure_ascii=False)
    except OSError:
        pass
    os.remove(temoin)
    shutil.rmtree(copie, ignore_errors=True)
    shutil.rmtree(os.path.join(dossier, "mise_a_jour_prete"), ignore_errors=True)
    noter(f"mise à jour coupée (panne de courant ?) : {len(a_remettre)} fichier(s) de l'ancienne version remis. Elle sera proposée de nouveau.")
    return "remis"
