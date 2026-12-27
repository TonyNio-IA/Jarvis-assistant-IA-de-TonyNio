# -*- coding: utf-8 -*-
"""1.78 : petit écran. On fait croire à Tk que l'écran fait 1024x600 : le menu (8 catégories depuis la 2.24, recherche,
mode) doit rester entièrement visible, et chaque page doit pouvoir défiler. Fenêtre isolée."""
import os, sys, tempfile, threading, time, tkinter
sys.stdout.reconfigure(encoding="utf-8")
D = tempfile.mkdtemp(prefix="petit_ecran_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_assistants as ja
ja.FICHIER = os.path.join(D, "assistants.json")
import jarvis_reglages_ui as ui
ui.FICHIER = os.path.join(D, "reglages.json")
BONS, RATES, res = [], [], {}


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


tkinter.Tk.winfo_screenwidth = lambda self: 1024
tkinter.Tk.winfo_screenheight = lambda self: 600
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
ui.ouvrir()
for _ in range(80):
    time.sleep(0.1)
    if "racine" in res and ui._fenetre.get("ouverte"):
        break
time.sleep(2.0)
# 17/12/2026 : sous charge (8 essais à la fois) la fenêtre peut mettre plus de 10 s à tourner : on attend qu'elle
# tourne vraiment (une planification dans sa boucle réussit) avant de s'en servir. Les vérifications ne changent pas.
for _ in range(900):
    try:
        if "racine" in res and ui._fenetre.get("ouverte"):
            res["racine"].after(0, lambda: None)
            break
    except RuntimeError:
        pass
    time.sleep(0.1)
r = res["racine"]
r.update()
H, L = r.winfo_height(), r.winfo_width()
verifier("la fenêtre tient dans l'écran 1024x600", H <= 600 and L <= 1024, (L, H))
tout = []


def parcourir(w):
    for c in w.winfo_children():
        tout.append(c)
        parcourir(c)
parcourir(r)
menu = [w for w in tout if isinstance(w, tkinter.Label) and int(w.cget("width")) == 11]
attendu = ["Accueil", "Voix et son", "Apparence", "Comptes et maison",
           "Personnes", "Vie privée", "Mon PC", "Aide"]
libelles = [" ".join(str(w.cget("text")).split()) for w in menu]
verifier("les huit rubriques de la 2.24, complètes et dans l'ordre", libelles == attendu, libelles)
verifier("toutes les rubriques sont visibles et cliquables",
         len(menu) == len(attendu) and all(w.winfo_viewable() and w.bind("<Button-1>") for w in menu))
bas = max((w.winfo_rooty() - r.winfo_rooty() + w.winfo_height()) for w in menu) if menu else 9999
verifier("la dernière catégorie est entièrement visible", bas <= H, (bas, H))
mode = [w for w in tout if isinstance(w, tkinter.Label) and "ssentiel" in str(w.cget("text"))]
verifier("le bouton Essentiel/Avancé existe", bool(mode))
if mode:
    b = mode[0].winfo_rooty() - r.winfo_rooty() + mode[0].winfo_height()
    verifier("le bouton Essentiel/Avancé est visible", b <= H, (b, H))
print("\n%d réussis, %d ratés." % (len(BONS), len(RATES)))
sys.stdout.flush()
os._exit(0 if not RATES else 1)
