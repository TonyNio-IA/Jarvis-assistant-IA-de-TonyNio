# -*- coding: utf-8 -*-
"""
JARVIS - vérification indépendante des missions (1.82).

Avant, Jarvis annonçait « mission terminée » parce que Claude le disait. Désormais, quand une étape produit un résultat
qui se voit sur le PC (un fichier créé, un dossier rangé, un fichier supprimé…), c'est JARVIS lui-même qui va regarder,
en lecture seule, si le résultat existe vraiment. Claude propose le critère en même temps que le plan ; Jarvis le contrôle.

Un critère est un petit dictionnaire :
  {"type": "fichier_existe",   "chemin": "{Bureau}\\\\rapport.txt"}
  {"type": "dossier_existe",   "chemin": "{Documents}\\\\Factures"}
  {"type": "dossier_contient", "chemin": "{Téléchargements}\\\\Images", "min": 3, "motif": "*.jpg"}
  {"type": "fichier_non_vide", "chemin": "{Bureau}\\\\liste.txt"}
  {"type": "fichier_contient", "chemin": "{Bureau}\\\\liste.txt", "texte": "lait"}
  {"type": "absent",           "chemin": "{Bureau}\\\\brouillon.txt"}
Les raccourcis {Bureau}, {Documents}, {Téléchargements}, {Images}, {Musique}, {Vidéos}, {Utilisateur} sont remplacés par
les vrais dossiers de la personne (même quand Windows les range dans OneDrive).

Ce module ne fait JAMAIS que regarder : il ne crée, ne modifie et ne supprime rien. verifier(critere) renvoie
(True, détail) si le résultat existe, (False, détail) s'il manque, (None, détail) quand il n'y a rien à contrôler.
"""
import fnmatch
import os
import re
import unicodedata

TAILLE_LECTURE_MAX = 1024 * 1024          # un « fichier_contient » ne lit jamais plus d'un mégaoctet
MAX_ENTREES = 20000                       # un dossier géant n'est pas parcouru en entier

_GUIDS = {
    "bureau": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641",
    "documents": "FDD39AD0-238F-46AF-ADB4-6C85480369C7",
    "telechargements": "374DE290-123F-4565-9164-39C4925E467B",
    "images": "33E28130-4E1E-4676-835A-98395C3BC3BB",
    "musique": "4BD8D571-6D19-48D3-BE97-422220080E43",
    "videos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC",
}
_REPLI = {"bureau": "Desktop", "documents": "Documents", "telechargements": "Downloads", "images": "Pictures",
          "musique": "Music", "videos": "Videos"}
_ALIAS = {"desktop": "bureau", "downloads": "telechargements", "download": "telechargements", "pictures": "images",
          "photos": "images", "music": "musique", "videos": "videos", "video": "videos", "documents": "documents",
          "utilisateur": "utilisateur", "user": "utilisateur", "home": "utilisateur", "maison": "utilisateur"}
dossiers_forces = {}                       # essais : {"bureau": "C:\\...", ...}


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


def _dossier_connu(nom):
    """Le vrai dossier Windows (Bureau, Documents…), sinon le dossier habituel du profil."""
    nom = _ALIAS.get(nom, nom)
    if nom in dossiers_forces:
        return dossiers_forces[nom]
    maison = os.path.expanduser("~")
    if nom == "utilisateur":
        return maison
    if nom not in _GUIDS:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        import uuid
        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
        u = uuid.UUID(_GUIDS[nom])
        g = GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))
        sortie = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(sortie)) == 0:
            chemin = sortie.value
            ctypes.windll.ole32.CoTaskMemFree(sortie)
            if chemin:
                return chemin
    except Exception:
        pass
    return os.path.join(maison, _REPLI[nom])


def resoudre(chemin):
    """Remplace {Bureau}, %USERPROFILE%, ~… par le vrai chemin. Renvoie None si le chemin est vide ou incompréhensible."""
    if not isinstance(chemin, str) or not chemin.strip():
        return None

    def remplacer(m):
        d = _dossier_connu(_simple(m.group(1)))
        return d if d else m.group(0)

    c = re.sub(r"\{([^{}]{2,20})\}", remplacer, chemin.strip())
    c = os.path.expanduser(os.path.expandvars(c))
    if "{" in c or "\n" in c or "\x00" in c:
        return None
    return os.path.normpath(c)


def _entrees(dossier, motif):
    """Les fichiers et dossiers directs de ce dossier qui correspondent au motif (limité à MAX_ENTREES)."""
    n = 0
    trouves = []
    try:
        with os.scandir(dossier) as it:
            for e in it:
                n += 1
                if n > MAX_ENTREES:
                    break
                if not motif or fnmatch.fnmatch(e.name.lower(), motif.lower()):
                    trouves.append(e.name)
    except OSError:
        return None
    return trouves


def verifier(critere):
    """(True|False|None, détail). None : pas de critère, ou critère que Jarvis ne sait pas contrôler."""
    if not isinstance(critere, dict):
        return None, "aucun critère de vérification"
    genre = _simple(critere.get("type")).replace(" ", "_").replace("-", "_")
    chemin = resoudre(critere.get("chemin"))
    if not chemin:
        return None, "chemin du critère illisible"
    nom = os.path.basename(chemin.rstrip("\\/")) or chemin
    if genre in ("fichier_existe", "fichier"):
        return (True, f"« {nom} » existe") if os.path.isfile(chemin) else (False, f"« {nom} » est introuvable")
    if genre in ("dossier_existe", "dossier"):
        return (True, f"le dossier « {nom} » existe") if os.path.isdir(chemin) else (False, f"le dossier « {nom} » est introuvable")
    if genre == "absent":
        return (True, f"« {nom} » n'existe plus") if not os.path.exists(chemin) else (False, f"« {nom} » existe toujours")
    if genre == "fichier_non_vide":
        try:
            if os.path.isfile(chemin) and os.path.getsize(chemin) > 0:
                return True, f"« {nom} » contient quelque chose"
        except OSError:
            pass
        return False, f"« {nom} » est absent ou vide"
    if genre == "fichier_contient":
        texte = str(critere.get("texte") or "").strip()
        if not texte:
            return None, "critère sans texte à chercher"
        try:
            if not os.path.isfile(chemin):
                return False, f"« {nom} » est introuvable"
            with open(chemin, "rb") as f:
                brut = f.read(TAILLE_LECTURE_MAX)
            for codage in ("utf-8-sig", "utf-16", "cp1252"):
                try:
                    contenu = brut.decode(codage)
                    break
                except UnicodeDecodeError:
                    contenu = ""
            return ((True, f"« {nom} » contient bien « {texte} »") if _simple(texte) in _simple(contenu)
                    else (False, f"« {nom} » ne contient pas « {texte} »"))
        except OSError:
            return False, f"« {nom} » n'a pas pu être lu"
    if genre in ("dossier_contient", "dossier_non_vide"):
        if not os.path.isdir(chemin):
            return False, f"le dossier « {nom} » est introuvable"
        try:
            minimum = max(1, int(critere.get("min", 1)))
        except (TypeError, ValueError):
            minimum = 1
        motif = str(critere.get("motif") or "").strip()
        entrees = _entrees(chemin, motif)
        if entrees is None:
            return False, f"le dossier « {nom} » n'a pas pu être lu"
        mot = f"{len(entrees)} élément{'s' if len(entrees) > 1 else ''}" + (f" « {motif} »" if motif else "")
        if len(entrees) >= minimum:
            return True, f"le dossier « {nom} » contient {mot}"
        return False, f"le dossier « {nom} » ne contient que {mot} (il en faut au moins {minimum})"
    return None, f"type de critère inconnu : {genre or 'vide'}"


def nettoyer(critere):
    """Un critère propre (ou None) à partir de ce que Claude a écrit : seuls les types connus sont gardés."""
    if not isinstance(critere, dict):
        return None
    genre = _simple(critere.get("type")).replace(" ", "_").replace("-", "_")
    if genre not in ("fichier_existe", "fichier", "dossier_existe", "dossier", "absent", "fichier_non_vide",
                     "fichier_contient", "dossier_contient", "dossier_non_vide"):
        return None
    if not isinstance(critere.get("chemin"), str) or not critere["chemin"].strip():
        return None
    propre = {"type": genre, "chemin": critere["chemin"].strip()[:300]}
    if critere.get("texte"):
        propre["texte"] = str(critere["texte"])[:120]
    if critere.get("motif"):
        propre["motif"] = str(critere["motif"])[:40]
    if critere.get("min") is not None:
        try:
            propre["min"] = max(1, min(int(critere["min"]), 100000))
        except (TypeError, ValueError):
            pass
    return propre
