# -*- coding: utf-8 -*-
"""
JARVIS - fenêtres des rapports : l'accord (au premier lancement), « Signaler un problème »,
« Proposer une amélioration » et le questionnaire (au bout d'une semaine). Même style que les réglages.
Chaque fenêtre s'ouvre dans son propre fil, comme la fenêtre de réglages.
"""

import jarvis_tk_sur  # noqa: F401  (images et variables Tk : jamais liberees depuis un autre fil)
import threading
import webbrowser

import jarvis_config
import os
import jarvis_rapports

FOND, PANNEAU, PANNEAU2 = "#05090e", "#0b121b", "#111b27"
TEXTE, DISCRET = "#d7e3f4", "#7d8ca3"
BORD = "#1b2838"
_ORIGINE = {"FOND": FOND, "PANNEAU": PANNEAU, "PANNEAU2": PANNEAU2, "TEXTE": TEXTE, "DISCRET": DISCRET}
_GRAPHITE = {"FOND": "#0b0f14", "PANNEAU": "#121821", "PANNEAU2": "#18212c", "TEXTE": "#e6edf5", "DISCRET": "#9aa8b8"}


def _poser_theme():
    """Thème Graphite choisi : ces fenêtres prennent ses couleurs ; sinon, leurs couleurs d'origine."""
    try:
        import jarvis_reglages_ui
        graphite = jarvis_reglages_ui._nom_theme() == "graphite"
    except Exception:
        graphite = False
    globals().update(_GRAPHITE if graphite else _ORIGINE)
POLICE = ("Segoe UI", 10)
PAGE_INFO = "https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/blob/main/docs/confidentialite.md"

EXPLICATION = ("Jarvis est fait par une seule personne, sur son temps libre. Pour savoir ce qui marche mal chez vous et "
               "l'améliorer pour tout le monde, Jarvis peut lui envoyer un rapport toutes les heures, quand il y a du nouveau. "
               "Relier votre pseudo Discord au PC demande un accord séparé dans Aide.")
DETAIL = ("Rapport technique : les phrases mal comprises, les erreurs, les fonctions utilisées, les temps de réponse, "
          "les faux réveils, les demandes refaites ou annulées, les demandes confiées à une IA, la qualité du micro (son capté ou non, nombre de fois où « Jarvis » a été reconnu : des compteurs, jamais vos paroles), "
          "le matériel du PC, les réglages jamais faits, les assistants de secours branchés (le nom du service seulement), les appareils associés (sans leur nom), le type des appareils "
          "que Jarvis ne sait pas encore piloter et les ateliers des enfants arrêtés (nom de l'atelier et étape "
          "seulement). Depuis la 1.85 : le réacteur affiché, les appareils de son choisis, si Obsidian est installé et relié "
          "(jamais vos notes), les noms des réglages changés (jamais leur valeur) et l'état des mises à jour (versions, échecs, "
          "place sur le disque).\n\n"
          "Quelles conversations partent dans le rapport technique : UNIQUEMENT la phrase et la réponse des demandes confiées à une IA (Claude, Gemini ou un autre assistant de secours, l'IA installée sur ce PC) ou qui ont fini en erreur, nettoyées. Toutes les autres conversations restent sur ce PC. Jamais en profil enfant ni en mode invité, jamais le contenu d'un mail ou de l'agenda.\n\n"
          "Rapport complet : la même chose, plus toutes vos conversations avec Jarvis (depuis la 1.76, c'est le niveau de départ, sauf pour ceux qui ont choisi « Rien »), avec, depuis la 1.85, la partie de Jarvis qui a répondu, le temps de réponse, "
          "le mode en cours, si la demande a été redite ou contestée juste après, et les 50 dernières lignes du journal, nettoyées. "
          "Le rapport complet ajoute une chronologie de 3 000 événements techniques au maximum "
          "(horaires, délais, incidents, pertes audio et relances). "
          "Il précise aussi la charge du PC et de Jarvis, les températures déjà disponibles, les étapes de traitement, "
          "les changements de mode, les contrôles d’actions et les erreurs d’association. En cas de blocage, "
          "il peut indiquer les modules et lignes de code actifs, sans le contenu des tâches. "
          "Le contenu de vos mails et de votre "
          "agenda n'y figure jamais : une réponse qui les lit est remplacée par une mention neutre.\n\n"
          "Avant l'envoi, les textes sont nettoyés : prénoms des profils, ville, adresses mail, numéros de téléphone et "
          "codes sont remplacés. Depuis la 2.20, le rapport complet (et lui seul) peut joindre un court extrait audio, de 10 secondes au plus (20 secondes uniquement si vous confirmez le rapport complet avec cette nouvelle durée à partir de la 2.24), des demandes ratées : celles que Jarvis n'a pas comprises, qu'il a mal exécutées, ou que vous avez dû répéter ou corriger. Ces extraits servent uniquement à améliorer la compréhension de la voix : le créateur les écoute lui-même. Jamais plus de 50 extraits par PC et par jour, jamais pour un profil enfant ni en mode invité, jamais quand le micro est coupé, et rien en dehors d'une demande faite à Jarvis. Un extrait non retenu est effacé au bout de 7 jours ; un extrait retenu est gardé pour vérifier les versions suivantes, jusqu'à votre demande d'effacement. En attendant l'envoi, un extrait reste sur votre PC 48 heures au plus, et « Effacer mes enregistrements » l'efface aussi. Sont concernées les demandes ouvertes par le nom « Jarvis » et, depuis la 2.22, les phrases dites à la suite dans la même conversation, sans redire « Jarvis » : la voix d'une autre personne proche du micro peut donc s'y trouver. Une phrase dite juste après un sujet confidentiel n'est jamais gardée, et une demande qui touche à un sujet confidentiel (mot de passe, code, message, note, numéro…) n'est jamais gardée. Avec le rapport technique ou « Rien », aucune voix n'est envoyée. Les rapports sont gardés 12 mois, puis effacés.\n\n"
          "Sur accord séparé, un adulte peut relier ce numéro de PC à son pseudo et identifiant Discord. "
          "Le rapport transporte une référence et une empreinte temporaire. Déliez avant de couper les rapports.\n\n"
          "Depuis la 2.24, chaque envoi porte deux numéros sans aucun nom : celui de ce PC et celui du compte Windows en cours. "
          "Sur un PC partagé, chaque compte a ainsi ses propres rapports et ses propres choix.\n\n"
          "Dans tous les cas, un compteur (un numéro propre à ce PC, la version de Jarvis et de Windows, et le "
          "type de matériel : processeur, mémoire, carte graphique, portable ou fixe, et depuis la 1.76 deux indicateurs sans texte : le nombre de plantages et si un micro est branché, oui ou non, et depuis la 2.08 où en est l'installation de l'écoute Parakeet, en quelques mots comme « prête » ou « téléchargement 320/640 Mo ») sert à "
          "compter les utilisateurs ; il se coupe dans les réglages.\n\n"
          "Jarvis peut aussi recevoir des annonces ou des réponses du créateur (Réglages, rubrique « Aide »). "
          "Il ne fait que les lire : rien n'est envoyé, et l'interrupteur s'y trouve.\n\n"
          "Vous pouvez changer d'avis à tout moment (Réglages, rubrique « Vie privée »), et y effacer vos données. "
          "Contact : " + jarvis_rapports.CONTACT)

_ouvertes = set()


def _accent():
    try:
        import jarvis_theme_fenetre
        return jarvis_theme_fenetre.couleurs()["ACCENT"]
    except Exception:
        return "#ff8c42"


def _lancer(nom, construire):
    """Ouvre la fenêtre « nom » dans son propre fil (une seule à la fois de chaque sorte)."""
    if nom in _ouvertes:
        return
    _ouvertes.add(nom)

    def fil():
        try:
            construire()
        except Exception as erreur:
            print("Fenêtre", nom, ":", erreur)
        finally:
            _ouvertes.discard(nom)
    threading.Thread(target=fil, daemon=True).start()


_CLASSE_CORPS = {}


def _classe_corps():
    """Le « corps » d'une fenêtre : un cadre qui défile quand la fenêtre est plus petite que son contenu."""
    if "c" in _CLASSE_CORPS:
        return _CLASSE_CORPS["c"]
    import re
    import tkinter as tk

    class Corps(tk.Frame):
        """Se comporte comme la fenêtre pour ceux qui l'utilisent (destroy, geometry, protocol...), mais les widgets
        qu'on y place sont dans une zone qui défile : sur un petit écran, on atteint toujours les boutons du bas."""

        def __getattr__(self, nom):
            if nom.startswith("_") or "_racine" not in self.__dict__:
                raise AttributeError(nom)
            return getattr(self.__dict__["_racine"], nom)

        def destroy(self):
            d = self.__dict__
            if d.get("_ferme"):                      # la fenêtre se détruit déjà : on ne fait que libérer ce cadre
                try:
                    tk.Frame.destroy(self)
                except Exception:
                    pass
                return
            d["_ferme"] = True
            d["_racine"].destroy()

        def geometry(self, spec=None):
            racine = self.__dict__["_racine"]
            if spec is None:
                return racine.geometry()
            m = re.match(r"(\d+)x(\d+)", str(spec))
            if m:                                          # jamais plus grande que l'écran
                spec = "%dx%d" % (min(int(m.group(1)), int(racine.winfo_screenwidth() * 0.95)),
                                  min(int(m.group(2)), int(racine.winfo_screenheight() * 0.90)))
            return racine.geometry(spec)

    _CLASSE_CORPS["c"] = Corps
    return Corps


def _fenetre(titre, largeur, hauteur):
    import tkinter as tk
    _poser_theme()
    r = tk.Tk()
    r.title(titre)
    import jarvis_theme_fenetre
    palette = jarvis_theme_fenetre.appliquer(r)
    global BORD
    BORD = palette["BORD"]
    globals().update({cle: palette[cle] for cle in _ORIGINE})
    jarvis_theme_fenetre.bandeau(r, palette, "J A R V I S    /    "+titre[:28].upper())
    r.configure(bg=FOND)
    sc = max(1.0, r.winfo_fpixels("1i") / 96.0)
    # jamais plus grande que l'écran (petit portable, échelle Windows de 125 ou 150 %), et bien placée dessus
    ecran_l, ecran_h = r.winfo_screenwidth(), r.winfo_screenheight()
    l = min(int(largeur * sc), int(ecran_l * 0.95))
    h = min(int(hauteur * sc), int(ecran_h * 0.90))
    r.geometry(f"{l}x{h}+{max(0, (ecran_l - l) // 2)}+{max(0, (ecran_h - h) // 3)}")
    r.minsize(min(int(420 * sc), l), min(int(300 * sc), h))
    r.attributes("-topmost", True)
    try:
        r.iconbitmap(jarvis_config.chemin("installateur", "jarvis.ico"))
    except Exception:
        pass
    try:
        import ctypes
        r.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(r.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
    except Exception:
        pass
    r.after(1500, lambda: r.attributes("-topmost", False))
    # zone qui défile (molette + fine barre) : quand tout tient, rien ne change à l'écran
    toile = tk.Canvas(r, bg=FOND, highlightthickness=0)
    barre = tk.Canvas(r, width=max(4, int(6 * sc)), bg=FOND, highlightthickness=0)
    barre.pack(side="right", fill="y", pady=4)
    toile.pack(side="left", fill="both", expand=True)
    corps = _classe_corps()(toile, bg=FOND)
    corps.__dict__["_racine"] = r
    fen = toile.create_window((0, 0), window=corps, anchor="nw")

    def position_barre(debut, fin):
        barre.delete("all")
        debut, fin = float(debut), float(fin)
        if fin - debut < 0.999:
            hh = barre.winfo_height()
            barre.create_line(int(3 * sc), debut * hh + 3, int(3 * sc), max(debut * hh + 8, fin * hh - 3),
                              width=max(3, int(4 * sc)), capstyle="round", fill=palette["ASCENS"])
    toile.configure(yscrollcommand=position_barre)

    def regler(_e=None):
        lt, ht = toile.winfo_width(), toile.winfo_height()
        besoin = corps.winfo_reqheight()
        toile.itemconfigure(fen, width=lt, height=max(ht, besoin))
        toile.configure(scrollregion=(0, 0, lt, max(ht, besoin)))
    toile.bind("<Configure>", regler)
    corps.bind("<Configure>", regler)

    def molette(e):
        if e.widget.winfo_class() == "Text":            # une zone de texte a sa propre molette
            return
        toile.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
    r.bind_all("<MouseWheel>", molette)
    detruire_racine = r.destroy

    def detruire():                                        # fermer la fenêtre directement ne doit pas se détruire deux fois
        corps.__dict__["_ferme"] = True
        detruire_racine()
    r.destroy = detruire
    r.protocol("WM_DELETE_WINDOW", corps.destroy)         # (les fenêtres peuvent le remplacer)
    return corps, sc


def _bouton(parent, texte, action, fort=False, accent="#ff8c42"):
    import tkinter as tk
    b = tk.Label(parent, text=texte, bg=accent if fort else BORD, fg="#0b0f14" if fort else TEXTE,
                 font=("Segoe UI Semibold", 11 if fort else 10), padx=18 if fort else 12, pady=9 if fort else 6,
                 cursor="hand2")
    b.bind("<Button-1>", lambda e: action())
    return b


def _titre(r, texte, accent):
    import tkinter as tk
    tk.Label(r, text="J A R V I S", bg=FOND, fg=DISCRET, font=("Segoe UI Light", 11)).pack(anchor="w", padx=24, pady=(18, 0))
    tk.Label(r, text=texte, bg=FOND, fg=TEXTE, font=("Segoe UI Semibold", 16)).pack(anchor="w", padx=24, pady=(2, 0))
    tk.Frame(r, bg=accent, height=2, width=90).pack(anchor="w", padx=24, pady=(6, 10))


# ---------- L'accord ----------

def ouvrir_accord():
    _lancer("accord", _accord)


def _accord():
    import tkinter as tk
    accent = _accent()
    r, sc = _fenetre("Jarvis - Aider à améliorer Jarvis", 600, 560)
    _titre(r, "Aider à améliorer Jarvis ?", accent)
    tk.Label(r, text=EXPLICATION, bg=FOND, fg=TEXTE, font=("Segoe UI", 11), wraplength=int(550 * sc),
             justify="left").pack(anchor="w", padx=24)
    pre_complet = bool(jarvis_rapports.valeur("complet_defaut_le"))      # 1.76 : « Complet » est le choix de départ
    if pre_complet:
        jarvis_rapports.regler("complet_vu", True)                      # la fenêtre a été montrée : « Complet » devient effectif
        tk.Label(r, text="Depuis cette mise à jour, « Rapport complet » est le choix de départ. Vous pouvez le changer ici, et à tout moment dans les réglages.", bg=FOND, fg=accent, font=("Segoe UI Semibold", 10), wraplength=int(550 * sc),
                 justify="left").pack(anchor="w", padx=24, pady=(8, 0))
    if jarvis_rapports.valeur("rappel_176_le") and jarvis_rapports.valeur("niveau") == "aucun":
        jarvis_rapports.regler("rappel_176_fait", True)                  # rappel unique : ton choix « Rien » reste valable
        pre_complet = True
        tk.Label(r, text="Votre choix actuel est « Rien » et il est respecté : rien ne change si vous fermez cette fenêtre. Mais sans aucune information de votre part, Jarvis ne pourra pas évoluer : choisissez au moins « Rapport technique », ou « Rapport complet » pour nous aider davantage.", bg=FOND, fg=accent, font=("Segoe UI Semibold", 10), wraplength=int(550 * sc), justify="left").pack(anchor="w", padx=24, pady=(8, 0))
    choix = tk.StringVar(r, value="complet" if pre_complet else "technique")
    cadre = tk.Frame(r, bg=FOND)
    cadre.pack(fill="x", padx=20, pady=(12, 4))
    for valeur, libelle, sous in (("technique", "Rapport technique (conseillé)",
                                   "Erreurs, phrases mal comprises, statistiques, et pour les demandes confiées à une IA ou en erreur : la phrase et la réponse. Pas le reste de vos conversations."),
                                  ("complet", "Rapport complet", "En plus, vos conversations et parfois la voix des demandes ratées (10 s au plus), écoutée par le créateur pour améliorer Jarvis. Vous pourrez choisir 20 s dans Réglages → Rapports.")):
        ligne = tk.Frame(cadre, bg=PANNEAU2, highlightthickness=1, highlightbackground=BORD)
        ligne.pack(fill="x", pady=3)
        tk.Radiobutton(ligne, text=libelle, variable=choix, value=valeur, bg=PANNEAU2, fg=TEXTE, selectcolor=PANNEAU,
                       activebackground=PANNEAU2, activeforeground=TEXTE, font=("Segoe UI Semibold", 10),
                       highlightthickness=0, bd=0).pack(anchor="w", padx=10, pady=(8, 0))
        # (Jarvis 2 : retour à la ligne ; avant, la description du rapport technique était coupée des deux côtés)
        tk.Label(ligne, text=sous, bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=int(500 * sc),
                 justify="left").pack(anchor="w", padx=36, pady=(0, 8))
    detail = tk.Label(r, text="", bg=FOND, fg=DISCRET, font=("Segoe UI", 9), wraplength=int(550 * sc), justify="left")
    lien = tk.Label(r, text="Ce qui est envoyé, en détail ▾", bg=FOND, fg=accent, font=("Segoe UI", 10, "underline"),
                    cursor="hand2")

    def montrer():
        if detail.cget("text"):
            detail.configure(text="")
            r.geometry(f"{int(600 * sc)}x{int(560 * sc)}")
        else:
            detail.configure(text=DETAIL)
            r.geometry(f"{int(600 * sc)}x{int(880 * sc)}")
    lien.bind("<Button-1>", lambda e: montrer())
    lien.pack(anchor="w", padx=24, pady=(8, 0))
    detail.pack(anchor="w", padx=24)
    bas = tk.Frame(r, bg=FOND)
    bas.pack(side="bottom", fill="x", padx=24, pady=20)

    def oui():
        jarvis_rapports.choisir_niveau(choix.get())
        r.destroy()

    def non():
        jarvis_rapports.choisir_niveau("aucun")        # (un seul rappel, deux semaines plus tard)
        r.destroy()
    _bouton(bas, "Oui, j'aide à améliorer Jarvis", oui, fort=True, accent=accent).pack(side="right")
    _bouton(bas, "Non merci", non).pack(side="right", padx=10)
    tk.Label(bas, text="Modifiable à tout moment\ndans les réglages.", bg=FOND, fg=DISCRET, font=("Segoe UI", 9),
             justify="left").pack(side="left")

    def fermer():                 # fermée sans répondre : on reposera la question au prochain démarrage
        r.destroy()
    r.protocol("WM_DELETE_WINDOW", fermer)
    if jarvis_rapports.valeur("niveau") == "aucun":            # le rappel unique, deux semaines après un refus
        jarvis_rapports.regler("rappel_fait", True)
        jarvis_rapports.regler("rappel_175", True)       # le rappel de la 1.75 n'est montré qu'une fois
    r.mainloop()


# ---------- Signaler un problème, proposer une amélioration ----------

def ouvrir_message(genre):
    """genre : « probleme » ou « idee »."""
    _lancer("message-" + genre, lambda: _message(genre))


def _message(genre):
    import tkinter as tk
    accent = _accent()
    probleme = genre == "probleme"
    r, sc = _fenetre("Jarvis - " + ("Signaler un problème" if probleme else "Proposer une amélioration"), 560, 470)
    _titre(r, "Signaler un problème" if probleme else "Proposer une amélioration", accent)
    tk.Label(r, text=("Décrivez ce qui ne va pas, en une ou deux phrases : ce que vous avez dit ou fait, et ce que "
                      "Jarvis a fait." if probleme else
                      "Une idée de fonction, quelque chose à changer ? Écrivez-la ici, elle sera lue."),
             bg=FOND, fg=TEXTE, font=("Segoe UI", 10), wraplength=int(510 * sc), justify="left").pack(anchor="w", padx=24)
    zone = tk.Text(r, height=7, bg=PANNEAU2, fg=TEXTE, insertbackground=TEXTE, relief="flat", font=("Segoe UI", 11),
                   wrap="word", highlightthickness=1, highlightbackground=BORD, highlightcolor=accent)
    zone.pack(fill="x", padx=24, pady=10)
    zone.focus_set()
    joindre = tk.BooleanVar(r, value=probleme)
    if probleme:
        # 15/12/2026 : le texte dit exactement ce que le journal joint contient, selon le niveau des rapports
        _niv = jarvis_rapports.niveau()
        if _niv == "complet":
            _quoi = "nettoyé, avec vos conversations : vous êtes en rapport complet)"
        elif _niv == "technique" and jarvis_rapports.valeur("accord_reponses"):
            _quoi = ("nettoyé ; de vos conversations, seules les demandes confiées à une IA ou qui ont fini "
                     "en erreur y figurent)")
        else:
            _quoi = "nettoyé, sans vos conversations)"
        tk.Checkbutton(r, text="Joindre le journal technique de Jarvis (" + _quoi,
                       variable=joindre, bg=FOND, fg=DISCRET, selectcolor=PANNEAU, activebackground=FOND,
                       activeforeground=TEXTE, font=("Segoe UI", 9), highlightthickness=0, bd=0,
                       wraplength=int(500 * sc), justify="left").pack(anchor="w", padx=20)
    etat = tk.Label(r, text="", bg=FOND, fg=DISCRET, font=("Segoe UI", 10))
    etat.pack(anchor="w", padx=24, pady=(6, 0))
    bas = tk.Frame(r, bg=FOND)
    bas.pack(side="bottom", fill="x", padx=24, pady=18)

    envoi = {"en_cours": False, "fait": False}

    def envoyer():
        if envoi["en_cours"] or envoi["fait"]:        # plusieurs clics de suite : un seul message part
            return
        texte = zone.get("1.0", "end").strip()
        if len(texte) < 3:
            etat.configure(text="Écrivez quelques mots avant d'envoyer.", fg=accent)
            return
        envoi["en_cours"] = True
        etat.configure(text="Envoi en cours…", fg=DISCRET)
        r.update()

        def fil():
            ok = jarvis_rapports.envoyer_message(genre, texte, joindre_journal=joindre.get())
            try:
                r.after(0, lambda: fin(ok))
            except Exception:
                pass
        threading.Thread(target=fil, daemon=True).start()

    def fin(ok):
        envoi["en_cours"] = False
        envoi["fait"] = bool(ok)
        if ok:
            etat.configure(text="Merci ! C'est bien parti.", fg=accent)
            r.after(1800, r.destroy)
        else:
            etat.configure(text="L'envoi n'a pas marché (Internet ?). Réessayez plus tard.", fg="#ff6b6b")
    _bouton(bas, "Envoyer", envoyer, fort=True, accent=accent).pack(side="right")
    _bouton(bas, "Annuler", r.destroy).pack(side="right", padx=10)
    r.mainloop()


# ---------- Le questionnaire (une seule fois, au bout de 30 échanges terminés) ----------

# 1.85 (TonyNio, 01/12/2026) : des questions simples, et une invitation à développer, avec un exemple sous chaque question :
# les réponses d'un mot (« ? », « trop de chose ») ne disaient pas ce que la personne attendait.
QUESTIONS = (("aime", "Qu'est-ce que vous aimez dans Jarvis ?",
              "Par exemple : ce que vous lui demandez le plus souvent, et pourquoi ça vous rend service."),
             ("gene", "Qu'est-ce qui ne marche pas bien ?",
              "Racontez une fois où ça n'a pas marché : ce que vous avez dit, ce que Jarvis a fait, et ce que vous attendiez."),
             ("manque", "Qu'aimeriez-vous que Jarvis sache faire ?",
              "Décrivez une situation de tous les jours, par exemple : « Le matin, j'aimerais qu'il… »."))
MOTS_MINIMUM_REPONSE = 4          # en dessous, Jarvis invite une fois à en dire un peu plus


def ouvrir_questionnaire():
    _lancer("questionnaire", _questionnaire)


def reponses_trop_courtes(reponses):
    """Les questions dont la réponse, écrite, tient en moins de 4 mots (« ? », « trop de chose »)."""
    return [c for c, texte in reponses.items() if texte and len(texte.split()) < MOTS_MINIMUM_REPONSE]


def _questionnaire():
    import tkinter as tk
    accent = _accent()
    r, sc = _fenetre("Jarvis - Trois petites questions", 600, 700)
    # les boutons d'abord, en bas : sur un petit écran ils restent toujours visibles
    bas = tk.Frame(r, bg=FOND)
    bas.pack(side="bottom", fill="x", padx=24, pady=16)
    etat = tk.Label(r, text="", bg=FOND, fg=DISCRET, font=("Segoe UI", 10), wraplength=int(550 * sc), justify="left")
    etat.pack(side="bottom", anchor="w", padx=24)
    _titre(r, "Trois petites questions", accent)
    tk.Label(r, text="Vos réponses décident des prochaines améliorations de Jarvis. Écrivez avec vos mots, en quelques "
                     "phrases : plus c'est précis, mieux on comprend ce que vous attendez. Aucune réponse n'est obligatoire.",
             bg=FOND, fg=TEXTE, font=("Segoe UI", 10), wraplength=int(550 * sc), justify="left").pack(anchor="w", padx=24)
    zones = {}
    for cle, question, exemple in QUESTIONS:
        tk.Label(r, text=question, bg=FOND, fg=accent, font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=24, pady=(12, 0))
        tk.Label(r, text=exemple, bg=FOND, fg=DISCRET, font=("Segoe UI", 9), wraplength=int(550 * sc),
                 justify="left").pack(anchor="w", padx=24, pady=(0, 3))
        z = tk.Text(r, height=3, bg=PANNEAU2, fg=TEXTE, insertbackground=TEXTE, relief="flat", font=("Segoe UI", 10),
                    wrap="word", highlightthickness=1, highlightbackground=BORD, highlightcolor=accent)
        z.pack(fill="x", padx=24)
        zones[cle] = z
    # 1.85 (TonyNio) : sous la dernière case, en rose (quel que soit le thème), le rappel de développer les réponses
    tk.Label(r, text="Merci de développer un peu vos réponses : en quelques mots seulement, on ne comprend pas bien "
                     "ce que vous attendez.", bg=FOND, fg="#ff4f9a", font=("Segoe UI Semibold", 10),
             wraplength=int(550 * sc), justify="left").pack(anchor="w", padx=24, pady=(8, 0))
    deja_invite = {"oui": False}
    try:                         # petit écran (ou grande échelle Windows) : des cases un peu plus basses, tout reste visible
        r.update_idletasks()
        if r.winfo_reqheight() > r.winfo_height():
            for z in zones.values():
                z.configure(height=2)
    except Exception:
        pass

    def envoyer():
        reponses = {c: z.get("1.0", "end").strip() for c, z in zones.items()}
        if not any(reponses.values()):
            etat.configure(text="Répondez au moins à une question, ou cliquez sur « Non merci ».", fg=accent)
            return
        courtes = reponses_trop_courtes(reponses)
        if courtes and not deja_invite["oui"]:          # une seule fois : on peut toujours envoyer tel quel
            deja_invite["oui"] = True
            zones[courtes[0]].focus_set()
            etat.configure(text="Pouvez-vous en dire un peu plus ? Quelques mots de plus nous aident beaucoup à comprendre. "
                                "Cliquez de nouveau sur « Envoyer » pour envoyer tel quel.", fg=accent)
            return
        etat.configure(text="Envoi en cours…")

        def fil():
            ok = jarvis_rapports.envoyer_message("questionnaire", reponses)
            try:
                r.after(0, lambda: (etat.configure(text="Merci beaucoup !", fg=accent), r.after(1500, r.destroy))
                        if ok else etat.configure(text="L'envoi n'a pas marché. Réessayez plus tard.", fg="#ff6b6b"))
            except Exception:
                pass
        threading.Thread(target=fil, daemon=True).start()

    def jamais():
        jarvis_rapports.regler("questionnaire", "refusé")
        r.destroy()

    def plus_tard():               # reproposé au prochain démarrage de Jarvis
        r.destroy()
    _bouton(bas, "Envoyer", envoyer, fort=True, accent=accent).pack(side="right")
    _bouton(bas, "Plus tard", plus_tard).pack(side="right", padx=10)
    _bouton(bas, "Non merci", jamais).pack(side="left")
    r.protocol("WM_DELETE_WINDOW", plus_tard)
    r.mainloop()


def commande(t):
    """« signale un problème », « j'ai un problème à signaler », « propose une amélioration », « j'ai une idée
    pour Jarvis » : la fenêtre s'ouvre (rien ne part avant que la personne appuie sur Envoyer)."""
    import re
    if re.search(r"\b(?:signale[rz]?|signaler|rapporte[rz]?)\b.{0,20}\b(?:probl[eè]me|bug|souci)\b"
                 r"|\bprobl[eè]me [àa] signaler\b|\bsignaler un bug\b", t):
        ouvrir_message("probleme")
        return "J'ouvre la fenêtre pour signaler un problème. Décris-le en une ou deux phrases."
    if re.search(r"\b(?:propose[rz]?|proposer|sugg[eè]re[rz]?)\b.{0,20}\b(?:am[ée]lioration|id[ée]e|fonction)\b"
                 r"|\bj'ai une id[ée]e pour (?:toi|jarvis|t'am[ée]liorer)\b", t):
        ouvrir_message("idee")
        return "J'ouvre la fenêtre pour proposer une amélioration. Écris ton idée, elle sera lue."
    return None


def ouvrir_page_info():
    webbrowser.open(PAGE_INFO)


# ---------- 2.20 : les conditions, relisibles à tout moment, et montrées une fois après la mise à jour ----------
# Deux repères distincts pour préserver les droits des personnes déjà équipées.
# Voir la nouvelle durée ou fermer la fenêtre ne vaut jamais confirmation.
VERSION_CONDITIONS = "2.22"
VERSION_CONDITIONS_LONGUES = "2.24"
NOUVEAU_CONDITIONS = ("Le créateur peut écouter un extrait des demandes ratées pour améliorer la compréhension de Jarvis, "
                      "y compris si vous enchaînez sans redire « Jarvis ». Avec le rapport complet, la limite reste de 10 secondes "
                      "sauf si vous confirmez ici 20 secondes. Avec « Technique » ou « Rien », aucune voix n’est envoyée.")
LIEN_CONDITIONS = "Lire les conditions d'utilisation et la façon dont tes données sont traitées"


def ouvrir_conditions():
    _lancer("conditions", _conditions)


def _conditions():
    import tkinter as tk
    accent = _accent()
    r, sc = _fenetre("Jarvis - Conditions d'utilisation et données", 640, 720)
    _titre(r, "Conditions d'utilisation et traitement de tes données", accent)
    tk.Label(r, text=EXPLICATION + "\n\n" + DETAIL, bg=FOND, fg=TEXTE, font=("Segoe UI", 10), wraplength=int(590 * sc),
             justify="left").pack(anchor="w", padx=24)
    bas = tk.Frame(r, bg=FOND)
    bas.pack(fill="x", padx=24, pady=16)
    _bouton(bas, "Fermer", r.destroy, fort=True, accent=accent).pack(side="right")
    _bouton(bas, "Version complète en ligne", ouvrir_page_info).pack(side="right", padx=10)
    r.mainloop()


import re


def ouvrir_apercu():
    """2.23 (n° 205) : « Voir ce qui partirait », en français simple."""
    _lancer("apercu", _apercu)


def _apercu():
    import tkinter as tk
    import jarvis_prive
    accent = _accent()
    rapport, nombre = jarvis_rapports.construire_rapport()
    r, sc = _fenetre("Jarvis - Voir ce qui partirait", 560, 560)
    _titre(r, "Ce qui partirait maintenant", accent)
    for titre, phrases in jarvis_prive.resume(rapport, nombre):              # (la fenêtre défile toute seule si elle est trop petite)
        tk.Label(r, text=titre, bg=FOND, fg=accent, font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=24, pady=(10, 2))
        for p in phrases:
            tk.Label(r, text=p, bg=FOND, fg=TEXTE, font=("Segoe UI", 10), wraplength=int(500 * sc), justify="left").pack(anchor="w", padx=24)
    bas = tk.Frame(r, bg=FOND)
    bas.pack(fill="x", padx=24, pady=18)

    def fichier():
        """Le fichier brut, pour les curieux : ouvert avec le Bloc-notes, jamais avec « Choisir une application »."""
        import json
        import subprocess
        import tempfile
        chemin = os.path.join(tempfile.gettempdir(), "Jarvis - prochain rapport.txt")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False, indent=2)
        subprocess.Popen(["notepad.exe", chemin])
    _bouton(bas, "Fermer", r.destroy, fort=True, accent=accent).pack(side="right")
    lien = tk.Label(bas, text="Fichier technique", bg=FOND, fg=DISCRET, cursor="hand2", font=("Segoe UI", 9, "underline"))
    lien.bind("<Button-1>", lambda e: fichier())
    lien.pack(side="left")
    r.mainloop()


def _ancien_utilisateur(maintenant=None):
    """Vrai sauf PREUVE du contraire : le niveau de rapport a été choisi sous une version 2.22 ou plus (la personne a
    donc eu les conditions à jour sous les yeux, à l'installation ou dans les réglages). Sans cette preuve (ancienne
    installation, fichier ancien ou abîmé, date absente), la page des rapports doit être réellement affichée."""
    try:
        version = str(jarvis_rapports.valeur("choisi_version") or "")
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version) and tuple(int(x) for x in version.split(".")[:2]) >= (2, 22):
            return False
    except Exception:
        pass
    return True


def conditions_vues():
    return (jarvis_rapports.valeur("conditions_vues") == VERSION_CONDITIONS
            and (not jarvis_rapports.gere_audio224(jarvis_rapports._version_en_cours())
                 or jarvis_rapports.valeur("conditions_audio224") == VERSION_CONDITIONS_LONGUES))


def noter_conditions_vues():
    """La page des rapports (avec la ligne des conditions) vient d'être affichée : c'est noté une fois pour toutes."""
    try:
        if not conditions_vues():
            jarvis_rapports.regler("conditions_vues", VERSION_CONDITIONS)
            if jarvis_rapports.gere_audio224(jarvis_rapports._version_en_cours()):
                jarvis_rapports.regler("conditions_audio224", VERSION_CONDITIONS_LONGUES)
    except Exception as erreur:
        print("(Rapports, conditions :", type(erreur).__name__, ")")


def conditions_a_montrer(maintenant=None):
    """Montrer la durée applicable. Voir la page et autoriser 20 secondes restent deux actions distinctes."""
    try:
        if conditions_vues() or jarvis_rapports.a_demander() or jarvis_rapports.niveau() != "complet":
            return False
        # Le choix initial d’une nouvelle installation en 2.24 décrit déjà la voix et sa limite à 10 s.
        # Un choix d’une version antérieure, même 2.22 ou 2.23, doit repasser par la page mise à jour.
        if (jarvis_rapports.gere_audio224(jarvis_rapports._version_en_cours())
                and jarvis_rapports.valeur("choisi_version")
                and not jarvis_rapports.gere_audio224(jarvis_rapports.valeur("choisi_version"))):
            return True
        if not _ancien_utilisateur(maintenant):
            noter_conditions_vues()
            return False
        return True
    except Exception:
        return False


def _montrer_page_rapports(attendre=None):
    """Ouvre les réglages sur la page des rapports. Jamais pendant un essai. Pendant un jeu, rien n'est ouvert et rien
    n'attend en arrière-plan : la page n'étant pas notée « vue », elle s'ouvrira au prochain démarrage de Jarvis."""
    import os
    if any(os.environ.get(v) for v in ("JARVIS_SANS_VOIX", "JARVIS_DONNEES_ESSAI", "JARVIS_JOURNAL_ESSAI", "JARVIS_STYLE_ESSAI")):
        return False
    try:
        import jarvis_mode_jeu
        if jarvis_mode_jeu.actif():
            return False
    except Exception:
        pass
    if not conditions_a_montrer():
        return False
    import jarvis_reglages_ui
    jarvis_reglages_ui._fenetre["page"] = "Rapports"
    jarvis_reglages_ui.ouvrir()
    return True


_questionnaire_session = {"vu": False}


def apres_demande():
    """1.79 : appelé après chaque demande ; au bout de 30 échanges terminés, le questionnaire s'ouvre (une fois par session),
    quelques secondes après la réponse, et seulement si la fenêtre d'accord n'est plus à montrer."""
    jarvis_rapports.echange_termine()
    if _questionnaire_session["vu"]:
        return
    try:
        if not jarvis_rapports.questionnaire_a_proposer() or jarvis_rapports.a_demander():
            return
    except Exception:
        return
    _questionnaire_session["vu"] = True
    t = threading.Timer(25.0, ouvrir_questionnaire)
    t.daemon = True
    t.start()


def au_demarrage(dire=None):
    """Une minute après le démarrage : l'accord s'il n'a pas encore été donné (ou le rappel unique),
    sans ouvrir le questionnaire. 1.76 : pour ceux qui ont choisi « Rien », la fenêtre s'ouvre
    quelques secondes après le redémarrage et Jarvis le dit à voix haute (dire), une seule fois."""
    def fil():
        import time
        rappel_rien = bool(jarvis_rapports.valeur("rappel_176_le") and not jarvis_rapports.valeur("rappel_176_fait")
                           and jarvis_rapports.valeur("niveau") == "aucun")
        time.sleep(8 if rappel_rien else 60)
        try:
            if jarvis_rapports.a_demander():
                if rappel_rien and dire is not None:
                    try:
                        dire("Tu as choisi de ne rien envoyer, et c'est respecté. Mais sans aucune information de ta part, "
                             "Jarvis ne pourra pas évoluer. Je t'ouvre la fenêtre des rapports : choisis au moins "
                             "le rapport technique, ou le rapport complet pour m'aider davantage.")
                    except Exception:
                        pass
                ouvrir_accord()
        except Exception as erreur:
            print("(Rapports, fenêtres :", erreur, ")")
        try:                                     # 2.20 : la page des rapports, une fois, après la mise à jour
            if conditions_a_montrer():
                time.sleep(20)
                _montrer_page_rapports()
        except Exception as erreur:
            print("(Rapports, conditions :", erreur, ")")
    threading.Thread(target=fil, daemon=True).start()
