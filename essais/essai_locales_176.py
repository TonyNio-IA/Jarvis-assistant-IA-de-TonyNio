# -*- coding: utf-8 -*-
"""Essais 1.76 : épeler, « Claude est ouvert ? », et l'installation (le programme trouvé doit porter le nom demandé)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_logiciels as L
import jarvis_demandes175 as D

ok, rate = 0, 0
def verifie(nom, cond, detail=""):
    global ok, rate
    if cond:
        ok += 1
    else:
        rate += 1
        print("RATÉ ", nom, detail)

# --- épeler
for phrase, attendu in (("épelle chat", "C, H, A, T"), ("Jarvis épelle bonjour", "B, O, N, J, O, U, R"),
                        ("épelle le mot maison", "M, A, I, S, O, N"), ("épelle-moi pomme", "P, O, M, M, E"),
                        ("épelle", "quel mot"), ("épelle saint-pardoux", "tiret")):
    r = L.commande_epeler(phrase)
    verifie("épeler : " + phrase, r is not None and attendu in r, str(r))
verifie("épeler : une phrase ordinaire ne déclenche rien", L.commande_epeler("quelle heure est-il") is None)

# --- « Claude est ouvert ? »
for ouvert in (True, False):
    L._processus_ouverts = lambda nom, sans_cli=False, o=ouvert: 2 if o else 0
    for phrase in ("est-ce que Claude est ouvert", "Claude est ouvert ?", "vérifie si Chrome est ouvert",
                   "Jarvis, regarde si l'application Claude est ouverte", "dis-moi si Spotify tourne"):
        r = L.commande_ouvert(phrase)
        verifie(f"ouvert={ouvert} : {phrase}", r is not None and r.startswith("Oui" if ouvert else "Non"), str(r))
for phrase in ("Chrome marche bien", "Claude est génial", "ouvre Claude", "est-ce que Jarvis est ouvert", "quelle heure est-il"):
    verifie("ouvert : sans effet « " + phrase + " »", L.commande_ouvert(phrase) is None, str(L.commande_ouvert(phrase)))

# --- installation : jamais le premier résultat venu
for demande, trouve, attendu in (("vlc", ("VLC media player", "VideoLAN.VLC"), True),
                                 ("firefox", ("Mozilla Firefox", "Mozilla.Firefox"), True),
                                 ("7 zip", ("7-Zip", "7zip.7zip"), True),
                                 ("notepad plus plus", ("Notepad++", "Notepad++.Notepad++"), True),
                                 ("audacity", ("Audacity", "Audacity.Audacity"), True),
                                 ("photoshop", ("3d-io Exr-IO", "3d-io.Exr-IO"), False),
                                 ("word", ("Wordpad Plus", "Foo.Bar"), False),
                                 ("x", ("X", "X.X"), False)):
    verifie(f"installer : « {demande} » -> {trouve[0]}", D._ressemble(demande, trouve) is attendu)

print("%d bons, %d ratés" % (ok, rate))
sys.exit(1 if rate else 0)
