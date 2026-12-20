# -*- coding: utf-8 -*-
"""1.78 : onglet Apparence fusionné. Fenêtre isolée (fichiers de thème et de réglages provisoires, palette de couleurs
simulée) : créer un thème, le renommer, le supprimer, ouvrir/fermer une section. Les vrais fichiers ne sont pas touchés."""
import os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
DOSSIER_ESSAI = tempfile.mkdtemp(prefix="apparence_ui_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(DOSSIER_ESSAI, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_config
VRAI = jarvis_config.chemin("apparence.json")
avant = open(VRAI, "rb").read() if os.path.exists(VRAI) else None
FAUX = os.path.join(DOSSIER_ESSAI, "apparence.json")
_chemin = jarvis_config.chemin
jarvis_config.chemin = lambda *m: FAUX if m == ("apparence.json",) else _chemin(*m)
import jarvis_extras
jarvis_extras.FICHIER_APPARENCE = FAUX
import jarvis_reglages_ui as ui
ui.FICHIER = os.path.join(DOSSIER_ESSAI, "reglages.json")
open(ui.FICHIER, "w").write('{"mode_avance": true}')      # 1.78 : mode Avancé (tout est visible)
BONS, RATES, res, messages = [], [], {}, []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


import tkinter
from tkinter import colorchooser, messagebox
colorchooser.askcolor = lambda **k: ((17, 34, 51), "#112233")
tkinter.messagebox.showinfo = lambda t, m, **k: messages.append(m)
tkinter.messagebox.askyesno = lambda *a, **k: True
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
ui._fenetre["page"] = "Réacteur"                         # l'ancien nom doit mener à Apparence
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


def tous():
    sortie = []

    def parcourir(w):
        for c in w.winfo_children():
            sortie.append(c)
            parcourir(c)
    parcourir(r)
    return sortie


def tuiles():
    return [w for w in tous() if isinstance(w, tkinter.Canvas) and w.grid_info()]


def pastilles():
    return [w for w in tous() if isinstance(w, tkinter.Canvas) and str(w.cget("cursor")) == "hand2"
            and int(float(w.cget("highlightthickness"))) == 2 and w.cget("width") == w.cget("height")]


def etiquette(debut):
    return next((w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith(debut)), None)


def cliquer(w):
    w.event_generate("<Button-1>")
    r.update()


def essai():
    try:
        r.update()
        verifier("ouvert par l'ancien nom « Réacteur » : on arrive sur Apparence", etiquette("Couleurs et reflets") is not None
                 or etiquette("▾  Couleurs et reflets") is not None)
        def noms_visibles():
            return {c.itemcget(k, "text") for c in tuiles() for k in c.find_all() if c.type(k) == "text"}
        attendus = {"Bleu", "Vert", "Violet", "Iron Man", "Vice City", "Galaxie", "Forêt"}
        verifier("les sept palettes restent accessibles", attendus <= noms_visibles(), noms_visibles())
        verifier("7 thèmes de Jarvis + la tuile « Mon thème »", len(tuiles()) == 8, len(tuiles()))
        cliquer(tuiles()[-1])
        verifier("l'éditeur s'ouvre", any(isinstance(w, tkinter.Entry) and not w.get().startswith("Rechercher") for w in tous()))
        cliquer(etiquette("Enregistrer"))
        verifier("sans nom : refus expliqué, rien d'enregistré", bool(messages) and not jarvis_extras.themes_perso(), messages)
        saisie = next(w for w in tous() if isinstance(w, tkinter.Entry) and not w.get().startswith("Rechercher"))
        saisie.insert(0, "Mon Test")
        r.update()
        pastille = pastilles()[0]
        cliquer(pastille)
        saisie = next(w for w in tous() if isinstance(w, tkinter.Entry) and not w.get().startswith("Rechercher"))
        verifier("le nom saisi survit au changement de couleur", saisie.get() == "Mon Test", saisie.get())
        verifier("la couleur choisie apparaît", str(pastilles()[0].cget("bg")).lower() == "#112233", pastilles()[0].cget("bg"))
        n0 = len(pastilles())
        cliquer(etiquette("+ Une couleur"))
        verifier("une couleur de plus", len(pastilles()) == min(5, n0 + 1), (n0, len(pastilles())))
        cliquer(etiquette("Enregistrer"))
        p = jarvis_extras.themes_perso()
        verifier("thème enregistré, en minuscules, avec sa couleur", "mon test" in p and p["mon test"][0] == "#112233", p)
        verifier("et choisi", jarvis_extras.theme_actuel() == "mon test", jarvis_extras.theme_actuel())
        verifier("palettes après changement de thème", attendus <= noms_visibles(), noms_visibles())
        verifier("sa tuile est là (7 + 1 + la tuile « Mon thème »)", len(tuiles()) == 9, len(tuiles()))
        verifier("Modifier / Supprimer proposés", etiquette("Modifier ce thème") is not None and etiquette("Supprimer ce thème") is not None)
        cliquer(etiquette("Modifier ce thème"))
        saisie = next(w for w in tous() if isinstance(w, tkinter.Entry) and not w.get().startswith("Rechercher"))
        saisie.delete(0, "end")
        saisie.insert(0, "Mon Test 2")
        r.update()
        cliquer(etiquette("Enregistrer"))
        p = jarvis_extras.themes_perso()
        verifier("renommé : l'ancien nom a disparu", list(p) == ["mon test 2"], list(p))
        verifier("le thème renommé reste choisi", jarvis_extras.theme_actuel() == "mon test 2", jarvis_extras.theme_actuel())
        cliquer(etiquette("Modifier ce thème"))
        cliquer(etiquette("Annuler"))
        verifier("Annuler ferme l'éditeur sans rien changer", not any(isinstance(w, tkinter.Entry) and not w.get().startswith("Rechercher") for w in tous())
                 and list(jarvis_extras.themes_perso()) == ["mon test 2"])
        verifier("section fermée par défaut : Mode discret", etiquette("▸  Mode discret") is not None)
        cliquer(etiquette("▸  Mode discret"))
        verifier("elle s'ouvre", etiquette("▾  Mode discret") is not None and etiquette("Rétablir cette section") is not None)
        cliquer(etiquette("▾  Mode discret"))
        verifier("et se referme", etiquette("▸  Mode discret") is not None)
        cliquer(etiquette("Supprimer ce thème"))
        verifier("supprimé : plus de thème perso, retour en Vice City", not jarvis_extras.themes_perso()
                 and jarvis_extras.theme_actuel() == "vice city", jarvis_extras.theme_actuel())
    except Exception as e:
        import traceback
        res["erreur"] = traceback.format_exc()
    finally:
        fait.set()


r.after(0, essai)
fait.wait(60)
try:
    r.after(0, r.destroy)
    time.sleep(0.5)
except Exception:
    pass
if "erreur" in res:
    print(res["erreur"])
    RATES.append("erreur")
après = open(VRAI, "rb").read() if os.path.exists(VRAI) else None
verifier("le vrai fichier apparence.json n'a pas bougé", avant == après)
verifier("l'ancien onglet « Réacteur » n'est plus dans la liste", '("Réacteur", page_reacteur)' not in open(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_reglages_ui.py"), encoding="utf-8").read())
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.exit(1 if RATES else 0)
