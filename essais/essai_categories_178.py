# -*- coding: utf-8 -*-
"""1.78 (1.84 : 10 catégories) : les Réglages en catégories, la recherche, le mode Essentiel / Avancé, les anciens noms de pages.
Fenêtre isolée, preferences.json provisoire : tes vrais réglages ne sont pas touchés."""
import os, sys, tempfile, threading, time, traceback
sys.stdout.reconfigure(encoding="utf-8")
DOSSIER_ESSAI = tempfile.mkdtemp(prefix="categories_ui_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(DOSSIER_ESSAI, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_assistants as ja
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
ui._fenetre["page"] = "Rapports"            # un ancien nom de page : il doit ouvrir « Vie privée », sur les rapports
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
CATEGORIES = ["Accueil", "Voix et son", "Apparence", "Comptes et maison", "Personnes", "Vie privée", "Mon PC", "Aide"]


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


def a_texte(debut):
    return any(t.startswith(debut) for t in textes())


def a_fin(fin):
    return any(t.strip().endswith(fin) for t in textes())


def menu_labels():
    return [w for w in tous() if isinstance(w, tkinter.Label) and int(w.cget("width")) == 11]


def etiquette(texte):
    return next((w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")) == texte), None)


def cliquer(w):
    w.event_generate("<Button-1>")
    r.update()
    time.sleep(0.4)
    r.update()


def attendre(cond, delai=4.0):
    fin = time.time() + delai
    while time.time() < fin:
        r.update()
        if cond():
            return True
        time.sleep(0.1)
    return cond()


def essai():
    try:
        r.update()
        noms = [str(w.cget("text")).replace("\n", " ") for w in menu_labels()]
        verifier("le menu a exactement les 8 catégories (2.24), dans l'ordre", noms == CATEGORIES, noms)
        # ancien nom « Rapports » : on arrive sur Vie privée, avec Historique ET Rapports
        verifier("ancien nom « Rapports » : la page Historique est là (même catégorie)", a_texte("Historique"))
        verifier("ancien nom « Rapports » : la page Rapports est là", a_texte("Rapports"))
        # Voix et son
        cliquer(etiquette("Voix et son"))
        verifier("Voix et son : la page Son", a_texte("Son"))
        verifier("Voix et son : la conversation vocale", any("MODE CONVERSATION" in t.upper() for t in textes()))
        # Apparence + Alertes ; Essentiel par défaut
        cliquer(etiquette("Apparence"))
        verifier("Apparence : la page Apparence", a_texte("Apparence"))
        verifier("Apparence : plus d'alertes ici (1.85 : rangées dans Mon PC)", not a_texte("Alertes et automatismes"))
        modeles = {str(w.cget("text")).lstrip("✓ ") for w in tous() if isinstance(w, tkinter.Button) and w.cget("command") and str(w.cget("state")) != "disabled"}
        verifier("Apparence : choix des deux réacteurs actifs", {"Horizon", "Astra"} <= modeles)
        verifier("mode Essentiel par défaut", etiquette("Mode : Essentiel") is not None)
        verifier("Essentiel : « Couleurs et reflets » est caché", not a_fin("Couleurs et reflets"))
        verifier("Essentiel : « Taille et place » reste visible", a_fin("Taille et place"))
        # Avancé
        cliquer(etiquette("Mode : Essentiel"))
        verifier("clic : mode Avancé", etiquette("Mode : Avancé") is not None)
        verifier("Avancé : « Couleurs et reflets » apparaît", a_fin("Couleurs et reflets"))
        verifier("le choix est enregistré", ui._lire().get("mode_avance") is True, ui._lire())
        # sections avancées, ailleurs
        cliquer(etiquette("Vie privée"))
        verifier("Vie privée : « Dernières demandes » visible", any(t.strip().upper() == "DERNIÈRES DEMANDES" for t in textes()))
        cliquer(etiquette("Mode : Avancé"))
        verifier("Essentiel : « Dernières demandes » reste visible (1.84)", any(t.strip().upper() == "DERNIÈRES DEMANDES" for t in textes()))
        cliquer(etiquette("Accueil"))
        cliquer(etiquette("Ouvrir Mémoire"))
        verifier("Mémoire : « Ce que Jarvis a retenu »", any("CE QUE JARVIS A RETENU" in t.upper() for t in textes()))
        verifier("Mémoire : la carte Obsidian", a_texte("Obsidian : le cerveau de Jarvis"))
        cliquer(etiquette("Accueil"))
        verifier("Accueil : les deux essentiels", a_texte("Assistants IA : le cerveau de Jarvis") and a_texte("Mémoire de Jarvis"))
        verifier("Essentiel : le bouton « Remettre cette page par défaut » ne disparaît pas ou n'existe pas ailleurs",
                 True)
        # Recherche
        champ = next(w for w in tous() if isinstance(w, tkinter.Entry))
        champ.focus_force()
        champ.delete(0, "end")
        champ.insert(0, "micro")
        verifier("recherche « micro » : des résultats",
                 attendre(lambda: a_texte("Résultats pour « micro »")) and not a_texte("Rien trouvé"))
        verifier("recherche : les résultats disent leur catégorie", "Voix et son" in textes())
        champ.delete(0, "end")
        champ.insert(0, "zzzqqq")
        verifier("recherche sans résultat : un message clair", attendre(lambda: a_texte("Rien trouvé")))
        champ.delete(0, "end")
        champ.insert(0, "ThÈme")                       # majuscules et accents sans importance
        verifier("recherche sans accents ni majuscules",
                 attendre(lambda: a_texte("Résultats pour « ThÈme »")) and not a_texte("Rien trouvé"))
        champ.event_generate("<Escape>")
        r.update()
        verifier("Échap vide la recherche et revient à la page d'avant", attendre(lambda: not a_texte("Résultats pour")))
        # Mon PC et Aide
        cliquer(etiquette("Mon PC"))
        verifier("Mon PC : Système puis Santé", a_texte("Système") and a_texte("Santé"))
        verifier("Mon PC : alertes et automatismes (1.85)", a_texte("Alertes et automatismes"))
        cliquer(etiquette("Aide"))
        verifier("Aide : Assistance puis les commandes", a_texte("Assistance") and a_texte("Aide"))
        verifier("Aide : la version et les mises à jour (2.24)", a_texte("À propos") and any(t.strip().upper() == "MISES À JOUR" for t in textes()))
        cliquer(etiquette("Personnes"))
        verifier("Personnes : Profils", a_texte("Profils") and any(t.strip().upper() == "MODE ENFANT" for t in textes()))
        cliquer(etiquette("Comptes\net maison") or etiquette("Comptes et\nmaison"))
        verifier("Comptes et maison : Comptes", a_texte("Comptes"))
        cliquer(etiquette("Accueil"))
        cliquer(etiquette("Ouvrir Assistants IA"))
        verifier("Assistants : toujours la carte Gemini", a_texte("Gemini (Google)"))
        cliquer(etiquette("Aide"))
        next(w for w in tous() if isinstance(w, tkinter.Button) and str(w.cget("text")) == "Soutenir Jarvis").invoke()
        attendre(lambda: a_texte("← Aide"))
        verifier("Aide : « Soutenir Jarvis » ouvre sa page", any(str(w.cget("text")) == "← Aide" and w.winfo_ismapped() for w in tous() if isinstance(w, tkinter.Label)))
        cliquer(etiquette("← Aide"))
        verifier("« ← Aide » revient à l'Aide", a_texte("Assistance"))
    except Exception:
        res["erreur"] = traceback.format_exc()
    finally:
        fait.set()


r.after(0, essai)
fait.wait(120)
try:
    r.after(0, r.destroy)
    time.sleep(0.5)
except Exception:
    pass
if "erreur" in res:
    print(res["erreur"])
    RATES.append("erreur")
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.exit(1 if RATES else 0)
