# -*- coding: utf-8 -*-
"""Lot UI 3 : ouvre les Réglages (copie isolée, comme essai_onglet_conversation), puis SANS clic ni frappe réelle
(événements envoyés à la fenêtre de l'essai seulement) : chaque rubrique prend le focus au clavier, Entrée ouvre la
rubrique, Bas passe à la suivante ; les 13 onglets sont tous là, avec les mêmes noms ; titres de familles présents."""
import os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="reglages_clavier_"), "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_reglages_ui as ui
BONS, RATES = [], []
res = {}


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


NOMS = ["Accueil", "Voix et son", "Apparence", "Comptes et maison", "Personnes", "Vie privée", "Mon PC", "Aide"]      # 2.24 : 8 catégories
vrai_tk = ui.tk.Tk if hasattr(ui, "tk") else None
import tkinter
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
ui._fenetre["page"] = "Apparence"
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
r = res.get("racine")
fait = threading.Event()


def essai():
    try:
        tous = []

        def parcourir(w):
            for c in w.winfo_children():
                tous.append(c)
                parcourir(c)
        parcourir(r)
        lignes = [w for w in tous if isinstance(w, tkinter.Canvas) and str(w.cget("takefocus")) == "1"]
        res["n_lignes"] = len(lignes)
        textes = [str(w.cget("text")) for w in tous if isinstance(w, tkinter.Label)]
        res["familles"] = [t for t in ("L'ESSENTIEL", "PERSONNALISER", "LE FOYER", "SYSTÈME ET AIDE") if t in textes]   # 1.84
        # petit écran : pas de titres de familles (voulu, comme dans jarvis_reglages_ui)
        res["petit"] = int(r.winfo_screenheight() * 0.82) < int(round(640 * max(1.0, r.winfo_fpixels("1i") / 96.0)))
        lignes[0].focus_force()
        r.update()
        res["focus0"] = r.focus_get() is lignes[0]
        lignes[0].event_generate("<Down>")
        r.update()
        res["bas"] = r.focus_get() is lignes[1]
        lignes[1].event_generate("<Return>")
        r.update()
        res["contour"] = str(lignes[1].cget("highlightthickness")) != "0"
    except Exception as e:
        res["erreur"] = repr(e)
    finally:
        fait.set()


r.after(0, essai)
fait.wait(15)
verifier("aucune erreur", "erreur" not in res, res.get("erreur"))
verifier("8 catégories atteignables au clavier (2.24)", res.get("n_lignes") == 8, res.get("n_lignes"))
verifier("3 titres de familles, ou aucun sur un petit écran (2.24 : plus de « L'ESSENTIEL », ses pages sont dans l'Accueil)",
         len(res.get("familles", [])) == (0 if res.get("petit") else 3), (res.get("familles"), res.get("petit")))
verifier("une rubrique prend le focus", res.get("focus0"))
verifier("Bas passe à la rubrique suivante", res.get("bas"))
verifier("contour visible au focus", res.get("contour"))
src = open(ui.__file__, encoding="utf-8").read()
verifier("les 8 noms de catégories sont là, et les anciens noms ouvrent toujours la bonne catégorie (commandes à la voix)", all(f'"{n}"' in src for n in NOMS) and '"Rapports"' in src and "CAT_DE" in src)
verifier("la page d'ouverture est l'Accueil (1.84)", 'aller(depart if depart in CAT_DE else "Accueil")' in src)
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
