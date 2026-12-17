# -*- coding: utf-8 -*-
"""1.85 : nom d'appel depuis les Réglages (interrupteur + nom écrit à la main -> apprentissage à la voix).
Partie 1 : la logique (dépôt de la demande, reprise par la boucle d'écoute). Partie 2 : la fenêtre des Réglages
en petit écran (1024x600), page Système. Fichiers temporaires : rien n'est touché sur le PC."""
import os, sys, tempfile, time, json, tkinter
sys.stdout.reconfigure(encoding="utf-8")
D = tempfile.mkdtemp(prefix="nom_appel_reglages_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_nom_appel as na
na.FICHIER = os.path.join(D, "nom_appel.json")
na.DEMANDE = os.path.join(D, "nom_appel_demande.json")
na._cache["mtime"] = None
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


def relancer():
    na._dernier_controle[0] = 0.0


# ---------- Partie 1 : logique ----------
ok, msg = na.demander_depuis_reglages("Friday", enfant=True)
verifier("mode enfant refusé", not ok and "adulte" in msg, msg)
ok, msg = na.demander_depuis_reglages("Friday", invite=True)
verifier("invité refusé", not ok and "adulte" in msg, msg)
verifier("rien déposé pour l'enfant", not os.path.exists(na.DEMANDE))
ok, msg = na.demander_depuis_reglages("oui")
verifier("nom interdit refusé", not ok, msg)
ok, msg = na.demander_depuis_reglages("")
verifier("nom vide refusé", not ok, msg)
ok, msg = na.demander_depuis_reglages("  Friday  ")
verifier("nom valide accepté", ok and "Friday".lower() in msg.lower(), msg)
verifier("demande déposée", os.path.exists(na.DEMANDE))
relancer()
phrase = na.demande_reglages()
verifier("la boucle d'écoute lance l'apprentissage", bool(phrase) and str(na.NB_PRONONCIATIONS) in phrase, phrase)
verifier("apprentissage en cours", na.apprentissage_en_cours())
verifier("demande effacée après lecture", not os.path.exists(na.DEMANDE))
relancer()
verifier("pas deux fois", na.demande_reglages() is None)
na._etat.update(phase="", nom="", recus=[])
# demande trop vieille (Jarvis était éteint depuis longtemps)
with open(na.DEMANDE, "w", encoding="utf-8") as f:
    json.dump({"nom": "friday", "quand": time.time() - 3600}, f)
relancer()
verifier("demande trop vieille ignorée", na.demande_reglages() is None and not na.apprentissage_en_cours())
# fichier abîmé
with open(na.DEMANDE, "w", encoding="utf-8") as f:
    f.write("{abîmé")
relancer()
verifier("fichier abîmé sans plantage", na.demande_reglages() is None and not os.path.exists(na.DEMANDE))
# limitation : pas plus d'une lecture toutes les 2 secondes
na.demander_depuis_reglages("Friday")
na._dernier_controle[0] = time.time()
verifier("contrôle limité à toutes les 2 s", na.demande_reglages() is None and os.path.exists(na.DEMANDE))
os.remove(na.DEMANDE)
na._ecrire("friday", ["friday", "fraille day"])
verifier("nom enregistré", na.nom() == "friday")
na.effacer()
verifier("effacer : retour à Jarvis seul", na.nom() == "" and na.motif() == "(?:jarvis)")

# ---------- Partie 2 : fenêtre des Réglages en petit écran ----------
import jarvis_assistants as ja
ja.FICHIER = os.path.join(D, "assistants.json")
import jarvis_reglages_ui as ui
ui.FICHIER = os.path.join(D, "reglages.json")
res = {"infos": [], "avert": []}
tkinter.Tk.winfo_screenwidth = lambda self: 1024
tkinter.Tk.winfo_screenheight = lambda self: 600
_init = tkinter.Tk.__init__


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
tkinter.Tk.__init__ = init
from tkinter import messagebox
messagebox.showinfo = lambda titre, texte, **k: res["infos"].append(texte)
messagebox.showwarning = lambda titre, texte, **k: res["avert"].append(texte)
messagebox.askyesno = lambda titre, texte, **k: True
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


def tous():
    liste = []

    def parcourir(w):
        for c in w.winfo_children():
            liste.append(c)
            parcourir(c)
    parcourir(r)
    return liste


def texte_de(w):
    try:
        return str(w.cget("text"))
    except Exception:
        return ""


def aller_systeme():
    menu = [w for w in tous() if isinstance(w, tkinter.Label) and int(w.cget("width") or 0) == 11
            and "Voix et son" in texte_de(w)]          # 1.85 : le mot d'appel est rangé dans Voix et son
    if not menu:
        return False
    menu[0].event_generate("<Button-1>")
    r.update()
    time.sleep(0.5)
    r.update()
    return True


verifier("page Système ouverte", aller_systeme())
etiquettes = [w for w in tous() if isinstance(w, tkinter.Label) and "Personnaliser le mot d'appel" in texte_de(w)]
verifier("le réglage « Personnaliser le mot d'appel » existe", len(etiquettes) == 1, [texte_de(w) for w in tous() if "Syst" in texte_de(w)][:5])
if etiquettes:
    carte = etiquettes[0].master
    inter = [w for w in carte.winfo_children() if isinstance(w, tkinter.Canvas)]
    verifier("avec un interrupteur", len(inter) == 1)
    verifier("pas de champ tant que l'interrupteur est éteint",
             not [w for w in tous() if isinstance(w, tkinter.Entry) and int(w.cget("width")) == 18])
    L = r.winfo_width()
    droite = inter[0].winfo_rootx() - r.winfo_rootx() + inter[0].winfo_width() if inter else 9999
    verifier("l'interrupteur tient dans la largeur (petit écran)", droite <= L, (droite, L))
    if inter:
        inter[0].event_generate("<Button-1>")
        r.update()
        time.sleep(0.4)
        r.update()
    champs = [w for w in tous() if isinstance(w, tkinter.Entry) and int(w.cget("width")) == 18]
    verifier("interrupteur allumé : le champ pour écrire le nom apparaît", len(champs) == 1)
    boutons = [w for w in tous() if "lancer l'apprentissage" in texte_de(w)]
    verifier("le bouton « Valider et lancer l'apprentissage » apparaît", bool(boutons))
    if champs:
        c = champs[0]
        droite = c.winfo_rootx() - r.winfo_rootx() + c.winfo_width()
        verifier("le champ tient dans la largeur (petit écran)", droite <= L, (droite, L))
        c.insert(0, "Friday")
        c.focus_force(); r.update(); c.event_generate("<Return>")
        r.update()
        verifier("valider : message de confirmation", res["infos"] and "Friday" in res["infos"][-1], res)
        verifier("valider : demande déposée pour Jarvis", os.path.exists(na.DEMANDE))
        # le mode enfant bloque depuis la fenêtre
        import jarvis_enfant
        ancien = jarvis_enfant.actif
        jarvis_enfant.actif = lambda: True
        os.path.exists(na.DEMANDE) and os.remove(na.DEMANDE)
        c.focus_force(); r.update(); c.event_generate("<Return>")
        r.update()
        verifier("mode enfant : refusé depuis la fenêtre", res["avert"] and "adulte" in res["avert"][-1]
                 and not os.path.exists(na.DEMANDE), res["avert"])
        jarvis_enfant.actif = ancien
    # un nom existe : la ligne « Nom actuel » ; éteindre l'interrupteur l'efface
    na._ecrire("friday", ["friday"])
    aller_systeme()
    verifier("nom existant : « Nom actuel » affiché", any("Nom actuel : friday" in texte_de(w) for w in tous()))
    etiquettes = [w for w in tous() if isinstance(w, tkinter.Label) and "Personnaliser le mot d'appel" in texte_de(w)]
    inter = [w for w in etiquettes[0].master.winfo_children() if isinstance(w, tkinter.Canvas)] if etiquettes else []
    if inter:
        inter[0].event_generate("<Button-1>")
        r.update()
        time.sleep(0.4)
        r.update()
    verifier("interrupteur éteint : le nom est effacé (Jarvis reste)", na.nom() == "")
    verifier("interrupteur éteint : le champ disparaît",
             not [w for w in tous() if isinstance(w, tkinter.Entry) and int(w.cget("width")) == 18])
print("\n%d réussis, %d ratés." % (len(BONS), len(RATES)))
sys.stdout.flush()
os._exit(0 if not RATES else 1)
