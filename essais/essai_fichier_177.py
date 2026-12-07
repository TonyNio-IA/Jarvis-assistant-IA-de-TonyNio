# -*- coding: utf-8 -*-
"""Essai SIMULE : faux dossiers dans le dossier temporaire, os.startfile remplace (rien ne s'ouvre)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, tempfile
sys.path.insert(0, _RACINE)
import jarvis_complements as c

racine = tempfile.mkdtemp(prefix="essai_fichier_")
for d in ("Documents", "Desktop", "Downloads"):
    os.makedirs(os.path.join(racine, d))
open(os.path.join(racine, "Documents", "Lettre de motivation.docx"), "w").close()
open(os.path.join(racine, "Documents", "Facture EDF 2026.pdf"), "w").close()
open(os.path.join(racine, "Desktop", "chrome.lnk"), "w").close()
c.PERSO = racine
ouverts = []
c.os.startfile = lambda p: ouverts.append(os.path.basename(p))
c._vous = lambda: False

cas = [
    ("ouvre dans mes documents le fichier lettre motivation", "Lettre de motivation.docx"),
    ("dans mes documents ouvre lettre de motivation", "Lettre de motivation.docx"),
    ("ouvre lettre de motivation", "Lettre de motivation.docx"),
    ("jarvis ouvre le fichier l'être motivation", "Lettre de motivation.docx"),
    ("ouvre dans mes documents lettre de motivation", "Lettre de motivation.docx"),
    ("ouvre le pdf facture", "Facture EDF 2026.pdf"),
    ("peux-tu ouvrir la facture edf", "Facture EDF 2026.pdf"),
    ("ouvre chrome", None),
    ("ouvre google chrome", None),
    ("ouvre le bloc notes", None),
    ("ouvre dans mes documents le fichier contrat de location", "AUCUN"),
]
echecs = 0
for phrase, attendu in cas:
    ouverts.clear()
    r = c.ouvrir_fichier(phrase)
    if attendu is None:
        ok = r is None and not ouverts
    elif attendu == "AUCUN":
        ok = r is not None and "aucun fichier" in r and not ouverts
    else:
        ok = ouverts == [attendu]
    echecs += (not ok)
    print("OK  " if ok else "ECHEC", phrase, "->", ouverts or r)
print("échecs :", echecs)
