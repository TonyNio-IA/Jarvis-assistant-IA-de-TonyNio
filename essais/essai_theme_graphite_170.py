# -*- coding: utf-8 -*-
"""Lot UI 1 : thème Graphite au choix. Le thème par défaut ne change pas ; les autres thèmes restent identiques ;
contrastes lisibles (4,5:1 pour le texte) ; « mets le thème Graphite » à la voix (dans une copie : rien n'est
changé sur le PC)."""
import glob, os, shutil, subprocess, sys, tempfile, json
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = tempfile.mkdtemp(prefix="jarvis-essai-theme-")
for f in glob.glob(os.path.join(RACINE, "jarvis_*.py")):
    shutil.copy(f, D)
os.chdir(D)
sys.path.insert(0, D)
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contraste(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


import jarvis_extras as X
import jarvis_reglages_ui as U
verifier("thème « graphite » ajouté au réacteur", "graphite" in X.PALETTES)
verifier("les 11 thèmes d'avant sont toujours là, identiques",
         X.PALETTES["vice city"] == ("#ff2e97", "#ff8c42", "#9d4dff") and len(X.PALETTES) == 12)
verifier("thème par défaut inchangé (sans apparence.json : Vice City)", U._nom_theme() == "vice city")
avant = U._couleurs_ui()
U._poser_theme("vice city")
vc = U._couleurs_ui()
U._poser_theme("graphite")
g = U._couleurs_ui()
verifier("Graphite : couleurs exactes de la direction validée", g["FOND"] == "#0b0f14" and g["ACCENT"] == "#22d3ee")
U._poser_theme("vice city")
verifier("revenir à Vice City redonne exactement ses couleurs", U._couleurs_ui() == vc)
for fond in ("FOND", "PANNEAU", "PANNEAU2"):
    verifier(f"texte sur {fond} : contraste ≥ 4,5", contraste(g["TEXTE"], g[fond]) >= 4.5, round(contraste(g["TEXTE"], g[fond]), 2))
    verifier(f"texte discret sur {fond} : contraste ≥ 4,5", contraste(g["DISCRET"], g[fond]) >= 4.5,
             round(contraste(g["DISCRET"], g[fond]), 2))
verifier("accent cyan sur le fond : contraste ≥ 3 (éléments graphiques, titres)", contraste(g["ACCENT"], g["FOND"]) >= 3,
         round(contraste(g["ACCENT"], g["FOND"]), 2))
r = X.commande_couleur("mets le thème graphite")
verifier("« mets le thème Graphite » à la voix", r and "graphite" in r.lower(), r)
verifier("… gardé dans apparence.json (de la copie)", json.load(open(X.FICHIER_APPARENCE, encoding="utf-8"))["couleur"] == "graphite")
r = X.commande_couleur("je veux savoir quelles couleurs sont possibles pour ton réacteur")
verifier("« quelles couleurs sont possibles » cite Graphite", "Graphite" in (r or ""), r)
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os.chdir(RACINE)
shutil.rmtree(D, ignore_errors=True)
os._exit(1 if RATES else 0)
