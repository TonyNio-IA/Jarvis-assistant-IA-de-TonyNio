# -*- coding: utf-8 -*-
"""Réglage « Notes Obsidian » (Personnes > Comptes) : fenêtre hors écran, faux coffre, choix du dossier simulé.
La recherche « obsidian » mène au réglage ; l'interrupteur demande le dossier, l'enregistre, puis s'éteint.
ESSAI_PETIT=1 : petite fenêtre (1000 x 560)."""
import json, os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
base = tempfile.mkdtemp(prefix="obs_reglages_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(base, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter
import tkinter.filedialog, tkinter.messagebox
import jarvis_obsidian
jarvis_obsidian.FICHIER = os.path.join(base, "obsidian.json")          # jamais le vrai fichier
coffre = os.path.join(base, "Mon coffre")
os.makedirs(os.path.join(coffre, ".obsidian"))
tkinter.filedialog.askdirectory = lambda **k: coffre.replace("\\", "/")
tkinter.messagebox.askyesno = lambda *a, **k: True
tkinter.messagebox.showwarning = lambda *a, **k: None
import jarvis_guide_obsidian
GUIDE = []


def guide_simule():
    """Le guide s'ouvre ; la personne le suit jusqu'au bout : il active les notes avec le coffre choisi."""
    GUIDE.append(1)
    jarvis_obsidian.regler(actif=True, dossier=coffre)
jarvis_guide_obsidian.ouvrir = guide_simule
import jarvis_reglages_ui as ui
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


def geo(self, g=None):
    if g and "+" in str(g):
        g = str(g).split("+")[0] + "+-4000+40"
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
TITRE = "Notes Obsidian : Jarvis écrit et cherche dans mes notes"


def tous(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(tous(c))
    return out


def pomper(sec):
    fin = time.time() + sec
    while time.time() < fin:
        r.update()
        time.sleep(0.02)


def toile_page():
    toiles = [w for w in tous(r) if isinstance(w, tkinter.Canvas) and w.cget("yscrollcommand")]
    return max(toiles, key=lambda t: t.winfo_width())


def libelle(texte):
    return [w for w in tous(toile_page()) if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith(texte)]


def visible(lbl):
    toile = toile_page()
    haut = lbl.winfo_rooty() - toile.winfo_rooty()
    return 0 <= haut and haut + lbl.winfo_height() <= toile.winfo_height() + 2


def interrupteur_obsidian():
    lbl = libelle(TITRE)[0]
    cadre = lbl.master.master
    return next(w for w in cadre.winfo_children() if isinstance(w, tkinter.Canvas))


def essai():
    try:
        if os.environ.get("ESSAI_PETIT") == "1":
            r.geometry("1000x560")
        r.update()
        champ = next(w for w in tous(r) if isinstance(w, tkinter.Entry))
        champ.focus_force()
        champ.delete(0, "end")
        champ.insert(0, "obsidian")
        pomper(0.9)
        ouvrir = [b for b in tous(r) if isinstance(b, tkinter.Label) and str(b.cget("text")) == "Ouvrir"]
        res["resultats"] = len(ouvrir)
        if ouvrir:
            ouvrir[0].event_generate("<Button-1>", x=5, y=5)
            pomper(1.0)
        cibles = libelle(TITRE)
        res["trouve"] = bool(cibles)
        res["visible"] = bool(cibles) and visible(cibles[0])
        interrupteur_obsidian().event_generate("<Button-1>", x=5, y=5)
        pomper(3.5)
        res["guide"] = len(GUIDE)
        res["apres_marche"] = jarvis_obsidian.reglages()
        res["reste_visible"] = bool(libelle(TITRE)) and visible(libelle(TITRE)[0])
        res["dossier_affiche"] = bool(libelle("Dossier : Mon coffre"))
        res["aide_active"] = bool(libelle("« Note dans mes notes"))
        res["comment_allume"] = bool(libelle("Comment utiliser Obsidian"))
        interrupteur_obsidian().event_generate("<Button-1>", x=5, y=5)
        pomper(1.0)
        res["apres_arret"] = jarvis_obsidian.reglages()
        res["aide_eteinte"] = bool(libelle("Éteint :"))
        res["comment_eteint"] = bool(libelle("Comment utiliser Obsidian"))
    except Exception:
        import traceback
        res["erreur"] = traceback.format_exc()
    fait.set()


r.after(0, essai)
fait.wait(120)
verifier("pas d'erreur", "erreur" not in res, res.get("erreur", "")[-700:])
verifier("la recherche « obsidian » trouve le réglage", res.get("resultats", 0) >= 1, res.get("resultats"))
verifier("« Ouvrir » amène sur le réglage, visible", res.get("trouve") and res.get("visible"), (res.get("trouve"), res.get("visible")))
m = res.get("apres_marche") or {}
verifier("allumer la première fois ouvre le guide pas à pas", res.get("guide") == 1, res.get("guide"))
verifier("allumé : le dossier choisi est enregistré", m.get("actif") and os.path.normcase(m.get("dossier", "")) == os.path.normcase(coffre), m)
verifier("allumé : le dossier est affiché", res.get("dossier_affiche"))
verifier("après le clic, la page reste sur le réglage", res.get("reste_visible"))
verifier("allumé : les phrases à dire sont affichées", res.get("aide_active"))
a = res.get("apres_arret") or {}
verifier("éteint : désactivé, dossier gardé", a.get("actif") is False and a.get("dossier"), a)
verifier("éteint : l'explication est affichée", res.get("aide_eteinte"))
verifier("configuration finie : le bouton « Comment utiliser Obsidian » apparaît", res.get("comment_allume"))
verifier("éteint : pas de bouton « Comment utiliser Obsidian »", res.get("comment_eteint") is False)
verifier("le vrai fichier n'est pas touché", jarvis_obsidian.FICHIER.startswith(base))
try:
    r.after(0, r.destroy)
except Exception:
    pass
print(f"{len(BONS)} / {len(BONS) + len(RATES)} essais réussis.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
