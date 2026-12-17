# -*- coding: utf-8 -*-
"""Mesure le temps de passage d'une page des Réglages à l'autre (hors écran), 2 tours : 1er passage puis retour."""
import cProfile, io, os, pstats, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="vitesse_reglages_"), "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter
import jarvis_reglages_ui as ui
res = {"t": []}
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
t0 = time.time()
ui._fenetre["page"] = "Apparence"
ui.ouvrir()
for _ in range(200):
    time.sleep(0.05)
    if "racine" in res and ui._fenetre.get("ouverte"):
        break
res["ouverture"] = time.time() - t0
time.sleep(1.5)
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
import profile as _pf
PROFIL = _pf.Profile() if "--profil" in sys.argv else None


def tous(w):
    out = []
    for c in w.winfo_children():
        out.append(c)
        out.extend(tous(c))
    return out


def essai():
    try:
        for tour in (1, 2):
            for cat in CATS:
                lab = next(w for w in tous(r) if isinstance(w, tkinter.Label) and str(w.cget("text")).replace("\n", " ") == cat
                           and isinstance(w.master, tkinter.Canvas))
                t = time.perf_counter()
                if PROFIL and tour == 2:
                    PROFIL.runcall(lambda: (lab.event_generate("<Button-1>", x=3, y=3), r.update()))
                else:
                    lab.event_generate("<Button-1>", x=3, y=3)
                    t_ev = time.perf_counter() - t
                    r.update()
                    if os.environ.get("JARVIS_MESURE_REGLAGES"):
                        print(f"MESURE clic {cat} : clic {t_ev*1000:.0f} ms, puis update {(time.perf_counter()-t-t_ev)*1000:.0f} ms", flush=True)
                res["t"].append((tour, cat, time.perf_counter() - t))
    except Exception:
        import traceback
        res["erreur"] = traceback.format_exc()
    fait.set()


r.after(0, essai)
fait.wait(240)
print(f"ouverture de la fenêtre : {res['ouverture']:.2f} s")
for tour, cat, t in res["t"]:
    print(f"  tour {tour}  {cat:<12} {t * 1000:6.0f} ms")
for tour in (1, 2):
    l = [t for x, _, t in res["t"] if x == tour]
    if l:
        print(f"tour {tour} : moyenne {sum(l) / len(l) * 1000:.0f} ms, pire {max(l) * 1000:.0f} ms")
if res.get("erreur"):
    print(res["erreur"])
if PROFIL:
    s = io.StringIO()
    st_ = pstats.Stats(PROFIL, stream=s).sort_stats("cumulative")
    st_.print_stats(40)
    st_.print_callers("connecte|diagnostic|redessiner")
    print(s.getvalue()[:6000])
sys.stdout.flush()
os._exit(0)
