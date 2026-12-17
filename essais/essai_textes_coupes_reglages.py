# -*- coding: utf-8 -*-
"""Cherche les textes COUPÉS dans toutes les pages des Réglages (hors écran, aucun clic réel).
Pour chaque taille de fenêtre, chaque page, toutes les sections ouvertes : un texte est coupé si la place qu'il reçoit
est plus petite que la place qu'il lui faut, ou s'il dépasse du bord droit de la carte qui le contient."""
import os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="textes_reglages_"), "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter, tkinter.font
import jarvis_reglages_ui as ui
TAILLES = [a for a in sys.argv[1:]] or ["normale", "1000x560", "900x520"]
res = {"coupes": {}, "pages": [], "erreur": None}
_init = tkinter.Tk.__init__


ECHELLE = float(os.environ.get("ESSAI_ECHELLE", "0") or 0)          # ex. 1.25, 1.5, 2 : échelle Windows simulée
ECRAN = os.environ.get("ESSAI_ECRAN", "")                           # ex. 1366x768 : taille d'écran simulée


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
    if ECHELLE:
        self.tk.call("tk", "scaling", ECHELLE * 96 / 72)
    if ECRAN:
        lw, lh = (int(x) for x in ECRAN.split("x"))
        self.winfo_screenwidth = lambda: lw
        self.winfo_screenheight = lambda: lh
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
CATS = ["Accueil", "Assistants IA", "Mémoire", "Voix et son", "Apparence", "Personnes", "Vie privée", "Mon PC", "Aide", "Soutenir Jarvis", "À propos"]


def tous(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(tous(c))
    return out


def texte(w):
    try:
        return str(w.cget("text"))
    except Exception:
        return ""


def visible(w):
    try:
        return w.winfo_ismapped() and w.winfo_viewable() and w.winfo_rootx() > -3000 - 30000
    except Exception:
        return False


def coupe(w):
    """Renvoie la raison si le texte de w n'a pas la place de s'afficher en entier."""
    t = texte(w)
    if not t.strip():
        return None
    if not visible(w):
        # écrasé à zéro par un voisin trop large : le parent est visible mais pas lui
        try:
            if w.winfo_manager() == "pack" and visible(w.master) and w.winfo_width() <= 1 and w.winfo_reqwidth() > 4:
                return "écrasé (largeur 0)"
        except Exception:
            pass
        return None
    try:
        enroule = int(float(w.cget("wraplength") or 0)) > 0
    except Exception:
        enroule = False
    try:
        f = tkinter.font.Font(root=r, font=w.cget("font"))
    except Exception:
        return None
    if "MDL2" in str(f.actual("family")):      # petites icônes : leur mesure déborde de 2 px sans rien couper
        return None
    larg = w.winfo_width()
    if larg <= 1:
        return None
    marge = 2 * (int(float(w.cget("padx") or 0)) + int(float(w.cget("bd") or 0)) + int(float(w.cget("highlightthickness") or 0)))
    besoin = max(f.measure(l) for l in t.split("\n")) + marge
    if not enroule and besoin > larg + 1:
        return f"place {larg} < besoin {besoin}"
    hb = f.metrics("linespace") * (len(t.split("\n")) if not enroule else 1)
    if w.winfo_height() + 1 < hb:
        return f"hauteur {w.winfo_height()} < {hb}"
    # caché en partie par un parent trop étroit (à gauche ou à droite) ?
    x1, x2 = w.winfo_rootx(), w.winfo_rootx() + larg
    p = w.master
    while p is not None and p is not r:
        if p.winfo_width() > 1:
            g, d = p.winfo_rootx(), p.winfo_rootx() + p.winfo_width()
            if x1 < g - 2 or x2 > d + 2:
                return f"caché par {p.winfo_class()} ({x1}-{x2} hors de {g}-{d})"
        p = p.master
    return None


def ouvrir_sections():
    for _ in range(40):
        t = next((w for w in tous(r) if isinstance(w, tkinter.Label) and texte(w).startswith("▸  ") and visible(w)), None)
        if t is None:
            return
        t.event_generate("<Button-1>", x=5, y=5)
        r.update()


def essai():
    try:
        for taille in TAILLES:
            if taille != "normale":
                r.geometry(taille)
            r.update()
            for cat in CATS:
                lab = next((w for w in tous(r) if isinstance(w, tkinter.Label)
                            and texte(w).replace("\n", " ") == cat and isinstance(w.master, tkinter.Canvas)), None)
                if lab is None:
                    res["coupes"].setdefault("(navigation)", []).append(f"onglet {cat} introuvable")
                    continue
                lab.event_generate("<Button-1>", x=3, y=3)
                r.update()
                ouvrir_sections()
                time.sleep(0.05)
                r.update()
                res["pages"].append((taille, cat))
                ws = tous(r)
                res.setdefault("stats", {})
                st = res["stats"].setdefault(taille, {"textes": 0, "menus": 0, "choix": 0, "sections": 0})
                st["sections"] += sum(1 for w in ws if isinstance(w, tkinter.Label) and texte(w).startswith("▾  ") and visible(w))
                for w in ws:
                    # menus déroulants : CHAQUE choix possible doit tenir dans le bouton, pas seulement celui affiché
                    if isinstance(w, tkinter.Menubutton) and visible(w):
                        st["menus"] += 1
                        try:
                            m = r.nametowidget(w.cget("menu"))
                            f = tkinter.font.Font(root=r, font=w.cget("font"))
                            for i in range((m.index("end") or 0) + 1):
                                if m.type(i) != "command" and m.type(i) != "radiobutton":
                                    continue
                                st["choix"] += 1
                                lib = str(m.entrycget(i, "label"))
                                if f.measure(lib) + 8 > w.winfo_width():
                                    res["coupes"].setdefault(f"{cat} | menu « {lib[:60]} »", []).append(
                                        f"{taille} : choix {f.measure(lib) + 8} > bouton {w.winfo_width()}")
                        except Exception as e:
                            res["coupes"].setdefault(f"{cat} | menu illisible", []).append(str(e))
                for w in ws:
                    if isinstance(w, (tkinter.Label, tkinter.Button, tkinter.Checkbutton, tkinter.Radiobutton, tkinter.Menubutton)):
                        if texte(w).strip() and visible(w):
                            st["textes"] += 1
                        raison = coupe(w)
                        if raison:
                            cle = f"{cat} | « {texte(w)[:70]} »"
                            res["coupes"].setdefault(cle, []).append(f"{taille} : {raison}")
    except Exception:
        import traceback
        res["erreur"] = traceback.format_exc()
    fait.set()


r.after(0, essai)
fait.wait(240)
print("pages vues :", len(res["pages"]), "| échelle réelle :", round(r.winfo_fpixels("1i") / 96, 2), "| fenêtre :",
      r.winfo_width(), "x", r.winfo_height(), "| contrôlés :", res.get("stats"))
if res["erreur"]:
    print("ERREUR :", res["erreur"][-800:])
for cle, l in sorted(res["coupes"].items()):
    print("COUPÉ  ", cle, "->", " ; ".join(sorted(set(l)))[:300])
print(f"{len(res['coupes'])} texte(s) coupé(s).")
sys.stdout.flush()
try:
    r.after(0, r.destroy)
except Exception:
    pass
os._exit(1 if res["coupes"] or res["erreur"] else 0)
