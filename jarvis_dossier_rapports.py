# -*- coding: utf-8 -*-
"""
JARVIS - le dossier « Rapports de Jarvis » (1.85).

Les tâches de fond et les recherches approfondies gardent leur résultat complet dans un dossier à toi, dans tes Documents :
  Documents\\Rapports de Jarvis\\2026-12-01 14h30 - comparatif aspirateurs robots.txt
Jarvis ne supprime jamais rien là-dedans. À la voix : « ouvre mes rapports », « où sont mes rapports ? ».
(Rien à voir avec jarvis_rapports.py, qui est l'envoi des rapports d'usage.)
"""
import datetime
import os
import re
import unicodedata

NOM = "Rapports de Jarvis"
DOSSIER_FORCE = None            # essais : dossier imposé
maintenant = None               # essais : fonction() -> datetime


def documents():
    """Le dossier Documents de l'utilisateur (même s'il est déplacé dans OneDrive), sinon ~/Documents."""
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
        guid = GUID(0xFDD39AD0, 0x238F, 0x46AF, (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7))
        chemin = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(chemin)) == 0:
            valeur = chemin.value
            ctypes.windll.ole32.CoTaskMemFree(chemin)
            if valeur and os.path.isdir(valeur):
                return valeur
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def dossier(creer=True):
    chemin = DOSSIER_FORCE
    if not chemin and os.environ.get("JARVIS_JOURNAL_ESSAI"):   # 02/12/2026 : suite d'essais -> jamais dans les vrais
        chemin = os.path.join(os.path.dirname(os.environ["JARVIS_JOURNAL_ESSAI"]), NOM)   # Documents de l'utilisateur
    chemin = chemin or os.path.join(documents(), NOM)
    if creer:
        os.makedirs(chemin, exist_ok=True)
    return chemin


def _nom_sur(titre):
    t = unicodedata.normalize("NFC", re.sub(r"\s+", " ", str(titre or "")).strip())
    t = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", t)
    t = re.sub(r"\s+", " ", t).strip(" .")
    return (t[:60].strip(" .") or "rapport")


def enregistrer(titre, texte, sources=None):
    """Garde un rapport. Renvoie le chemin du fichier, ou None si le dossier n'est pas accessible (jamais d'erreur)."""
    try:
        d = maintenant() if maintenant else datetime.datetime.now()
        base = os.path.join(dossier(), f"{d.strftime('%Y-%m-%d %Hh%M')} - {_nom_sur(titre)}")
        chemin, n = base + ".txt", 2
        while os.path.exists(chemin):                       # jamais d'écrasement : un autre rapport à la même minute
            chemin, n = f"{base} ({n}).txt", n + 1
        lignes = [str(titre).strip(), d.strftime("Rapport de Jarvis du %d/%m/%Y à %H:%M"), "", str(texte).strip()]
        if sources:
            lignes += ["", "Sources :"] + [f"- {s}" for s in sources]
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        return chemin
    except Exception as erreur:
        print("Rapports :", type(erreur).__name__, erreur)
        return None


def lister(n=5):
    try:
        fichiers = [os.path.join(dossier(False), x) for x in os.listdir(dossier(False)) if x.lower().endswith(".txt")]
        fichiers.sort(key=os.path.getmtime, reverse=True)
        return fichiers[:n]
    except OSError:
        return []


_OUVRIR = re.compile(r"\b(?:ouvre|affiche|montre|ou sont|ou est|ou se trouvent|ou trouver)\b.*\b(?:mes rapports|rapports de jarvis|"
                     r"dossier des rapports|dossier de rapports|tes rapports)\b")


def commande(t, enfant=False, invite=False):
    """« ouvre mes rapports » : ouvre le dossier. Sinon None."""
    import jarvis_routines as R
    n = R._n(t)
    if not _OUVRIR.search(n):
        return None
    if enfant or invite:
        return R._tv("Demande à un adulte pour ouvrir les rapports.", "Demandez à un adulte pour ouvrir les rapports.")
    chemin = dossier(False)
    if not os.path.isdir(chemin):
        return "Je n'ai encore gardé aucun rapport. Ils arrivent dans le dossier « Rapports de Jarvis » de tes Documents."
    try:
        os.startfile(chemin)
    except Exception:
        return "Les rapports sont dans le dossier « Rapports de Jarvis » de tes Documents."
    return "J'ouvre le dossier de tes rapports."
