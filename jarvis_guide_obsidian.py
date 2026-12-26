# -*- coding: utf-8 -*-
"""Jarvis : le guide « tes notes avec Obsidian » en quatre étapes (demandé le 30/11/2026, comme le guide de Gemini).

Une fenêtre simple, une étape par écran : installer Obsidian (Jarvis voit tout seul quand c'est fait), créer ou choisir
son coffre (Jarvis repère tout seul le coffre qu'Obsidian vient de créer), un essai, puis c'est prêt. On peut aussi
continuer sans Obsidian : un simple dossier de notes suffit. Rien n'est activé avant la fin de l'étape « coffre ».
Se lance quand on allume les notes Obsidian dans Réglages > Personnes > Comptes, ou par la voix
(« active les notes Obsidian »)."""
import os
import subprocess
import sys
import webbrowser

DOSSIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DOSSIER)
import jarvis_obsidian as O

ADRESSE_OFFICIELLE = "https://obsidian.md"                  # le seul site d'Obsidian : jamais un autre lien
ADRESSE_TELECHARGEMENT = "https://obsidian.md/download"
_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PAGES = ("accueil", "installer", "coffre", "essai", "fin")
TITRE_FENETRE = "Jarvis - vos notes avec Obsidian, pas à pas"

TEXTES = {
    "accueil": ("Vos notes avec Jarvis",
                "Jarvis peut écrire vos idées dans des notes, les retrouver et vous les lire, juste avec votre voix :\n"
                "• « Note dans mes notes : acheter des piles »\n"
                "• « Cherche dans mes notes les piles »\n"
                "• « Ouvre ma note du jour »\n\n"
                "Les notes sont rangées dans Obsidian, une application gratuite pour un usage personnel. Tout reste sur "
                "votre PC. Environ cinq minutes, et je vous guide pas à pas.\n\n"
                "Téléchargez Obsidian seulement sur son site officiel, obsidian.md (bouton ci-dessous), jamais ailleurs."),
    "installer": ("Étape 1 sur 4 : installez Obsidian", ""),
    "coffre": ("Étape 2 sur 4 : votre coffre de notes", ""),
    "essai": ("Étape 3 sur 4 : l'essai",
              "Vos notes sont reliées à Jarvis.\n\n"
              "Cliquez sur « Faire l'essai » : Jarvis écrit une première ligne dans votre note du jour et l'ouvre, pour que "
              "vous voiez où arrivent vos notes. Vous pourrez effacer cette ligne quand vous voulez."),
    "fin": ("Étape 4 sur 4 : c'est prêt !",
            "Vous pouvez parler à Jarvis :\n"
            "• « Jarvis, note dans mes notes : rappeler le garage »\n"
            "• « Jarvis, cherche dans mes notes le garage »\n"
            "• « Jarvis, lis-moi ma note du jour »\n"
            "• « Jarvis, ouvre ma note du jour »\n\n"
            "Jarvis ajoute seulement à la fin de la note du jour, avec l'heure : il n'efface jamais vos notes.\n"
            "Avec Obsidian, son cerveau est aussi dans le dossier « Mémoire de Jarvis » : une note par thème, "
            "reliées entre elles (vue graphique), qui grandit à chaque souvenir. Vous pouvez les modifier.\n\n"
            "Pour arrêter ou changer de dossier : Réglages > Personnes > Comptes."),
}

TEXTE_INSTALLER = (
    "Cliquez sur « Ouvrir la page de téléchargement » : elle s'ouvre sur le site officiel, obsidian.md.\n\n"
    "1. Sur le site d'Obsidian, cliquez sur le bouton de téléchargement pour Windows.\n"
    "2. Quand le téléchargement est fini, ouvrez le fichier (en bas ou en haut de votre navigateur, ou dans votre dossier "
    "Téléchargements). L'installation se fait toute seule, et Obsidian s'ouvre.\n"
    "3. Revenez ici : Jarvis voit tout seul qu'Obsidian est installé.\n\n"
    "Vous ne voulez pas installer Obsidian ? Cliquez sur « Continuer sans Obsidian » : vos notes seront de simples fichiers, "
    "ouverts avec le Bloc-notes.")
TEXTE_CREER = (
    "Obsidian range vos notes dans un « coffre » : c'est simplement un dossier de votre PC.\n\n"
    "Cliquez sur « Ouvrir Obsidian », puis dans la fenêtre d'Obsidian :\n"
    "1. À côté de « Créer un nouveau coffre », cliquez sur « Créer ».\n"
    "2. Nom du coffre : écrivez « Mes notes ».\n"
    "3. Emplacement : cliquez sur « Parcourir », choisissez « Documents », puis « Sélectionner un dossier ».\n"
    "4. Cliquez sur « Créer ».\n\n"
    "Jarvis repère tout seul votre nouveau coffre : il apparaîtra ci-dessous.")
TEXTE_SANS = (
    "Sans Obsidian, vos notes sont rangées dans un simple dossier.\n\n"
    "Cliquez sur « Créer le dossier Mes notes » (il sera dans Documents), ou choisissez un dossier à vous.")


def obsidian_installe():
    if O.obsidian_installe():
        return True
    return os.path.exists(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Obsidian", "Obsidian.exe"))


class Guide:
    """La marche du guide, sans fenêtre (pour pouvoir l'essayer sans écran)."""

    def __init__(self):
        self.i = 0
        self.sans_obsidian = False
        self.dossier = ""
        self.message = ""
        self.essai_fait = False
        self.connus = None            # coffres d'Obsidian vus en arrivant sur l'étape « coffre »

    @property
    def page(self):
        return PAGES[self.i]

    def choisir(self, chemin):
        """Choisit le dossier des notes. Renvoie la raison du refus, ou None."""
        refus = O.dossier_refuse(chemin)
        if refus:
            self.message = refus
            return refus
        self.dossier = os.path.normpath(chemin)
        self.message = ""
        return None

    def regarder(self):
        """Appelé toutes les secondes sur l'étape « coffre » : un coffre que Jarvis ne connaissait pas vient d'être créé dans
        Obsidian ? il est choisi tout seul. Sinon, le coffre le plus récent est proposé. Vrai si le choix change."""
        if self.page != "coffre" or self.sans_obsidian:
            return False
        chemins = [c for _, c in O.coffres_connus()]
        if self.connus is None:
            self.connus = set(chemins)
            if chemins and not self.dossier:
                self.choisir(chemins[0])
                return True
            return False
        nouveaux = [c for c in chemins if c not in self.connus]
        self.connus.update(chemins)
        if nouveaux and os.path.normcase(nouveaux[0]) != os.path.normcase(self.dossier or ""):
            self.choisir(nouveaux[0])
            return True
        return False

    def peut_avancer(self):
        if self.page == "installer":
            return self.sans_obsidian or obsidian_installe()
        if self.page == "coffre":
            return bool(self.dossier) and O.dossier_refuse(self.dossier) is None
        return self.page != "fin"

    def suivant(self):
        if not self.peut_avancer():
            return False
        if self.page == "coffre":
            O.regler(actif=True, dossier=self.dossier)       # c'est ici, et seulement ici, que les notes sont activées
        self.i += 1
        self.message = ""
        if self.page == "coffre":
            self.regarder()
        return True

    def retour(self):
        if self.i == 0 or self.page == "fin":
            return False
        self.i -= 1
        self.message = ""
        return True

    def sans(self):
        self.sans_obsidian = True
        self.i = PAGES.index("coffre")

    def creer_dossier(self):
        chemin = os.path.join(O.dossier_documents(), "Mes notes")
        os.makedirs(chemin, exist_ok=True)
        return self.choisir(chemin)

    def essai(self):
        coffre = O.reglages()["dossier"] or self.dossier
        O.ajouter(coffre, "Premier essai de Jarvis : vos notes sont bien reliées.")
        avec = O.ouvrir_note(coffre, O.note_du_jour(coffre))
        self.essai_fait = True
        return avec


def fenetre(boucle=True):
    import tkinter as tk
    from tkinter import filedialog
    f = tk.Tk()
    import jarvis_theme_fenetre
    T = jarvis_theme_fenetre.appliquer(f)
    jarvis_theme_fenetre.bandeau(f, T, "J A R V I S    /    OBSIDIAN")
    f.title(TITRE_FENETRE)
    larg, haut = jarvis_theme_fenetre.taille(f, 680, 600, 100)
    f.geometry(f"{larg}x{haut}+{max(0, (f.winfo_screenwidth() - larg) // 2)}+{max(0, (f.winfo_screenheight() - haut) // 3)}")
    f.minsize(440, 400)
    g = Guide()
    police = ("Segoe UI", 11)
    titre = tk.Label(f, font=("Segoe UI", 14, "bold"), anchor="w", justify="left")
    titre.pack(fill="x", padx=16, pady=(14, 6))
    barre = tk.Frame(f)
    barre.pack(fill="x", padx=16, pady=14, side="bottom")
    # Le contenu de l'étape défile si la fenêtre est trop petite (petits écrans) : les boutons du bas restent visibles
    cadre = tk.Frame(f)
    cadre.pack(fill="both", expand=True)
    toile = tk.Canvas(cadre, bg=T["FOND"], highlightthickness=0, bd=0)
    defil = tk.Scrollbar(cadre, orient="vertical", command=toile.yview)
    toile.configure(yscrollcommand=defil.set)
    toile.pack(side="left", fill="both", expand=True)
    interieur = tk.Frame(toile)
    id_interieur = toile.create_window(0, 0, window=interieur, anchor="nw")
    texte = tk.Label(interieur, font=police, anchor="nw", justify="left")
    texte.pack(fill="x", padx=16)
    zone = tk.Frame(interieur)
    zone.pack(fill="both", expand=True, padx=16, pady=6)

    def largeur_texte():
        return max(260, toile.winfo_width() - 40)

    def ajuster(_=None):
        try:
            toile.itemconfig(id_interieur, width=toile.winfo_width())
            texte.config(wraplength=largeur_texte())
            for w in zone.winfo_children():
                if isinstance(w, (tk.Label, tk.Radiobutton)) and w.cget("wraplength"):
                    w.config(wraplength=largeur_texte() - (40 if isinstance(w, tk.Radiobutton) else 0))
            toile.configure(scrollregion=(0, 0, toile.winfo_width(), interieur.winfo_reqheight()))
            besoin = interieur.winfo_reqheight() > toile.winfo_height() + 1
            if besoin and not defil.winfo_ismapped():
                defil.pack(side="right", fill="y", before=toile)
            elif not besoin and defil.winfo_ismapped():
                defil.pack_forget()
                toile.yview_moveto(0)
        except tk.TclError:
            pass
    interieur.bind("<Configure>", ajuster)
    toile.bind("<Configure>", ajuster)

    def molette(e):
        if defil.winfo_ismapped():
            toile.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
    f.bind_all("<MouseWheel>", molette)
    widgets = {"toile": toile, "defil": defil}
    choix = tk.StringVar()

    def bouton(parent, nom, action, principal=False, etat_b="normal"):
        return tk.Button(parent, text=nom, font=police, command=action, padx=12, relief="flat", cursor="hand2", state=etat_b,
                         bg=T["ACCENT"] if principal else T["PANNEAU2"], fg=T["ENCRE"] if principal else T["TEXTE"],
                         activebackground=T["SURVOL"], activeforeground=T["TEXTE"], disabledforeground=T["DISCRET"])

    def info(txt, couleur=None):
        tk.Label(zone, text=txt, font=("Segoe UI", 10), fg=couleur or T["DISCRET"], anchor="w", justify="left",
                 wraplength=largeur_texte()).pack(fill="x", pady=(6, 0))

    def dessiner():
        for w in list(zone.winfo_children()) + list(barre.winfo_children()):
            w.destroy()
        p = g.page
        t, corps = TEXTES[p]
        titre.config(text=t)
        if p == "installer":
            corps = ("✓ Obsidian est installé sur ce PC. Cliquez sur « Suivant »." if obsidian_installe()
                     else TEXTE_INSTALLER)
        elif p == "coffre":
            corps = TEXTE_SANS if g.sans_obsidian else TEXTE_CREER
        texte.config(text=corps)
        if p == "accueil":
            bouton(zone, "Site officiel d'Obsidian : obsidian.md", lambda: webbrowser.open(ADRESSE_OFFICIELLE)).pack(
                anchor="w", pady=8)
        if p == "installer" and not obsidian_installe():
            rang = tk.Frame(zone)
            rang.pack(anchor="w", pady=8)
            # les boutons l'un sous l'autre : ils tiennent toujours en largeur, même dans une petite fenêtre
            bouton(rang, "Ouvrir la page de téléchargement", lambda: webbrowser.open(ADRESSE_TELECHARGEMENT), True).pack(anchor="w")
            bouton(rang, "Continuer sans Obsidian", sans).pack(anchor="w", pady=(6, 0))
        elif p == "coffre":
            rang = tk.Frame(zone)
            rang.pack(anchor="w", pady=8)
            if g.sans_obsidian:
                bouton(rang, "Créer le dossier Mes notes", creer, True).pack(anchor="w")
            else:
                bouton(rang, "Ouvrir Obsidian", ouvrir_obsidian, True).pack(anchor="w")
            bouton(rang, "Choisir un autre dossier…", parcourir).pack(anchor="w", pady=(6, 0))
            coffres = [] if g.sans_obsidian else O.coffres_connus()
            if len(coffres) > 1:
                info("Obsidian connaît plusieurs coffres : choisissez celui de Jarvis.")
                choix.set(g.dossier)
                for nom, chemin in coffres[:6]:
                    tk.Radiobutton(zone, text=f"{nom}   ({chemin})", variable=choix, value=chemin, font=("Segoe UI", 10),
                                   anchor="w", justify="left", wraplength=largeur_texte() - 40, bg=T["FOND"], fg=T["TEXTE"], selectcolor=T["PANNEAU2"],
                                   activebackground=T["FOND"], activeforeground=T["TEXTE"],
                                   command=lambda: (g.choisir(choix.get()), dessiner())).pack(fill="x")
            if g.dossier:
                info("✓ Vos notes iront dans : " + g.dossier + "\nClique sur « Suivant ».", T["ACCENT"])
            elif not g.sans_obsidian:
                info("En attente de votre coffre…")
            if g.message:
                info(g.message, T["ACCENT"])
        elif p == "essai":
            bouton(zone, "Faire l'essai", essai, True).pack(anchor="w", pady=8)
            if g.message:
                info(g.message, T["ACCENT"])
        if p == "fin":
            bouton(zone, "Comment utiliser Obsidian", lambda: __import__("jarvis_aide_obsidian").ouvrir(), True).pack(
                anchor="w", pady=8)
            bouton(barre, "Fermer", f.destroy, True).pack(side="right", padx=4)
        else:
            libelle = {"accueil": "Commencer"}.get(p, "Suivant")
            b = bouton(barre, libelle, avancer, p != "essai" or g.essai_fait, "normal" if g.peut_avancer() else "disabled")
            b.pack(side="right", padx=4)
            widgets["suivant"] = b
            if g.i > 0:
                bouton(barre, "Retour", reculer).pack(side="right", padx=4)
            bouton(barre, "Plus tard", f.destroy).pack(side="left", padx=4)
        f.update_idletasks()
        ajuster()
        toile.yview_moveto(0)                      # chaque étape commence en haut

    def sans():
        g.sans()
        dessiner()

    def creer():
        g.creer_dossier()
        dessiner()

    def parcourir():
        depart = g.dossier if os.path.isdir(g.dossier) else O.dossier_documents()
        chemin = filedialog.askdirectory(parent=f, title="Choisir le dossier de mes notes", initialdir=depart, mustexist=True)
        if chemin:
            g.choisir(chemin)
            dessiner()

    def ouvrir_obsidian():
        try:
            os.startfile("obsidian://open")
        except OSError:
            exe = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Obsidian", "Obsidian.exe")
            if os.path.exists(exe):
                subprocess.Popen([exe])

    def essai():
        try:
            avec = g.essai()
            g.message = ("✓ C'est écrit ! Votre note du jour s'ouvre" + (f" dans {avec}" if avec else "")
                         + " : vous devez y voir la ligne « Premier essai de Jarvis ». Cliquez sur « Suivant ».")
        except Exception as erreur:
            g.message = f"L'essai n'a pas marché ({erreur}). Vérifiez que le dossier existe toujours."
        dessiner()

    def avancer():
        if g.suivant():
            dessiner()

    def reculer():
        if g.retour():
            dessiner()

    etat = {"installe": obsidian_installe()}

    def surveiller():
        """Toutes les secondes : Obsidian installé entre-temps ? un nouveau coffre ? on met la page à jour."""
        try:
            change = g.regarder()
            installe = obsidian_installe()
            if installe != etat["installe"] and g.page == "installer":
                change = True
            etat["installe"] = installe
            if change:
                dessiner()
            f.after(1000, surveiller)
        except tk.TclError:
            return

    dessiner()
    f.after(1000, surveiller)
    if not boucle:
        return f, g, dessiner
    f.mainloop()


def _deja_ouvert():
    """Si le guide est déjà ouvert, on le ramène devant (plutôt que d'en ouvrir un second)."""
    try:
        import ctypes
        h = ctypes.windll.user32.FindWindowW(None, TITRE_FENETRE)
        if h:
            ctypes.windll.user32.ShowWindow(h, 9)
            ctypes.windll.user32.SetForegroundWindow(h)
            return True
    except Exception:
        pass
    return False


def ouvrir():
    """Pour l'interrupteur des Réglages et pour la voix : le guide dans sa propre fenêtre."""
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, os.path.abspath(__file__)],
                     creationflags=_SANS_FENETRE, cwd=DOSSIER)


if __name__ == "__main__":
    if not _deja_ouvert():
        fenetre()
