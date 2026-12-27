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
import re
import time

TEMOIN = "mise_a_jour_en_cours.json"
SAUVEGARDE = "mise_a_jour_sauvegarde"
RESULTAT = "mise_a_jour_directe.json"


REPRISE = "mise_a_jour_reprise.json"


def _version(cible):
    v = str(cible or "").strip().lstrip("vV")
    return v if re.fullmatch(r"[0-9]{1,6}(?:[.][0-9]{1,6}){1,3}", v) else ""


def etat_reprise(dossier, cible):
    """Le quota de reprise survit au redémarrage, même si le second installateur est lui aussi interrompu."""
    try:
        with open(os.path.join(dossier, REPRISE), encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict) or not _version(d.get("version")) or d.get("etat") not in ("attente", "utilisee"):
            return "incertaine"
        return d["etat"] if d["version"] == _version(cible) else ""
    except FileNotFoundError:
        return ""
    except (ValueError, OSError):
        return "incertaine"


def _ecrire(fichier, d):
    tmp = fichier + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, fichier)


def reserver_reprise(dossier, cible):
    # Le verrou de fichier empêche deux demandes simultanées d'utiliser la même reprise.
    if etat_reprise(dossier, cible) != "attente":
        return False
    fichier = os.path.join(dossier, REPRISE)
    verrou = fichier + ".en_cours"
    try:
        with open(verrou, "x", encoding="ascii") as f:
            f.write("1")
    except OSError:
        return False
    try:
        if etat_reprise(dossier, cible) != "attente":
            return False
        _ecrire(fichier, {"version": _version(cible), "etat": "utilisee"})
        return True
    except OSError:
        return False
    finally:
        try:
            os.remove(verrou)
        except OSError:
            pass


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
    chemins = list(remplaces) + nouveaux
    if (not chemins or not all(isinstance(s, str) and _sur(s)
                               and (s.startswith("docs/") or "/" not in s and "\\" not in s
                                    and (s.endswith((".py", ".md")) or s in (".gitignore", "requirements.txt",
                                        "requirements-ps5.txt", "config.exemple.json"))) for s in chemins)
            or len({os.path.normcase(os.path.normpath(s)) for s in chemins}) != len(chemins)
            or not all(isinstance(h, str) and re.fullmatch("[0-9a-f]{64}", h) for h in remplaces.values())):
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
    # Relecture de chaque fichier restauré avant de retirer le témoin. Les données de l'utilisateur restent hors du plan.
    if any(_empreinte(os.path.join(dossier, *rel.split("/"))) != h for rel, h in remplaces.items()) or any(
            os.path.lexists(os.path.join(dossier, *rel.split("/"))) for rel in nouveaux):
        noter("mise à jour coupée : restauration incomplète, témoin conservé.")
        return "impossible"
    cible = _version(d.get("version"))
    etat = etat_reprise(dossier, cible)
    possible = bool(cible and (remplaces or nouveaux) and etat in ("", "attente"))
    try:
        if possible:
            _ecrire(os.path.join(dossier, REPRISE), {"version": cible, "etat": "attente"})
        _ecrire(os.path.join(dossier, RESULTAT), {
            "ok": False, "version": "" if possible else cible, "interrompue": cible,
            "erreur": "mise à jour interrompue, ancienne version restaurée", "quand": int(time.time())})
    except OSError:
        noter("mise à jour coupée : impossible de conserver le résultat de la restauration.")
        return "impossible"
    os.remove(temoin)
    shutil.rmtree(copie, ignore_errors=True)
    shutil.rmtree(os.path.join(dossier, "mise_a_jour_prete"), ignore_errors=True)
    noter(f"Mise à jour interrompue. {len(a_remettre)} fichier(s) remis et vérifiés. "
          + ("Une reprise possible si la version est encore proposée." if possible else "Aucune nouvelle reprise automatique."))
    return "remis"
