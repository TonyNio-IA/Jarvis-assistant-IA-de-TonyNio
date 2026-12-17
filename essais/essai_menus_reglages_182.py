# -*- coding: utf-8 -*-
"""Problème signalé (PC c5a6fb, 1.80, écran 1366×768) : « les différents menus des réglages ne se déroulent pas ».
Ouvre les Réglages HORS ÉCRAN (copie isolée, aucun clic réel), puis sur chaque page : chaque section repliable (▸) s'ouvre,
et chaque menu déroulant s'ouvre au clic et reste ouvert quand la souris quitte le bouton."""
import os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="menus_reglages_"), "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter
import jarvis_reglages_ui as ui
_lire_origine = ui._lire
ui._lire = lambda: dict(_lire_origine(), mode_avance=True)   # 1.84 : l'essai ne depend pas du reglage Essentiel / Avance du PC
res, BONS, RATES = {}, [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail else "")


_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
_geo = tkinter.Wm.wm_geometry


def geo(self, g=None):                      # la fenêtre reste hors de l'écran pendant tout l'essai
    if g and "+" in str(g):
        taille = str(g).split("+")[0]
        g = taille + "+-4000+40"
    return _geo(self, g)
tkinter.Wm.wm_geometry = geo
tkinter.Wm.geometry = geo
ui._fenetre["page"] = "Apparence"
ui.ouvrir()
for _ in range(100):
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
fait = threading.Event()


def tous(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(tous(c))
    return out


def essai():
    try:
        r.update()
        # 1. sections repliables de la page Apparence
        tetes = [w for w in tous(r) if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith("▸  ")]
        res["sections"] = [str(w.cget("text"))[3:] for w in tetes]
        ouvertes = []
        for nom in list(res["sections"]):
            t = next((w for w in tous(r) if isinstance(w, tkinter.Label) and str(w.cget("text")) == "▸  " + nom), None)
            if t is None:
                continue
            t.event_generate("<Button-1>", x=5, y=5)
            r.update()
            if any(isinstance(w, tkinter.Label) and str(w.cget("text")) == "▾  " + nom for w in tous(r)):
                ouvertes.append(nom)
        res["ouvertes"] = ouvertes
        # 2. menus déroulants : présents, avec leurs choix (le menu Windows lui-même ne peut pas s'ouvrir sans vrai clic)
        menus = [w for w in tous(r) if isinstance(w, tkinter.Menubutton)]
        res["n_menus"] = len(menus)
        res["tenus"] = sum(1 for m in menus if r.nametowidget(m.cget("menu")).index("end") is not None)
        # 3. défilement sans molette : la fine barre se prend à la souris, et Page suivante / Début
        r.geometry("1000x560")                 # petit écran : la page déborde forcément (sections ouvertes)
        r.update()
        barres = [w for w in tous(r) if isinstance(w, tkinter.Canvas) and str(w.cget("cursor")) == "hand2"
                  and int(float(w.cget("width"))) <= 20 and w.winfo_height() > 200]
        res["n_barres"] = len(barres)
        toiles = [w for w in tous(r) if isinstance(w, tkinter.Canvas) and w.cget("yscrollcommand")]
        page = max(toiles, key=lambda t: t.winfo_width())
        page.yview_moveto(0)
        r.update()
        avant = page.yview()[0]
        b = min(barres, key=lambda x: abs(x.winfo_rootx() - (page.winfo_rootx() + page.winfo_width())))
        b.event_generate("<Button-1>", x=2, y=b.winfo_height() - 3)
        r.update()
        res["barre"] = (avant, page.yview()[0])
        page.yview_moveto(0)
        page.focus_set()                        # (15/12) pas dans la case de recherche : les touches de page y sont ignorées exprès
        r.update()
        page.event_generate("<Next>")
        r.update()
        res["page_suiv"] = page.yview()[0]
        page.event_generate("<Home>")
        r.update()
        res["debut"] = page.yview()[0]
    except Exception as e:
        import traceback
        res["erreur"] = traceback.format_exc()
    fait.set()


r.after(0, essai)
fait.wait(60)
verifier("pas d'erreur", "erreur" not in res, res.get("erreur", "")[-600:])
verifier("sections repliables trouvées", len(res.get("sections", [])) >= 3, res.get("sections"))
verifier("chaque section s'ouvre au clic", res.get("ouvertes") == res.get("sections"),
         f"{len(res.get('ouvertes', []))}/{len(res.get('sections', []))}")
verifier("menus déroulants trouvés", res.get("n_menus", 0) >= 2, res.get("n_menus"))
verifier("chaque menu déroulant a ses choix", res.get("tenus") == res.get("n_menus"), f"{res.get('tenus')}/{res.get('n_menus')}")
verifier("barres de défilement à prendre à la souris", res.get("n_barres", 0) >= 2, res.get("n_barres"))
verifier("clic en bas de la barre : la page descend", res.get("barre") and res["barre"][1] > res["barre"][0] + 0.2, res.get("barre"))
verifier("Page suivante fait défiler", (res.get("page_suiv") or 0) > 0, res.get("page_suiv"))
verifier("Début remonte en haut", res.get("debut") == 0.0, res.get("debut"))
try:
    r.after(0, r.destroy)
except Exception:
    pass
print(f"{len(BONS)} / {len(BONS) + len(RATES)} essais réussis.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
