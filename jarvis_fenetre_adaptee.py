# -*- coding: utf-8 -*-
"""Jarvis 2.17 : ce qu'il faut aux petites fenêtres pour tenir sur tous les écrans, quelle que soit la mise à l'échelle
de Windows : une taille qui la suit, une zone qui défile, une barre de défilement aux couleurs de Jarvis et une rangée
de boutons qui s'empile quand elle ne tient plus en largeur."""
import tkinter as tk
from tkinter import ttk


def echelle(fenetre):
    """1.0 à 100 %, 1.5 à 150 %… (jamais moins de 1)."""
    return max(1.0, fenetre.winfo_fpixels("1i") / 96)


def geometrie(fenetre, largeur, hauteur, mini):
    """Taille donnée pour 100 %, agrandie avec l'échelle de Windows, mais jamais plus grande que l'écran."""
    k = echelle(fenetre)
    le, he = fenetre.winfo_screenwidth(), fenetre.winfo_screenheight()
    l, h = min(int(largeur * k), le - 60), min(int(hauteur * k), he - 100)
    fenetre.geometry(f"{l}x{h}+{max(0, (le - l) // 2)}+{max(0, (he - h) // 3)}")
    fenetre.minsize(min(int(mini[0] * k), l), min(int(mini[1] * k), h))


def ascenseur(parent, couleurs, commande):
    """La barre de défilement de Windows reste blanche : celle-ci suit le thème."""
    style = ttk.Style(parent)
    style.theme_use("clam")
    nom = "Jarvis.Vertical.TScrollbar"
    fond, barre = couleurs["FOND"], couleurs["PANNEAU2"]
    style.configure(nom, background=barre, troughcolor=fond, bordercolor=fond, lightcolor=barre, darkcolor=barre,
                    arrowcolor=couleurs["ACCENT"], arrowsize=int(12 * echelle(parent)))
    style.map(nom, background=[("active", couleurs["SURVOL"])])
    return ttk.Scrollbar(parent, orient="vertical", command=commande, style=nom)


class Defilant(tk.Frame):
    """Une zone qui défile quand son contenu (self.contenu) dépasse ; la barre n'apparaît qu'à ce moment-là."""

    def __init__(self, parent, couleurs):
        super().__init__(parent, bg=couleurs["FOND"])
        self.toile = tk.Canvas(self, bg=couleurs["FOND"], highlightthickness=0, bd=0, width=1, height=1)
        self.barre = ascenseur(self, couleurs, self.toile.yview)
        self.toile.configure(yscrollcommand=self.barre.set)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.toile.grid(row=0, column=0, sticky="nsew")
        # la place de la barre est toujours gardée : la montrer ne change pas la largeur (sinon le texte oscillerait)
        self.columnconfigure(1, minsize=self.barre.winfo_reqwidth())
        self.contenu = tk.Frame(self.toile, bg=couleurs["FOND"])
        self.element = self.toile.create_window(0, 0, window=self.contenu, anchor="nw")
        self.textes = []
        self.toile.bind("<Configure>", self.regler)
        self.contenu.bind("<Configure>", self.regler)
        haut = self.winfo_toplevel()
        haut.bind_all("<MouseWheel>", lambda e: self.defiler(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units"))
        haut.bind("<Prior>", lambda e: self.defiler(-1, "pages"))
        haut.bind("<Next>", lambda e: self.defiler(1, "pages"))

    def suivre(self, etiquette, marge=8):
        """Ce texte revient à la ligne à la largeur de la zone."""
        self.textes = [(w, m) for w, m in self.textes if w.winfo_exists()] + [(etiquette, marge)]
        self.regler()

    def deborde(self):
        return self.contenu.winfo_reqheight() > self.toile.winfo_height() > 1

    def defiler(self, pas, unite):
        if self.deborde():
            self.toile.yview_scroll(pas, unite)

    def haut(self):
        self.toile.yview_moveto(0)

    def regler(self, _evenement=None):
        large, haut = self.toile.winfo_width(), self.toile.winfo_height()
        if large <= 1:
            return
        for w, marge in self.textes:
            if w.winfo_exists():
                w.configure(wraplength=max(200, large - marge))
        self.toile.itemconfigure(self.element, width=large)
        self.toile.configure(scrollregion=(0, 0, large, max(haut, self.contenu.winfo_reqheight())))
        if self.deborde():
            self.barre.grid(row=0, column=1, sticky="ns")
        else:
            self.barre.grid_remove()
            self.haut()


def boutons(barre, gauche=(), droite=()):
    """Une rangée (gauche à gauche, droite[0] tout à droite), empilée en colonne si elle ne tient pas."""
    gauche, droite = list(gauche), list(droite)

    def placer(_evenement=None):
        if not all(b.winfo_exists() for b in gauche + droite):
            return
        large = barre.winfo_width()
        pile = large > 1 and sum(b.winfo_reqwidth() + 8 for b in gauche + droite) > large
        for colonne in range(8):
            barre.columnconfigure(colonne, weight=0)
        if pile:
            barre.columnconfigure(0, weight=1)
            for ligne, b in enumerate(droite + gauche):
                b.grid(row=ligne, column=0, columnspan=1, sticky="ew", padx=4, pady=2)
        else:
            barre.columnconfigure(len(gauche), weight=1)
            for colonne, b in enumerate(gauche):
                b.grid(row=0, column=colonne, sticky="", padx=4, pady=0)
            for rang, b in enumerate(reversed(droite)):
                b.grid(row=0, column=len(gauche) + 1 + rang, sticky="", padx=4, pady=0)
    barre.bind("<Configure>", placer)
    placer()
