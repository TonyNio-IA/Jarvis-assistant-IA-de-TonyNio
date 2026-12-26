# -*- coding: utf-8 -*-
"""2.23 (n° 272) : les réglages s'ouvrent même quand une autre fenêtre de Jarvis est déjà ouverte.
Avant : « Trois petites questions » ou « Signaler un problème » ouverte -> « J'ouvre mes réglages », et rien
(« image pyimage2 does not exist »). Vraies fenêtres de Jarvis, HORS ÉCRAN, données provisoires, rien n'est envoyé."""
import os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="ensemble_"), "journal.jsonl")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="ensemble_donnees_")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tkinter
import jarvis_tk_sur
import jarvis_reglages_ui as ui
import jarvis_rapports_ui as U
import jarvis_soutien_ui as S

BONS, RATES = 0, 0
_lire = ui._lire
ui._lire = lambda: dict(_lire(), mode_avance=True)


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    print(("OK   " if ok else "NON  ") + quoi + ("" if ok or not detail else f"  [{detail}]"), flush=True)


ouvertes, _init, _geo = [], tkinter.Tk.__init__, tkinter.Wm.wm_geometry


def init(self, *a, **k):
    _init(self, *a, **k)
    ouvertes.append(self)


def geo(self, g=None):
    return _geo(self, str(g).split("+")[0] + "+-4000+40" if g and "+" in str(g) else g)


tkinter.Tk.__init__, tkinter.Wm.wm_geometry, tkinter.Wm.geometry = init, geo, geo


def dans(r, f, delai=40):
    """Exécute f dans le fil de la fenêtre r. Renvoie (résultat, erreur)."""
    fini, out = threading.Event(), [None, None]

    def faire():
        try:
            out[0] = f()
        except Exception as e:
            out[1] = f"{type(e).__name__} {e}"
        fini.set()
    fin = time.time() + delai
    while True:
        try:
            r.after(0, faire)
            break
        except (RuntimeError, tkinter.TclError):   # la fenêtre n'a pas encore commencé à tourner, ou elle a échoué
            if time.time() > fin:
                return [None, "la fenêtre ne tourne pas"]
            time.sleep(0.1)
    return out if fini.wait(delai) else [None, "la fenêtre ne répond pas"]


def nouvelle(ouvrir, delai=60):
    n = len(ouvertes)
    ouvrir()
    fin = time.time() + delai
    while time.time() < fin and len(ouvertes) == n:
        time.sleep(0.05)
    return ouvertes[n] if len(ouvertes) > n else None


def tous(w):
    for c in w.winfo_children():
        yield c
        yield from tous(c)


def reglages(page):
    """Ouvre les réglages. Renvoie (fenêtre, erreur)."""
    ui._fenetre.pop("echec", None)
    ui._fenetre["page"] = page
    r = nouvelle(ui.ouvrir)
    if r is None:
        return None, "pas de fenêtre"
    fin = time.time() + 60
    while time.time() < fin:
        if ui._fenetre.get("echec"):
            return None, ui._fenetre["echec"][1]
        nb, err = dans(r, lambda: sum(1 for _ in tous(r)), 2)
        if nb and nb > 30:
            return r, None
        time.sleep(0.2)
    return None, "fenêtre vide"


def fermer(r):
    dans(r, lambda: r.after(10, r.destroy))
    for _ in range(100):
        if r is not None and not ui._fenetre.get("ouverte"):
            break
        time.sleep(0.05)
    time.sleep(0.3)


AUTRES = [("Trois petites questions", U.ouvrir_questionnaire), ("Signaler un problème", lambda: U.ouvrir_message("probleme")),
          ("Proposer une amélioration", lambda: U.ouvrir_message("idee"))]
for nom, ouvrir in AUTRES:
    a = nouvelle(ouvrir)
    note(a is not None and dans(a, lambda: True)[0], f"« {nom} » s'ouvre")
    for page in ("Accueil", "Soutenir Jarvis"):
        r, err = reglages(page)
        note(r is not None, f"« {nom} » ouverte : les réglages s'ouvrent sur « {page} »", err)
        if r is not None:
            fermer(r)
    note(dans(a, lambda: a.winfo_exists())[0], f"« {nom} » est restée ouverte et répond")
    dans(a, lambda: a.after(10, a.destroy))
    time.sleep(0.5)

# dans l'autre sens : les réglages d'abord
r, err = reglages("Accueil")
note(r is not None, "les réglages s'ouvrent seuls", err)
for nom, ouvrir in AUTRES:
    a = nouvelle(ouvrir)
    nb, err = dans(a, lambda: sum(1 for _ in tous(a))) if a is not None else (0, "pas de fenêtre")
    note(nb and nb > 5, f"réglages ouverts : « {nom} » s'ouvre aussi", err)
    if a is not None:
        dans(a, lambda: a.after(10, a.destroy))
        time.sleep(0.3)
note(dans(r, lambda: r.winfo_exists())[0], "les réglages répondent toujours")
fermer(r)

# ce qui se crée sans dire dans quelle fenêtre : chacun chez soi
libre, resultat = threading.Event(), {}
pret = threading.Event()


def premiere():
    f = tkinter.Tk(); f.withdraw(); pret.set()
    while not libere.is_set():
        f.update(); time.sleep(0.01)
    f.destroy()


def seconde():
    f = tkinter.Tk(); f.withdraw()
    try:
        c = tkinter.Canvas(f)
        c.create_image(5, 5, image=S.image_coeur(17, "#ff3b5c"))
        v = tkinter.StringVar(); e = tkinter.Entry(f, textvariable=v); e.insert(0, "abc")
        k = tkinter.BooleanVar(value=False); tkinter.Checkbutton(f, variable=k).invoke()
        resultat["ok"] = v.get() == "abc" and k.get() is True and jarvis_tk_sur.racine() is f
    except Exception as x:
        resultat["erreur"] = str(x)
    f.destroy()


libere = libre
f1 = threading.Thread(target=premiere, daemon=True); f1.start(); pret.wait(10)
f2 = threading.Thread(target=seconde, daemon=True); f2.start(); f2.join(20); libre.set(); f1.join(10)
note(resultat.get("ok"), "image, texte saisi et case cochée vont dans la bonne fenêtre", resultat.get("erreur"))
print(f"TOTAL {BONS} sur {BONS + RATES}", flush=True)
os._exit(1 if RATES else 0)
