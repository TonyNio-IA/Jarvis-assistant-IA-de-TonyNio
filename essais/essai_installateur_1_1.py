# -*- coding: utf-8 -*-
"""Installateur 1.1 : lance essai_installateur_1_1.ps1 (syntaxe, reprise des fichiers personnels gardés), puis vérifie
que le bouton « Désinstaller Jarvis » des réglages ouvre bien la fenêtre. Rien n'est installé ni désinstallé."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
sys.stdout.reconfigure(encoding="utf-8")
erreurs = 0


def verifie(nom, ok):
    global erreurs
    print(("OK   " if ok else "ERREUR ") + nom)
    erreurs += not ok


r = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                    "[Console]::OutputEncoding=[Text.Encoding]::UTF8; & '" + os.path.join(ICI, "essai_installateur_1_1.ps1") + "'; exit $LASTEXITCODE"],
                   capture_output=True, timeout=300, creationflags=0x08000000)
print(r.stdout.decode("utf-8", "replace").replace("erreurs :", "sous-total :"))
verifie("essai PowerShell de l'installateur", r.returncode == 0)

# Le bouton des réglages : la fenêtre des réglages est construite pour de vrai, mais tout ce qui agit est neutralisé
import tkinter as tk
import jarvis_desinstaller as d
import jarvis_reglages_ui as ui

d.lancer = lambda *a, **k: None
d.preparer = lambda *a, **k: []
d.garder = lambda *a, **k: ("", 0)
d.sauvegarde = lambda *a, **k: ""
vu = {}


def tous(w):
    for e in w.winfo_children():
        yield e
        yield from tous(e)


def clic(racine, texte):
    for e in tous(racine):
        if isinstance(e, tk.Label) and str(e.cget("text")).strip() == texte:
            e.event_generate("<Button-1>")
            racine.update()
            return True
    return False


def faux_mainloop(racine, *a):
    try:
        racine.update()
        vu["onglet"] = clic(racine, "À propos")
        vu["bouton"] = clic(racine, "Désinstaller Jarvis…")
        fenetres = [w for w in racine.winfo_children() if isinstance(w, tk.Toplevel)]
        vu["fenetre"] = bool(fenetres) and "Désinstaller" in fenetres[-1].title()
        if fenetres:
            vu["annuler"] = clic(fenetres[-1], "Annuler")
            racine.update()
            vu["fermee"] = not [w for w in racine.winfo_children() if isinstance(w, tk.Toplevel)]
    finally:
        racine.destroy()


tk.Tk.mainloop = faux_mainloop
try:
    ui._construire()
except Exception as erreur:
    print("      réglages :", erreur)
verifie("onglet « À propos » trouvé", vu.get("onglet"))
verifie("bouton « Désinstaller Jarvis… » trouvé", vu.get("bouton"))
verifie("la fenêtre de désinstallation s'ouvre", vu.get("fenetre"))
verifie("« Annuler » la referme sans rien faire", vu.get("annuler") and vu.get("fermee"))
verifie("le vrai Jarvis est intact", os.path.isfile(os.path.join(os.path.dirname(ICI), "jarvis_gardien.py")))
print("erreurs :", erreurs)
sys.exit(1 if erreurs else 0)
