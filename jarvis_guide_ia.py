# -*- coding: utf-8 -*-
"""Jarvis 1.78 : le guide « une IA gratuite en six étapes » (Google Gemini, clé gratuite de Google AI Studio).

Une fenêtre simple, une étape par écran : l'accord, la page de Google, la création de la clé, le collage (Jarvis repère
tout seul une clé Google copiée), l'essai, puis c'est prêt. Rien n'est envoyé avant l'accord ; la clé est chiffrée par
Windows (jarvis_assistants) et ne quitte pas ce PC. Se lance par la voix (« branche une IA gratuite ») ou depuis
Réglages > Assistants."""
import os
import re
import subprocess
import sys
import threading
import unicodedata
import webbrowser

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
ADRESSE_CLES = "https://aistudio.google.com/apikey"
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_MOTIF_CLE = re.compile(r"AQ\.[0-9A-Za-z_\-\.]{30,}|AIza[0-9A-Za-z_\-]{30,}")   # clés Google : « AQ.… » (récentes) ou « AIza… »
PAGES = ("accueil", "accord", "ouvrir", "creer", "coller", "essai", "fin")
NB_ETAPES = 6

TEXTES = {
    "accueil": ("Une IA gratuite pour Jarvis",
                "Avec une IA branchée, Jarvis peut répondre à vos questions quand il ne sait pas : une recette, une explication, "
                "un petit texte à écrire.\n\n"
                "On va utiliser Gemini, de Google. C'est gratuit, mais limité : Google fixe un nombre de questions par minute et "
                "par jour. Quand la limite est atteinte, Jarvis continue avec ce qu'il sait faire tout seul (heure, météo, "
                "minuteurs, musique, applications) et réessaie plus tard. Les offres gratuites peuvent changer, vérifiez "
                "sur le site de Google.\n\n"
                "Il vous faut seulement un compte Google (une adresse Gmail). Ça prend environ cinq minutes, "
                "et je vous guide pas à pas."),
    "accord": ("Étape 1 sur 6 : votre accord",
               "Quand vous poserez une question qui passe par Gemini, le texte de votre question est envoyé par Internet à Google, "
               "qui le traite avec ses propres règles de confidentialité. Ne lui demandez donc rien de très privé.\n\n"
               "Rien d'autre n'est envoyé : ni vos fichiers, ni votre mémoire, ni vos mots de passe. Et tant que vous n'avez pas "
               "donné votre accord, rien ne part. Vous pouvez retirer Gemini quand vous voulez : Réglages > Assistants IA, « Retirer »."),
    "ouvrir": ("Étape 2 sur 6 : allez sur Google AI Studio",
               "Cliquez sur le bouton ci-dessous : la page de Google s'ouvre dans votre navigateur.\n\n"
               "• Connectez-vous avec votre compte Google (votre adresse Gmail et votre mot de passe, sur le site de Google : "
               "Jarvis ne les voit jamais).\n"
               "• Si Google vous montre ses conditions d'utilisation, lisez-les et acceptez-les.\n\n"
               "Quand la page « Clés API » est ouverte, revenez ici et cliquez sur « Suivant »."),
    "creer": ("Étape 3 sur 6 : créez votre clé",
              "Une « clé API » est une longue suite de lettres et de chiffres, comme un mot de passe spécial réservé aux "
              "programmes. Vous la créez vous-même, gratuitement.\n\n"
              "• Sur la page de Google, cliquez sur « Créer une clé API » (en anglais : « Create API key »).\n"
              "• Si Google demande un projet, choisissez d'en créer un nouveau, ou prenez celui qu'il propose.\n"
              "• La clé s'affiche : cliquez sur le bouton « Copier » juste à côté (ou sélectionnez-la et faites Ctrl+C).\n\n"
              "Gardez-la secrète : ne la montrez à personne. Quand c'est copié, cliquez sur « Suivant »."),
    "coller": ("Étape 4 sur 6 : collez votre clé",
               "Si vous venez de copier votre clé, Jarvis la reconnaît tout seul (il regarde seulement si ce que vous copiez ressemble "
               "à une clé Google, et ne garde rien d'autre).\n\n"
               "Sinon, cliquez sur « Coller la clé », ou collez-la dans la case avec Ctrl+V."),
    "essai": ("Étape 5 sur 6 : l'essai",
              "Jarvis enregistre votre clé (chiffrée par Windows, elle ne quitte pas ce PC) puis pose une toute petite "
              "question à Gemini pour vérifier que tout marche."),
    "fin": ("Étape 6 sur 6 : c'est prêt !",
            "Gemini est branché. Quand Jarvis ne saura pas répondre tout seul, il posera la question à Gemini et vous lira "
            "la réponse.\n\nEssayez, par exemple : « Jarvis, explique-moi comment fonctionne un arc-en-ciel ».\n\n"
            "Rappel : Gemini est gratuit mais limité (questions par minute et par jour). Si la limite est atteinte, Jarvis "
            "vous le dit une fois, continue avec ce qu'il fait tout seul (heure, météo, minuteurs, musique, applications) "
            "et réessaie plus tard. Pour retirer Gemini, ou en ajouter d'autres : Réglages > Assistants."),
}


def _norm(t):
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


def cle_dans(texte):
    """La clé Google contenue dans un texte copié (ou None). Une clé Google commence par « AQ. » (récentes) ou « AIza »."""
    m = _MOTIF_CLE.search(str(texte or ""))
    return m.group(0) if m else None


def gemini_deja_branche():
    try:
        import jarvis_assistants as ja
        return any(c.get("fournisseur") == "gemini" for c in ja.charger().get("comptes", []))
    except Exception:
        return False


class Guide:
    """La marche du guide, sans fenêtre (pour pouvoir l'essayer sans écran)."""

    def __init__(self):
        self.i = 0
        self.cle = ""
        self.message = ""
        self.occupe = False
        self.garde = False            # un compte Gemini a été ajouté pendant ce guide
        self.accord = False

    @property
    def page(self):
        return PAGES[self.i]

    def proposer(self, texte):
        """Un texte copié par la personne : si c'est une clé Google et qu'on n'en a pas, on la prend. Vrai si prise."""
        cle = cle_dans(texte)
        if cle and cle != self.cle and self.page == "coller":
            self.cle = cle
            return True
        return False

    def peut_avancer(self):
        if self.occupe:
            return False
        if self.page == "coller":
            return len(self.cle.strip()) >= 20
        return self.page not in ("essai", "fin")

    def donner_accord(self):
        import jarvis_assistants as ja
        ja.accepter_consentement(True)
        self.accord = True

    def suivant(self, fin_essai=None):
        """Passe à l'étape suivante. À l'arrivée sur « essai », lance le test en arrière-plan (fin_essai(ok, message))."""
        if not self.peut_avancer():
            return False
        if self.page == "accord" and not self.accord:
            self.donner_accord()
        self.i += 1
        self.message = ""
        if self.page == "essai":
            self.lancer_test(fin_essai)
        return True

    def retour(self):
        if self.occupe or self.i == 0 or self.page == "fin":
            return False
        self.i -= 1
        if self.page == "essai":
            self.i -= 1
        self.message = ""
        return True

    def lancer_test(self, fin=None):
        self.occupe = True

        def travail():
            try:
                ok, msg = self._tester()
            except Exception as erreur:
                ok, msg = False, f"Le test a échoué ({erreur})."
            self.occupe = False
            if ok:
                self.i = PAGES.index("fin")
                self.message = msg
            else:
                self.i = PAGES.index("coller")
                self.message = msg
            if fin:
                fin(ok, msg)
        threading.Thread(target=travail, daemon=True).start()

    def _tester(self):
        import jarvis_assistants as ja
        ok, msg, cid = ja.ajouter_compte("gemini", self.cle, "", "", "")
        if not ok:
            return False, msg
        ok2, m2, genre = ja.tester_detail(cid)
        if ok2:
            self.garde = True
            return True, m2
        if genre == "cle":
            ja.supprimer_compte(cid)
            return False, ("Google n'a pas accepté cette clé. Vérifiez qu'elle est copiée en entier (elle commence par AQ. ou AIza), "
                           "ou créez-en une nouvelle sur la page de Google, puis collez-la ici.")
        if genre in ("adresse", "modele", "autre"):
            ja.supprimer_compte(cid)
            return False, f"Le test n'a pas marché ({m2}). Je n'ai pas gardé ce compte : réessayez dans un moment."
        self.garde = True               # limite atteinte ou panne passagère : le compte est bon, on le garde
        return True, m2 + " Je garde votre clé : Jarvis réessaiera tout seul."


def fenetre(boucle=True):
    import queue
    import tkinter as tk
    f = tk.Tk()
    import jarvis_theme_fenetre
    T = jarvis_theme_fenetre.appliquer(f)
    jarvis_theme_fenetre.bandeau(f, T, "J A R V I S    /    ASSISTANTS IA")
    f.title(TITRE_FENETRE)
    larg, haut = jarvis_theme_fenetre.taille(f, 660, 560, 100)
    f.geometry(f"{larg}x{haut}+{max(0, (f.winfo_screenwidth() - larg) // 2)}+{max(0, (f.winfo_screenheight() - haut) // 3)}")
    f.minsize(420, 380)
    g = Guide()
    police = ("Segoe UI", 11)
    barre = tk.Frame(f)
    barre.pack(fill="x", padx=12, pady=10, side="bottom")
    defilement = jarvis_theme_fenetre.corps_guide(f, T)
    page, vue = defilement.contenu, defilement.toile
    titre = tk.Label(page, font=("Segoe UI", 14, "bold"), anchor="w", justify="left")
    titre.pack(fill="x", pady=(14, 6))
    texte = tk.Label(page, font=police, anchor="nw", justify="left")
    texte.pack(fill="x")
    defilement.suivre(titre, 10)
    defilement.suivre(texte, 10)
    zone = tk.Frame(page)
    zone.pack(fill="x", pady=6)
    a_faire = queue.Queue()
    var_cle = tk.StringVar()
    etat = {"visible": False, "dernier_presse_papiers": ""}
    widgets = {}

    def bouton(parent, nom, action, principal=False, etat_b="normal"):
        return tk.Button(parent, text=nom, font=police, command=action, padx=12, relief="flat", cursor="hand2", state=etat_b,
                         bg=T["ACCENT"] if principal else T["PANNEAU2"], fg=T["ENCRE"] if principal else T["TEXTE"],
                         activebackground=T["SURVOL"], activeforeground=T["TEXTE"], disabledforeground=T["DISCRET"])

    def dessiner():
        for w in list(zone.winfo_children()) + list(barre.winfo_children()):
            w.destroy()
        p = g.page
        t, corps = TEXTES[p]
        vue.yview_moveto(0)
        titre.config(text=t)
        extra = ""
        if p == "accueil" and gemini_deja_branche():
            extra = "\n\nBonne nouvelle : Gemini est déjà branché chez vous. Vous pouvez en ajouter un second compte, ou fermer ce guide."
        if p == "coller" and g.message:
            extra = "\n\n" + g.message
        texte.config(text=corps + extra)
        if p == "ouvrir":
            bouton(zone, "Ouvrir Google AI Studio", lambda: webbrowser.open(ADRESSE_CLES), True).pack(anchor="w", pady=8)
        elif p == "creer":
            bouton(zone, "Rouvrir la page de Google", lambda: webbrowser.open(ADRESSE_CLES)).pack(anchor="w", pady=8)
        elif p == "coller":
            rang = tk.Frame(zone)
            rang.pack(anchor="w", pady=8, fill="x")
            widgets["champ"] = tk.Entry(rang, textvariable=var_cle, font=police, width=10, show="" if etat["visible"] else "•",
                                        bg=T["CREUX"], fg=T["TEXTE"], insertbackground=T["TEXTE"], relief="flat")
            widgets["champ"].pack(side="top", fill="x", pady=4, ipady=4, padx=(0, 8))
            bouton(rang, "Coller la clé", coller, True).pack(side="left", padx=(0, 6))
            bouton(rang, "Masquer" if etat["visible"] else "Afficher", basculer_vue).pack(side="left")
            widgets["statut"] = tk.Label(zone, font=("Segoe UI", 10), fg=T["DISCRET"], anchor="w", justify="left")
            widgets["statut"].pack(fill="x")
            majstatut()
        elif p == "essai":
            tk.Label(zone, text="Un instant…", font=("Segoe UI", 12), fg=T["ACCENT"]).pack(anchor="w", pady=10)
        from jarvis_fenetre_adaptee import boutons
        if p == "fin":
            boutons(barre, droite=[bouton(barre, "Fermer", f.destroy, True)])
        elif p != "essai":
            libelle = {"accueil": "Commencer", "accord": "J'ai compris, j'autorise"}.get(p, "Suivant")
            b = bouton(barre, libelle, avancer, True, "normal" if g.peut_avancer() else "disabled")
            droite = [b]
            widgets["suivant"] = b
            if g.i > 0:
                droite.append(bouton(barre, "Retour", reculer))
            boutons(barre, gauche=[bouton(barre, "Plus tard", f.destroy)], droite=droite)

    def majstatut():
        s = widgets.get("statut")
        if not s or not s.winfo_exists():
            return
        n = len(var_cle.get().strip())
        s.config(text="Clé reçue : vous pouvez cliquer sur « Suivant »." if n >= 20 else
                 ("Cette clé semble trop courte : copiez-la en entier." if n else "Rien de collé pour l'instant."))
        b = widgets.get("suivant")
        if b and b.winfo_exists():
            b.config(state="normal" if g.peut_avancer() else "disabled")

    def coller():
        try:
            contenu = f.clipboard_get()
        except Exception:
            contenu = ""
        cle = cle_dans(contenu) or contenu.strip()
        if cle:
            var_cle.set(cle)
        else:
            g.message = "Je ne trouve rien à coller : copiez d'abord la clé (Ctrl+C)."
            dessiner()

    def basculer_vue():
        etat["visible"] = not etat["visible"]
        dessiner()

    def quand_cle_change(*a):
        g.cle = var_cle.get().strip()
        majstatut()
    var_cle.trace_add("write", quand_cle_change)

    def avancer():
        if g.suivant(lambda ok, msg: a_faire.put(dessiner)):
            dessiner()

    def reculer():
        if g.retour():
            dessiner()

    def surveiller():
        """Toutes les secondes : si la personne vient de copier une clé Google, on la prend."""
        try:
            if g.page == "coller" and not g.cle:
                try:
                    contenu = f.clipboard_get()
                except Exception:
                    contenu = ""
                if contenu != etat["dernier_presse_papiers"]:
                    etat["dernier_presse_papiers"] = contenu
                    if cle_dans(contenu):
                        var_cle.set(cle_dans(contenu))
            while True:
                a_faire.get_nowait()()
        except queue.Empty:
            pass
        except tk.TclError:
            return
        etat["rappel"] = f.after(800, surveiller)

    dessiner()
    etat["rappel"] = f.after(800, surveiller)
    def annuler_rappel(e):
        if e.widget is f and etat.get("rappel"):
            f.after_cancel(etat.pop("rappel"))
    f.bind("<Destroy>", annuler_rappel, add="+")

    if not boucle:
        return f, g, var_cle, dessiner
    f.mainloop()


# ---------- par la voix ----------
# « Gemini » mal entendu : Zemini, Jemini, Gemmini, Gimini... (rapport du 30/11/2026)
_OBJET = re.compile(r"\b(?:gemini|[zjg]h?[ei]m+[ie]n[iy]e?|ai studio|google ai|ia gratuite|intelligence artificielle gratuite|assistant (?:ia )?gratuit|"
                    r"cle (?:api )?(?:gemini|google)|cerveau gratuit)\b")
_VERBE = re.compile(r"\b(?:branch\w*|connect\w*|ajout\w*|configur\w*|install\w*|activ\w*|mett\w*|met|obten\w*|avoir|"
                    r"guid\w*|aid\w*|explique\w*|montre\w*|veux|voudrais|cree\w*|creer|prendre|prends|"
                    r"lie|lies|lier|lieu|relie\w*|associ\w*|utilis\w*|synchronis\w*)\b")
# « branche une IA gratuite » mal entendu « branche venir gratuit » : brancher + gratuit suffit
_BRANCHER_GRATUIT = re.compile(r"\b(?:branch|connect|install|ajout|activ)\w*\b.{0,30}\bgratuite?s?\b")
_AUTRES = re.compile(r"\b(?:chat ?gpt|openai|mistral|groq|deepseek|claude|copilot|ollama|grok)\b")


# Une question sur l'état (« est-ce que Gemini est connecté ? », « Gemini est déjà branché ? »), pas un ordre
_QUESTION_ETAT = re.compile(r"\b(?:est|sont|suis|es|ai|as|deja)\b.{0,40}\b(?:connecte|branche|configure|installe|ajoute|active)s?\b"
                            r"|\b(?:et|gemini) (?:connecte|branche)s?\W*$")


def _gemini_branche():
    try:
        import jarvis_assistants
        return any(c.get("fournisseur") == "gemini" for c in jarvis_assistants.charger().get("comptes", []))
    except Exception:
        return False


# 05/12/2026 (rapport du PC 35565d) : « J'ai Gemini » dit à un Jarvis sans IA partait vers « je ne sais pas faire ça
# sans Claude ». La personne annonce qu'elle a Gemini : on lui propose de le brancher (ou on lui dit qu'il l'est déjà).
_J_AI_GEMINI = re.compile(r"^\W*(?:jarvis\W+)?(?:mais |moi |bah |ben |si |oui )*j ai (?:deja |aussi |bien |moi |pourtant )*"
                          r"(?:une? |mon |ma |le |la )?(?:cle |compte |abonnement |appli(?:cation)? )?(?:api )?(?:de |du |d )?"
                          r"(?:google )?(?:gemini|[zjg]h?[ei]m+[ie]n[iy]e?)(?: moi| aussi| deja| pourtant| google)*\W*$")


def _etat_224(generique=False):
    """Lire le compte local sans l'interroger ni jamais prononcer son identifiant."""
    try:
        import jarvis_assistants as a
        d = a.charger()
        comptes = [c for c in d.get("comptes", []) if generique or c.get("fournisseur") == "gemini"]
        if not comptes:
            return ""
        prets = a._utilisables(d)
        if any(c in prets for c in comptes):
            return "Oui, un assistant est déjà connecté." if generique else "Oui, Gemini est déjà connecté."
        sujet = "Un assistant est enregistré" if generique else "Gemini est enregistré"
        actifs = [c for c in comptes if c.get("actif", True)]
        if not actifs:
            raison = "désactivé"
        elif not d.get("consentement") and not any(a.sur_ce_pc(c) for c in actifs):
            raison = "en attente d'accord"
        elif all(c.get("pause_jusqua", 0) > __import__("time").time() for c in actifs):
            raison = "en pause"
        else:
            raison = "à vérifier"
        return f"{sujet}, mais {raison}. Le détail se trouve dans Réglages, Assistants."
    except Exception:
        return "Je n'arrive pas à vérifier les assistants. Les réglages restent accessibles."


def commande(t):
    s = _norm(t).replace("'", " ").replace("’", " ").replace("-", " ")
    j_ai = bool(_J_AI_GEMINI.search(s))
    deja = re.fullmatch(r"\W*(?:jarvis[ ,]+)?(?:je viens de (?:te |vous )?|je (?:t |vous )?ai (?:deja )?)(?:connecter?|brancher?|relier?|configurer?)(?: (?:a |avec )?(?:google )?gemini)?\W*", s)
    if not (deja or j_ai or (_OBJET.search(s) and _VERBE.search(s)) or _BRANCHER_GRATUIT.search(s)) or _AUTRES.search(s):
        return None
    if re.search(r"\b(?:sur (?:mon|ton|le|cet) (?:pc|ordinateur)|en local|locale?|hors ligne|ollama)\b", s):
        return None                                   # l'IA qui tourne sur le PC : c'est jarvis_ia_locale
    if re.search(r"\b(?:retir\w*|supprim\w*|enlev\w*|desactiv\w*|arret\w*|deconnect\w*)\b", s):
        return None                                   # retirer un assistant : ça se fait dans les Réglages
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Brancher une IA, c'est pour les adultes de la maison : demande à un parent."
    except Exception:
        return "Je n'arrive pas à vérifier le profil. Le guide reste fermé."
    explicite = re.search(r"\b(?:un autre|une autre|nouvelle cle|autre compte|reconfigurer|recommenc\w*|refaire le guide)\b", s)
    generique = not re.search(r"\b(?:[zjg]h?[ei]m+[ie]n[iy]e?|google|ai studio)\b",s)
    if not explicite:
        etat = _etat_224(generique)
        if etat:
            return etat
        if deja:
            return ("Pas encore de compte visible dans Réglages, Assistants. "
                    "La connexion a-t-elle été terminée sur ce PC ?")
    if _QUESTION_ETAT.search(s):
        try:
            import jarvis_personnalite
            vous = bool(jarvis_personnalite.vouvoiement())
        except Exception:
            vous = False
        return ("Pas encore. Il suffit de dire : branche Gemini, et je vous guide pas à pas." if vous
                else "Pas encore. Dis : branche Gemini, et je te guide pas à pas.")
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, os.path.abspath(__file__)],
                     creationflags=_SANS_FENETRE)
    return ("J'ouvre le guide. On branche Gemini, une IA gratuite de Google, en six étapes, et je te dis tout avant "
            "d'envoyer quoi que ce soit.")


def ouvrir():
    """Pour le bouton des Réglages."""
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, os.path.abspath(__file__)],
                     creationflags=_SANS_FENETRE)


TITRE_FENETRE = "Jarvis - une IA gratuite en six étapes"


def _deja_ouvert():
    """Si le guide est déjà ouvert, on le ramène devant (plutôt que d'en ouvrir un second ou de ne rien faire)."""
    try:
        import ctypes
        h = ctypes.windll.user32.FindWindowW(None, TITRE_FENETRE)
        if h:
            ctypes.windll.user32.ShowWindow(h, 9)             # 9 = restaurer si réduite
            ctypes.windll.user32.SetForegroundWindow(h)
            return True
    except Exception:
        pass
    return False


if __name__ == "__main__":
    if not _deja_ouvert():
        fenetre()
