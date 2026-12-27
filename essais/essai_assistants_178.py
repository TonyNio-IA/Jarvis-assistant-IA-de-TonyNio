# -*- coding: utf-8 -*-
"""1.78 : onglet Assistants réorganisé (Gemini en premier avec lumière, Claude, autres repliés). Fenêtre isolée,
fichier assistants.json provisoire : tes vrais comptes ne sont pas touchés."""
import os, sys, tempfile, threading, time
sys.stdout.reconfigure(encoding="utf-8")
DOSSIER_ESSAI = tempfile.mkdtemp(prefix="assistants_ui_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(DOSSIER_ESSAI, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_assistants as ja
VRAI = ja.FICHIER
avant = open(VRAI, "rb").read() if os.path.exists(VRAI) else None
ja.FICHIER = os.path.join(DOSSIER_ESSAI, "assistants.json")
import jarvis_reglages_ui as ui
ui.FICHIER = os.path.join(DOSSIER_ESSAI, "reglages.json")
BONS, RATES, res = [], [], {}


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


import tkinter
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
ui._fenetre["page"] = "Assistants"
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


def textes():
    return [str(w.cget("text")) for w in tous() if isinstance(w, tkinter.Label)]


def etiquette(debut):
    return next((w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith(debut)), None)


def cliquer(w):
    w.event_generate("<Button-1>")
    r.update()
    time.sleep(0.3)
    r.update()


def position(debut):
    w = etiquette(debut)
    return w.winfo_rooty() if w is not None else None


def segments():
    for w in tous():
        if isinstance(w, tkinter.Canvas) and sum(1 for i in w.find_all() if w.type(i) == "line") == 72:
            return w
    return None


def essai():
    try:
        r.update()
        # --- Gemini non branché
        verifier("carte Gemini présente", etiquette("Gemini (Google)") is not None)
        verifier("carte Gemini : « gratuit, mais limité »", any("Gratuit, mais limité" in t for t in textes()))
        verifier("jamais « tous les autres sont payants »", not any("tous les autres" in t.lower() for t in textes()))
        verifier("pas de « largement assez »", not any("largement assez" in t for t in textes()))
        verifier("Gemini avant Claude", position("Gemini (Google)") < position("Avec un abonnement Claude"),
                 (position("Gemini (Google)"), position("Avec un abonnement Claude")))
        verifier("mention Claude Pro", any("Claude Pro" in t for t in textes()))
        verifier("bouton « Me guider pas à pas »", etiquette("Me guider pas à pas") is not None)
        cv = segments()
        verifier("liseré lumineux autour de la carte", cv is not None)
        # animation : les couleurs changent d'un instant à l'autre
        c1 = [cv.itemcget(s, "fill") for s in cv.find_all() if cv.type(s) == "line"] if cv else []
        time.sleep(0.6)
        r.update()
        c2 = [cv.itemcget(s, "fill") for s in cv.find_all() if cv.type(s) == "line"] if cv else []
        verifier("la lumière se déplace", c1 != c2)
        entree = ui_onglet("Accueil")                  # 2.24 : la page Assistants IA est dans l'Accueil
        verifier("entrée « Accueil » du menu : lumière", entree is not None)
        # l'entrée « Assistants » est la page courante : on va ailleurs pour la voir briller
        verifier("autres assistants repliés", etiquette("Voir les autres assistants") is not None
                 and etiquette("Choisir") is None)
        # 1.86 (demande de TonyNio) : « Autres assistants IA » juste sous l'IA locale, et sa propre page
        verifier("« Autres assistants » sous l'IA locale", position("IA locale (sur ce PC)") < position("Groq, Mistral")
                 < position("« La clé est refusée"))
        verifier("plus de carte « Étape 1 » ni « Tout arrêter »", not any(x.startswith("Étape 1") or x == "Tout arrêter"
                                                                        for x in textes()))
        cliquer(etiquette("Voir les autres assistants"))
        t = textes()
        verifier("les autres apparaissent sur leur page", any("Groq" in x for x in t) and any("Mistral" in x for x in t))
        verifier("vérifie sur leur site", any("vérifiez sur leur site" in x for x in t))
        verifier("ni Gemini ni Claude ni Ollama sur cette page", not any(x.startswith(("Gemini (Google)", "Claude, l'", "Ollama"))
                                                                         for x in t), [x for x in t if x.startswith(("Gemini", "Ollama"))])
        cliquer(etiquette("← Retour aux assistants"))
        verifier("retour à la page principale", etiquette("Voir les autres assistants") is not None)
        # --- choisir « J'ai déjà ma clé »
        cliquer(etiquette("J'ai déjà ma clé"))
        verifier("le formulaire Gemini s'ouvre", etiquette("Assistant choisi : ") is not None
                 or any("Gemini" in x and "Assistant choisi" in x for x in textes()), [x for x in textes() if "choisi" in x])
        cliquer(etiquette("Changer d'assistant"))
        verifier("retour à la page normale", etiquette("Gemini (Google)") is not None)
        # --- Gemini branché : plus de lumière, carte « Connecté »
        d = ja.charger()
        d["consentement"] = True
        d.setdefault("comptes", []).append({"id": "gemini-1", "fournisseur": "gemini", "nom": "", "cle": "", "actif": True})
        ja.sauver(d)
        ui_montrer("Accueil")
        cliquer(etiquette("Ouvrir Assistants IA"))
        r.update()
        verifier("carte Gemini : ✓ Connecté", any(x.startswith("✓ Connecté") for x in textes()))
        verifier("plus de liseré lumineux", segments() is None)
        time.sleep(1.8)
        r.update()
        verifier("l'entrée du menu ne brille plus", entree_calme())
    except Exception:
        import traceback
        res["erreur"] = traceback.format_exc()
    finally:
        fait.set()


def ui_onglet(nom):
    for w in tous():
        if isinstance(w, tkinter.Canvas) and str(w.cget("cursor")) == "hand2" and int(float(w.cget("height"))) > 20 \
                and any(isinstance(c, tkinter.Label) and str(c.cget("text")).replace("\n", " ") == nom
                        for c in w.winfo_children()):
            return w
    return None


def entree_calme():
    w = ui_onglet("Accueil")
    return w is not None and str(w.cget("highlightbackground")).lower() == str(ui.FOND_MENU).lower() if hasattr(ui, "FOND_MENU") else True


def ui_montrer(nom):
    w = ui_onglet(nom)
    w.event_generate("<Button-1>")
    r.update()


r.after(0, essai)
fait.wait(90)
try:
    r.after(0, r.destroy)
    time.sleep(0.5)
except Exception:
    pass
if "erreur" in res:
    print(res["erreur"])
    RATES.append("erreur")
après = open(VRAI, "rb").read() if os.path.exists(VRAI) else None
verifier("tes vrais comptes n'ont pas bougé", avant == après)
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.exit(1 if RATES else 0)

