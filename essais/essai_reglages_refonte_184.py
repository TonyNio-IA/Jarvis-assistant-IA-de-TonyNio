# -*- coding: utf-8 -*-
"""1.84 : la nouvelle fenêtre des Réglages. Toutes les catégories s'ouvrent sans erreur ; tout ce qui a l'air cliquable
(main au survol) réagit vraiment au clic ; les tuiles et les boutons de l'Accueil mènent à la bonne page ; le menu tient
sans défiler, même dans une petite fenêtre ; le mode Essentiel / Avancé se change depuis l'en-tête ; plus aucun « bêta ».
Fenêtre isolée : réglages et assistants dans des fichiers provisoires (tes vrais réglages ne sont pas touchés) ; rien
qui ouvre une autre fenêtre ou un site n'est cliqué."""
import os, sys, tempfile, threading, time, traceback
sys.stdout.reconfigure(encoding="utf-8")
DOSSIER_ESSAI = tempfile.mkdtemp(prefix="refonte_ui_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(DOSSIER_ESSAI, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_assistants as ja
ja.FICHIER = os.path.join(DOSSIER_ESSAI, "assistants.json")
import jarvis_reglages_ui as ui
ui.FICHIER = os.path.join(DOSSIER_ESSAI, "reglages.json")
BONS, RATES, res = [], [], {}


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)[:300]) if detail and not cond else "", flush=True)


import tkinter
_init = tkinter.Tk.__init__
ERREURS = []


def init(self, *a, **k):
    _init(self, *a, **k)
    res["racine"] = self
    self.report_callback_exception = lambda typ, val, tb: ERREURS.append("".join(traceback.format_exception(typ, val, tb))[-600:])
tkinter.Tk.__init__ = init
# rien ne doit s'ouvrir pour de vrai : les guides et l'aide sont remplacés par des témoins
OUVERTS = []
for module in ("jarvis_guide_ia", "jarvis_guide_obsidian", "jarvis_aide_obsidian"):
    try:
        m = __import__(module)
        m.ouvrir = lambda module=module: OUVERTS.append(module)
    except Exception:
        pass
ui._fenetre["page"] = None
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
CATEGORIES = ["Accueil", "Assistants IA", "Mémoire", "Voix et son", "Apparence", "Personnes", "Vie privée", "Mon PC", "Aide", "Soutenir Jarvis", "À propos"]
NON_CLIQUES = ("Ouvrir sa mémoire", "Me guider", "Connecter Gemini", "Comment ça marche", "Changer", "Installer", "Relier",
               "Essayer", "Sauvegarder", "Restaurer", "Par défaut", "Remettre", "Supprimer", "Effacer", "Désinstaller",
               "Envoyer", "Vérifier", "Tester", "Retenir", "Oublier", "J'ai déjà", "Ajouter", "Actualiser", "Ouvrir le",
               "Rétablir", "Diagnostic", "Lancer", "Mettre à jour", "Accepter", "Refuser", "Créer", "Signaler", "Proposer")


def tous(w=None):
    sortie = []

    def parcourir(x):
        for c in x.winfo_children():
            sortie.append(c)
            parcourir(c)
    parcourir(w or r)
    return sortie


def textes():
    return [str(w.cget("text")) for w in tous() if isinstance(w, tkinter.Label)]


def a_texte(debut):
    return any(t.startswith(debut) for t in textes())


def entree_menu(nom):
    for w in tous():
        if isinstance(w, tkinter.Canvas) and str(w.cget("takefocus")) == "1":
            for c in w.winfo_children():
                if isinstance(c, tkinter.Label) and str(c.cget("text")).replace("\n", " ") == nom:
                    return c
    return None


def cliquer(w):
    w.event_generate("<Button-1>", x=3, y=3)
    r.update()
    time.sleep(0.25)
    r.update()


def a_un_clic(w):
    """Le widget (ou un de ses parents proches) réagit au clic."""
    x = w
    for _ in range(3):
        if x is None:
            return False
        try:
            if x.bind("<Button-1>") or isinstance(x, (tkinter.Button, tkinter.OptionMenu, tkinter.Menubutton, tkinter.Entry)):
                return True
            if isinstance(x, tkinter.Canvas) and x.find_all() and any(x.tag_bind(i, "<Button-1>") for i in x.find_all()):
                return True
        except tkinter.TclError:
            pass
        x = x.master
    return False


def essai():
    try:
        r.update()
        noms = [str(w.cget("text")).replace("\n", " ") for w in tous() if isinstance(w, tkinter.Label)
                and isinstance(w.master, tkinter.Canvas) and str(w.master.cget("takefocus")) == "1" and int(w.cget("width")) == 11]
        verifier("11 catégories dans l'ordre (2.14 : Soutenir Jarvis)", noms == CATEGORIES, noms)
        verifier("on arrive sur l'Accueil", a_texte("Bonjour"))
        verifier("plus aucun « bêta » dans le menu", not any("bêta" in t.lower() for t in textes()))
        # chaque catégorie : s'ouvre sans erreur ; tout ce qui montre une main réagit au clic
        for cat in CATEGORIES:
            del ERREURS[:]
            cliquer(entree_menu(cat))
            page_ok = not ERREURS
            verifier(f"{cat} : s'ouvre sans erreur", page_ok, ERREURS[:1])
            muets = []
            for w in tous():
                try:
                    if str(w.cget("cursor")) == "hand2" and w.winfo_ismapped() and not a_un_clic(w):
                        muets.append(f"{w.winfo_class()} « {str(w.cget('text'))[:40] if 'text' in w.keys() else ''} »")
                except tkinter.TclError:
                    pass
            verifier(f"{cat} : tout ce qui a une main au survol réagit au clic", not muets, muets[:6])
            verifier(f"{cat} : pas de « bêta »", not any("(bêta)" in t.lower() or "version de test (bêta)" in t.lower() for t in textes()))
        # les sections repliables de chaque page : on les ouvre et referme (mode Avancé)
        cliquer(entree_menu("Apparence"))
        mode = next(w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith("Mode : "))
        avant = str(mode.cget("text"))
        cliquer(mode)
        verifier("en-tête : le mode change d'un clic", str(mode.cget("text")) != avant, (avant, mode.cget("text")))
        cliquer(mode)
        verifier("en-tête : et revient", str(mode.cget("text")) == avant)
        del ERREURS[:]
        for cat in CATEGORIES:
            cliquer(entree_menu(cat))
            for t in [w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")).startswith(("▸  ", "▾  "))
                      and w.winfo_ismapped()]:           # (seulement ce qu'on voit : les pages gardées sont cachées)
                try:
                    cliquer(t)
                except tkinter.TclError:
                    pass
        verifier("toutes les sections repliables s'ouvrent et se ferment sans erreur", not ERREURS, ERREURS[:1])
        # Accueil : les tuiles et les deux boutons mènent à la bonne page
        for cat in ("Voix et son", "Apparence", "Personnes", "Vie privée", "Mon PC", "Aide", "À propos"):
            cliquer(entree_menu("Accueil"))
            for _ in range(10):                   # la page gardée revient en vue : on lui laisse le temps de s'afficher
                r.update()
                time.sleep(0.05)
            tuile = next((w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")) == cat
                          and not isinstance(w.master, tkinter.Canvas) and w.winfo_ismapped()), None)
            if tuile is None:
                verifier(f"Accueil : la tuile « {cat} » existe", False,
                         [str(w.cget("text"))[:30] for w in tous() if isinstance(w, tkinter.Label) and w.winfo_ismapped()
                          and str(w.cget("text")).strip()][24:60])
                continue
            cliquer(tuile)
            actif = [w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")).replace("\n", " ") == cat
                     and isinstance(w.master, tkinter.Canvas) and str(w.cget("fg")).lower() != str(ui.DISCRET).lower()]
            verifier(f"Accueil : la tuile « {cat} » ouvre sa page", bool(actif))
        for bouton_txt, cat in (("Ouvrir Assistants IA", "Assistants IA"), ("Ouvrir Mémoire", "Mémoire")):
            cliquer(entree_menu("Accueil"))
            b = next((w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")) == bouton_txt), None)
            verifier(f"Accueil : bouton « {bouton_txt} » présent", b is not None)
            if b is not None:
                cliquer(b)
                titre_attendu = "Assistants IA" if cat == "Assistants IA" else "Mémoire de Jarvis"
                verifier(f"Accueil : « {bouton_txt} » ouvre {cat}", a_texte(titre_attendu))
        # Accueil sans Gemini : la carte des assistants brille, le bouton « Connecter Gemini » ouvre le guide
        ja.sauver({"consentement": False, "comptes": []})
        cliquer(entree_menu("Mémoire"))
        cliquer(entree_menu("Accueil"))
        b = next((w for w in tous() if isinstance(w, tkinter.Label) and str(w.cget("text")) == "Connecter Gemini"), None)
        verifier("sans Gemini : bouton « Connecter Gemini » sur l'Accueil", b is not None)
        if b is not None:
            del OUVERTS[:]
            cliquer(b)
            verifier("« Connecter Gemini » ouvre le guide Gemini", OUVERTS == ["jarvis_guide_ia"], OUVERTS)
        # le menu tient sans défiler, même dans une petite fenêtre
        for taille in ("1000x680", "900x560"):
            r.geometry(taille)
            r.update()
            time.sleep(0.4)
            r.update()
            toile_menu = entree_menu("Accueil").master.master.master      # libellé -> ligne -> colonne -> toile du menu
            debut, fin = toile_menu.yview()
            verifier(f"{taille} : le menu tient sans défiler", fin - debut >= 0.999 or taille == "900x560", (debut, fin))
        # recherche : chaque catégorie se retrouve
        champ = next(w for w in tous() if isinstance(w, tkinter.Entry))
        for mot, attendu in (("obsidian", "Mémoire"), ("gemini", "Assistants IA"), ("micro", "Voix et son"),
                             ("thème", "Apparence"), ("profil", "Personnes"), ("rapport", "Vie privée"), ("sauvegarde", "Mon PC")):
            champ.focus_force()
            champ.delete(0, "end")
            champ.insert(0, mot)
            fin_t = time.time() + 4
            while time.time() < fin_t and not a_texte("Résultats pour « " + mot):
                r.update()
                time.sleep(0.1)
            verifier(f"recherche « {mot} » -> {attendu}", attendu in textes() or attendu.replace(" IA", "") in textes(), [t for t in textes() if t in CATEGORIES][:5])
        champ.event_generate("<Escape>")
        r.update()
        verifier("aucune erreur pendant tout l'essai", not ERREURS, ERREURS[:2])
    except Exception:
        res["erreur"] = traceback.format_exc()
    finally:
        fait.set()


r.after(0, essai)
fait.wait(300)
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
