# -*- coding: utf-8 -*-
"""
JARVIS - fenêtre du QR code (Wi-Fi invité, ou Jarvis sur la tablette).

Lancée par jarvis_freebox.py ou jarvis_tablette.py. Ce qu'il faut coder arrive par l'entrée standard (jamais
dans la ligne de commande ni dans un fichier). Le QR code est dessiné directement à l'écran, sans image
enregistrée. Il suffit de le viser avec l'appareil photo d'un téléphone ou d'une tablette.
Pour la tablette et le téléphone ("etapes": true), des écrans dessinés montrent quoi toucher à chaque étape. 2.24 : un
guide pour chaque appareil ("appareil": tablette, android, iphone, ou telephone quand on ne sait pas lequel), une étape
à la fois ou toutes ensemble. La tablette s'ouvre comme avant, sur ses six étapes.
La fenêtre se ferme toute seule après quelques minutes, d'un clic sur la ligne du bas, ou avec Échap.
"""
import jarvis_tk_sur  # noqa: F401  (images et variables Tk : jamais liberees depuis un autre fil)
import json
import sys
import tkinter as tk

import segno
from segno import helpers

ORANGE = "#ff7a00"          # ce qu'il faut toucher
BLEU = "#1a73e8"


# ---------- Petits outils de dessin (coordonnées en fractions de l'écran du téléphone) ----------

def _arrondi(c, x0, y0, x1, y1, r, **options):
    r = max(1, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    points = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1,
              x0, y1 - r, x0, y0 + r, x0, y0]
    return c.create_polygon(points, smooth=True, **options)


class _Ecran:
    def __init__(self, c, boite, s):
        self.c, self.s = c, s
        self.x0, self.y0, self.x1, self.y1 = boite

    def p(self, fx, fy):
        return self.x0 + fx * (self.x1 - self.x0), self.y0 + fy * (self.y1 - self.y0)

    def police(self, taille, gras=False):
        # en pixels (taille négative) : les dessins sont en pixels, le texte doit suivre la même échelle qu'eux et non
        # celle de Windows une seconde fois, sinon il déborde à 150 % et plus
        return ("Segoe UI", -max(8, round(max(6, int(taille * self.s)) * 4 / 3)), "bold" if gras else "normal")

    def fond(self, couleur):
        self.c.create_rectangle(self.x0, self.y0, self.x1, self.y1, fill=couleur, width=0)

    def bloc(self, fx0, fy0, fx1, fy1, couleur, rayon=4, contour=""):
        (a, b), (c_, d) = self.p(fx0, fy0), self.p(fx1, fy1)
        return _arrondi(self.c, a, b, c_, d, rayon * self.s, fill=couleur, outline=contour)

    def texte(self, fx, fy, texte, taille=8, couleur="#222", gras=False, ancre="center", largeur=0.9):
        x, y = self.p(fx, fy)
        self.c.create_text(x, y, text=texte, font=self.police(taille, gras), fill=couleur, anchor=ancre,
                           width=largeur * (self.x1 - self.x0), justify="center" if ancre == "center" else "left")

    def toucher(self, fx0, fy0, fx1, fy1):
        """Entoure en orange ce qu'il faut toucher, avec un rond pour le doigt."""
        (a, b), (c_, d) = self.p(fx0, fy0), self.p(fx1, fy1)
        m = 3 * self.s
        _arrondi(self.c, a - m, b - m, c_ + m, d + m, 6 * self.s, fill="", outline=ORANGE, width=max(2, int(3 * self.s)))
        r = 8 * self.s
        cx, cy = c_ + r * 0.1, d + r * 0.35
        self.c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=ORANGE, outline="white", width=max(1, int(2 * self.s)))


# ---------- Les écrans dessinés ----------

def _camera(e):
    e.fond("#4a4f57")
    e.bloc(0.22, 0.22, 0.78, 0.56, "white", 2)
    for fx, fy in ((0.27, 0.27), (0.6, 0.27), (0.27, 0.43)):
        e.bloc(fx, fy, fx + 0.12, fy + 0.08, "black", 1)
    for i in range(5):
        e.bloc(0.46 + 0.05 * (i % 3), 0.4 + 0.04 * i, 0.5 + 0.05 * (i % 3), 0.43 + 0.04 * i, "black", 0)
    e.bloc(0.12, 0.72, 0.88, 0.84, "white", 8)
    e.texte(0.5, 0.78, "Ouvrir le lien", 8, "#222", True)
    e.toucher(0.12, 0.72, 0.88, 0.84)


def _avertissement(e, deplie):
    e.fond("white")
    e.bloc(0, 0, 1, 0.08, "#eeeeee", 0)
    e.texte(0.06, 0.04, "https://192.168…", 6, "#c5221f", ancre="w")
    x, y = e.p(0.18, 0.2)
    t = 16 * e.s
    e.c.create_polygon(x - t / 2, y + t * 0.8, x + t / 2, y + t * 0.8, x, y - t * 0.1, fill="#c5221f", outline="")
    e.c.create_text(x, y + t * 0.45, text="!", fill="white", font=e.police(8, True))
    e.texte(0.08, 0.36, "Votre connexion n'est pas privée", 8, "#202124", True, ancre="w", largeur=0.86)
    if not deplie:
        e.texte(0.08, 0.5, "C'est normal : le certificat est fabriqué par Jarvis lui-même.", 6, "#5f6368", ancre="w", largeur=0.86)
        e.texte(0.07, 0.88, "Paramètres avancés", 6, BLEU, True, ancre="w", largeur=0.5)
        e.toucher(0.05, 0.84, 0.57, 0.92)
    else:
        e.texte(0.08, 0.5, "Ce serveur n'a pas pu prouver qu'il est bien 192.168…", 6, "#5f6368", ancre="w", largeur=0.86)
        e.texte(0.08, 0.67, "Continuer vers 192.168… (dangereux)", 6, BLEU, True, ancre="w", largeur=0.84)
        e.toucher(0.05, 0.6, 0.95, 0.74)
    e.bloc(0.62, 0.83, 0.94, 0.93, BLEU, 6)
    e.texte(0.78, 0.88, "Retour", 6, "white", True)


def _page_jarvis(e, laquelle):
    e.fond("#0d1b2a")
    x, y = e.p(0.5, 0.17)
    r = 13 * e.s
    e.c.create_oval(x - r, y - r, x + r, y + r, outline="#4fc3f7", width=max(2, int(3 * e.s)))
    e.texte(0.5, 0.33, "L'application Jarvis", 8, "white", True)
    e.bloc(0.1, 0.48, 0.9, 0.6, "#1e88e5", 6)
    e.texte(0.5, 0.54, "1. Télécharger et installer", 6, "white", True, largeur=0.76)
    e.bloc(0.1, 0.66, 0.9, 0.78, "#1e88e5", 6)
    e.texte(0.5, 0.72, "2. Ouvrir dans l'application", 6, "white", True, largeur=0.76)
    e.texte(0.5, 0.88, "Plus tard", 6, "#9fb3c8")
    if laquelle == 1:
        e.toucher(0.1, 0.48, 0.9, 0.6)
    else:
        e.toucher(0.1, 0.66, 0.9, 0.78)


def _source(e):
    e.fond("white")
    e.texte(0.08, 0.1, "Installer des applis inconnues", 8, "#202124", True, ancre="w", largeur=0.86)
    e.bloc(0.06, 0.3, 0.94, 0.46, "#f1f3f4", 6)
    e.texte(0.1, 0.38, "Autoriser cette source", 7, "#202124", ancre="w", largeur=0.6)
    e.bloc(0.72, 0.34, 0.9, 0.42, "#8ab4f8", 10)
    x, y = e.p(0.85, 0.38)
    r = 6 * e.s
    e.c.create_oval(x - r, y - r, x + r, y + r, fill=BLEU, outline="")
    e.toucher(0.7, 0.33, 0.92, 0.43)
    e.bloc(0.06, 0.62, 0.94, 0.86, "#f8f9fa", 6, contour="#dadce0")
    e.texte(0.5, 0.68, "Installer cette application ?", 6, "#202124", True)
    e.texte(0.72, 0.8, "Installer", 7, BLEU, True)
    e.toucher(0.52, 0.76, 0.92, 0.84)


ETAPES = (
    (_camera, "Vise le code avec l'appareil photo, puis touchez le lien."),
    (lambda e: _avertissement(e, False), "Avertissement de sécurité : touchez « Paramètres avancés »."),
    (lambda e: _avertissement(e, True), "Puis « Continuer vers… (dangereux) ». C'est bien Jarvis."),
    (lambda e: _page_jarvis(e, 1), "Touche « Télécharger et installer »."),
    (_source, "Si Android le demande : « Paramètres », « Autoriser cette source », puis « Installer »."),
    (lambda e: _page_jarvis(e, 2), "Revenez sur la page et touchez « Ouvrir dans l'application »."),
)


# ---------- 2.24 : les écrans du téléphone (Android et iPhone) ----------

def _maison(e, mot="téléphone"):
    """Avant de commencer : le PC allumé, et le téléphone sur le même Wi-Fi."""
    e.fond("#0d1b2a")
    e.bloc(0.12, 0.1, 0.88, 0.36, "#1c2f45", 4, contour="#4fc3f7")
    x, y = e.p(0.5, 0.23)
    r = 11 * e.s
    e.c.create_oval(x - r, y - r, x + r, y + r, outline="#4fc3f7", width=max(2, int(3 * e.s)))
    e.bloc(0.42, 0.36, 0.58, 0.4, "#4fc3f7", 1)
    e.bloc(0.3, 0.4, 0.7, 0.42, "#4fc3f7", 1)
    e.texte(0.5, 0.47, "PC allumé, Jarvis lancé", 6, "white", True)
    x, y = e.p(0.5, 0.65)
    for i in range(1, 4):
        r = 8 * e.s * i
        e.c.create_arc(x - r, y - r, x + r, y + r, start=45, extent=90, style="arc", outline=ORANGE, width=max(2, int(3 * e.s)))
    r = 3 * e.s
    e.c.create_oval(x - r, y - r, x + r, y + r, fill=ORANGE, outline="")
    e.texte(0.5, 0.75, "Même Wi-Fi", 7, ORANGE, True)
    e.texte(0.5, 0.88, f"{mot.capitalize()} sur le Wi-Fi de la maison", 6, "white", True, largeur=0.84)


def _bienvenue(e):
    e.fond("#0d1b2a")
    e.bloc(0.06, 0.14, 0.94, 0.86, "#101b29", 6, contour="#2b3f55")
    e.texte(0.5, 0.24, "Bienvenue sur Jarvis", 8, "#ff5fb7", True, largeur=0.8)
    for fy, l in ((0.36, 0.8), (0.41, 0.74), (0.46, 0.78), (0.51, 0.5)):
        e.bloc(0.5 - l / 2, fy, 0.5 + l / 2, fy + 0.018, "#3a4f66", 1)
    e.bloc(0.12, 0.64, 0.88, 0.76, "#ff2e97", 6)
    e.texte(0.5, 0.7, "J'ai compris", 7, "#05090e", True)
    e.toucher(0.12, 0.64, 0.88, 0.76)


def _pret(e, voix):
    e.fond("#0a121b")
    e.bloc(0.08, 0.05, 0.42, 0.12, "#16243a", 8)
    e.texte(0.25, 0.085, "Alex", 6, "white", True)
    e.texte(0.5, 0.2, "EN VEILLE", 6, "#ff5fb7", True)
    x, y = e.p(0.5, 0.42)
    for r, coul in ((30, "#9d4dff"), (23, "#ff8c42"), (9, "#ff2e97")):
        r *= e.s
        e.c.create_oval(x - r, y - r, x + r, y + r, outline=coul, width=max(2, int(3 * e.s)))
    e.toucher(0.24, 0.27, 0.76, 0.57)
    e.texte(0.5, 0.71, "Dis « Jarvis »" if voix else "Appuie et parle", 7, "white", True)
    e.bloc(0.07, 0.82, 0.93, 0.92, "#16243a", 10)
    e.texte(0.13, 0.87, "Ou écris ici…", 6, "#8ea3b8", ancre="w", largeur=0.6)


def _safari_alerte(e, deplie):
    e.fond("white")
    e.bloc(0, 0, 1, 0.08, "#f2f2f7", 0)
    e.texte(0.5, 0.04, "192.168…", 6, "#c5221f")
    e.texte(0.08, 0.19, "Cette connexion n'est pas privée", 8, "#1c1c1e", True, ancre="w", largeur=0.86)
    if not deplie:
        e.texte(0.08, 0.38, "C'est normal : le certificat est fabriqué par Jarvis lui-même.", 6, "#6e6e73", ancre="w", largeur=0.86)
        e.texte(0.08, 0.6, "Afficher les détails", 7, "#007aff", True, ancre="w", largeur=0.84)
        e.toucher(0.05, 0.55, 0.86, 0.65)
        e.bloc(0.08, 0.74, 0.92, 0.84, "#007aff", 6)
        e.texte(0.5, 0.79, "Revenir en arrière", 6, "white", True)
    else:
        for fy in (0.34, 0.39, 0.44, 0.49):
            e.bloc(0.08, fy, 0.9, fy + 0.016, "#d1d1d6", 1)
        e.texte(0.08, 0.61, "visiter ce site web", 7, "#007aff", True, ancre="w", largeur=0.84)
        e.toucher(0.05, 0.56, 0.86, 0.66)
        e.texte(0.08, 0.8, "Puis confirmer « Visiter le site web ».", 6, "#6e6e73", ancre="w", largeur=0.84)


def _fleche_partage(e, fx, fy, couleur):
    x, y = e.p(fx, fy)
    u = 5 * e.s
    ep = max(1, int(1.6 * e.s))
    e.c.create_line(x - u * 0.5, y - u * 0.2, x - u, y - u * 0.2, x - u, y + u * 1.3, x + u, y + u * 1.3, x + u, y - u * 0.2, x + u * 0.5, y - u * 0.2,
                    fill=couleur, width=ep)
    e.c.create_line(x, y + u * 0.6, x, y - u * 1.3, fill=couleur, width=ep)
    e.c.create_line(x - u * 0.55, y - u * 0.75, x, y - u * 1.35, x + u * 0.55, y - u * 0.75, fill=couleur, width=ep)


def _partager(e):
    e.fond("#0a121b")
    x, y = e.p(0.5, 0.36)
    for r, coul in ((26, "#9d4dff"), (18, "#ff8c42"), (7, "#ff2e97")):
        r *= e.s
        e.c.create_oval(x - r, y - r, x + r, y + r, outline=coul, width=max(2, int(3 * e.s)))
    e.texte(0.5, 0.66, "Partager", 7, ORANGE, True)
    e.bloc(0, 0.8, 1, 1, "#f2f2f7", 0)
    _fleche_partage(e, 0.5, 0.89, "#007aff")
    for fx, t in ((0.14, "‹"), (0.86, "•••")):
        e.texte(fx, 0.89, t, 9, "#007aff", True)
    e.toucher(0.38, 0.83, 0.62, 0.96)


def _sur_accueil(e):
    e.fond("#e5e5ea")
    e.bloc(0.05, 0.1, 0.95, 0.9, "white", 8)
    for fy, t in ((0.2, "Copier"), (0.33, "Ajouter aux favoris"), (0.46, "Rechercher")):
        e.texte(0.12, fy, t, 6, "#8e8e93", ancre="w", largeur=0.7)
        e.c.create_line(*e.p(0.1, fy + 0.065), *e.p(0.9, fy + 0.065), fill="#e5e5ea")
    e.texte(0.12, 0.62, "Sur l'écran d'accueil", 7, "#1c1c1e", True, ancre="w", largeur=0.64)
    e.bloc(0.78, 0.59, 0.88, 0.65, "white", 2, contour="#1c1c1e")
    e.texte(0.83, 0.62, "+", 7, "#1c1c1e", True)
    e.toucher(0.08, 0.56, 0.92, 0.68)


def _ajouter(e):
    e.fond("#f2f2f7")
    e.texte(0.05, 0.08, "Annuler", 6, "#007aff", ancre="w", largeur=0.35)
    e.texte(0.8, 0.08, "Ajouter", 7, "#007aff", True)
    e.toucher(0.63, 0.04, 0.95, 0.12)
    e.bloc(0.08, 0.24, 0.92, 0.44, "white", 6)
    e.bloc(0.13, 0.28, 0.33, 0.4, "#05090e", 5)
    x, y = e.p(0.23, 0.34)
    r = 7 * e.s
    e.c.create_oval(x - r, y - r, x + r, y + r, outline="#4ff2dc", width=max(2, int(2 * e.s)))
    e.texte(0.4, 0.34, "Jarvis", 8, "#1c1c1e", True, ancre="w", largeur=0.5)


def _code(e):
    e.fond("#0d1b2a")
    e.texte(0.5, 0.13, "Choisis ton code à 4 chiffres", 7, "#ff5fb7", True, largeur=0.84)
    for i in range(4):
        x, y = e.p(0.29 + 0.14 * i, 0.27)
        r = 4 * e.s
        e.c.create_oval(x - r, y - r, x + r, y + r, outline="#ff2e97", fill="#ff2e97" if i < 2 else "", width=max(1, int(1.5 * e.s)))
    for i in range(9):
        fx, fy = 0.13 + 0.26 * (i % 3), 0.38 + 0.16 * (i // 3)
        e.bloc(fx, fy, fx + 0.22, fy + 0.13, "#16243a", 5, contour="#2b3f55")
        e.texte(fx + 0.11, fy + 0.065, str(i + 1), 8, "white", True)


# (dessin, où agir, quoi faire). Verbes à l'infinitif : la même phrase convient si Jarvis tutoie ou vouvoie.
_AVANT = (_maison, "Sur le PC et le téléphone", "Vérifier que le téléphone est sur le Wi-Fi de la maison. Jarvis est déjà installé dessus ? Ouvrir son icône suffit.")
_VISER = (_camera, "Sur le téléphone", "Ouvrir l'appareil photo, viser le QR code à gauche, puis toucher le lien qui apparaît.")
_PROFIL = (_code, "Sur le téléphone", "Un adulte choisit son code à 4 chiffres. Un enfant touche « Changer de profil », puis son prénom.")
GUIDES = {
    "android": (
        _AVANT, _VISER,
        (lambda e: _avertissement(e, False), "Sur le téléphone", "L'avertissement est normal : c'est bien Jarvis. Toucher « Paramètres avancés »."),
        (lambda e: _avertissement(e, True), "Sur le téléphone", "Toucher « Continuer vers… »."),
        (_bienvenue, "Sur le téléphone", "Toucher « J'ai compris »."),
        (lambda e: _page_jarvis(e, 1), "Sur le téléphone", "Toucher « Télécharger et installer »."),
        (_source, "Sur le téléphone", "Si Android le demande : autoriser cette source, puis « Installer »."),
        (lambda e: _page_jarvis(e, 2), "Sur le téléphone", "Revenir sur la page et toucher « Ouvrir dans l'application »."),
        _PROFIL,
        (lambda e: _pret(e, True), "Pour vérifier", "Dire « Jarvis », attendre le bip, puis « quelle heure est-il ? ». Il répond : c'est prêt. Ensuite, ouvrir l'icône Jarvis suffit."),
    ),
    "iphone": (
        _AVANT, _VISER,
        (lambda e: _safari_alerte(e, False), "Sur l'iPhone, dans Safari", "L'avertissement est normal : c'est bien Jarvis. Toucher « Afficher les détails »."),
        (lambda e: _safari_alerte(e, True), "Sur l'iPhone, dans Safari", "Toucher le lien « visiter ce site web » en bas du texte, puis confirmer."),
        (_bienvenue, "Sur l'iPhone", "Toucher « J'ai compris »."),
        (_partager, "Sur l'iPhone, dans Safari", "Toucher Partager. S'il n'est pas visible, toucher d'abord « ••• »."),
        (_sur_accueil, "Sur l'iPhone", "Faire défiler, puis toucher « Sur l'écran d'accueil »."),
        (_ajouter, "Sur l'iPhone", "Toucher « Ajouter », puis ouvrir la nouvelle icône Jarvis."),
        _PROFIL,
        (lambda e: _pret(e, False), "Pour vérifier", "Toucher le rond, autoriser le micro, puis demander l'heure. Sur iPhone, il faut toucher le rond à chaque fois : Jarvis n'écoute pas tout seul."),
    ),
    "tablette": tuple((dessin, "Sur la tablette", legende) for dessin, legende in ETAPES),
}
AIDE = (
    ("La page ne s'ouvre pas", "Le téléphone est-il sur le Wi-Fi de la maison, et non en 4G ou sur le réseau invité ? Le PC est-il allumé et éveillé, avec Jarvis lancé ?"),
    ("Windows pose une question", "Si une fenêtre d'autorisation s'affiche sur le PC, répondre Oui : elle laisse le téléphone joindre Jarvis."),
    ("« N'est plus relié »", "Demander un nouveau QR code à Jarvis, puis le viser."),
    ("L'icône de l'iPhone reste vide", "Rouvrir la page dans Safari avec le QR code, puis accepter de nouveau l'avertissement."),
    ("Le micro ne marche pas", "Autoriser le micro quand le téléphone le demande. En attendant, on peut écrire à Jarvis."),
    ("Loin de la maison", "Ce QR code marche à la maison. Ailleurs, il ne suffit pas à lui seul."),
)


_THEME = {}


def _T():
    """Les couleurs du thème de Jarvis (calculées une fois)."""
    if not _THEME:
        import jarvis_theme_fenetre
        _THEME.update(jarvis_theme_fenetre.couleurs())
    return _THEME


def _dessiner(parent, dessin, s):
    """Un écran de téléphone dessiné, dans son cadre noir."""
    largeur, hauteur = int(130 * s), int(220 * s)
    c = tk.Canvas(parent, width=largeur + 8, height=hauteur + 8, bg=_T()["FOND"], highlightthickness=0)
    _arrondi(c, 4, 4, largeur + 4, hauteur + 4, 16 * s, fill="#202124", outline="")
    dessin(_Ecran(c, (4 + 7 * s, 4 + 16 * s, largeur + 4 - 7 * s, hauteur + 4 - 16 * s), s))
    return c


def _etapes(parent, s, etapes=ETAPES):
    grille = tk.Frame(parent, bg=_T()["FOND"])
    largeur = int(130 * s)
    for i, (dessin, legende) in enumerate(etapes):
        case = tk.Frame(grille, bg=_T()["FOND"])
        case.grid(row=i // 3, column=i % 3, padx=int(8 * s), pady=int(6 * s), sticky="n")
        _dessiner(case, dessin, s).pack()
        legende = legende.replace("« ", "« ").replace(" »", " »")     # pas de guillemet seul en début de ligne
        tk.Label(case, text=f"{i + 1}. {legende}", font=("Segoe UI", -round(max(8, int(10 * s)) * 4 / 3)), bg=_T()["FOND"], fg=_T()["TEXTE"],
                 wraplength=largeur + 20, justify="center").pack(pady=(2, 0))
    return grille


def _insecable(texte):
    return texte.replace("« ", "«\u00a0").replace(" »", "\u00a0»").replace(" ?", "\u00a0?").replace(" :", "\u00a0:")


class _Guide:
    """2.24 : à droite du QR code, le guide de l'appareil. `replacer` redonne sa taille à la fenêtre après un changement."""
    NOMS = (("android", "Téléphone Android"), ("iphone", "iPhone"), ("tablette", "Tablette"))

    def __init__(self, parent, s, appareil, replacer, fermer):
        self.s, self.replacer, self.fermer = s, replacer, fermer
        self.appareil = appareil if appareil in GUIDES else None          # « telephone » : on demande lequel
        self.toutes, self.aide, self.i = self.appareil == "tablette", False, 0
        self.cadre = tk.Frame(parent, bg=_T()["FOND"])
        self.dessiner()

    def police(self, taille, gras=False):
        return ("Segoe UI", -round(max(9, int(taille * self.s)) * 4 / 3), "bold" if gras else "normal")

    def bouton(self, parent, texte, action, fort=False, actif=True):
        t = _T()
        b = tk.Button(parent, text=texte, command=action, font=self.police(9, True), padx=int(9 * self.s), pady=int(4 * self.s), bd=0,
                      bg=t["ACCENT"] if fort else t["PANNEAU2"], fg=t["FOND"] if fort else t["TEXTE"],
                      activebackground=t["SURVOL"], activeforeground=t["TEXTE"], state="normal" if actif else "disabled")
        return b

    def aller(self, **k):
        for nom, valeur in k.items():
            setattr(self, nom, valeur)
        self.i = max(0, min(self.i, len(GUIDES[self.appareil]) - 1)) if self.appareil else 0
        self.dessiner()
        self.replacer()

    def pas(self, sens):
        if self.appareil and not self.toutes and not self.aide:
            self.aller(i=self.i + sens)

    def dessiner(self):
        for w in self.cadre.winfo_children():
            w.destroy()
        t, s, large = _T(), self.s, int(3 * (146 * self.s + 16))
        tk.Frame(self.cadre, bg=t["FOND"], width=large + 16, height=1).pack()      # largeur fixe : les boutons ne bougent pas d'une étape à l'autre
        choix = tk.Frame(self.cadre, bg=t["FOND"])
        choix.pack(anchor="w", padx=8, pady=(0, int(6 * s)))
        for cle, nom in self.NOMS:
            self.bouton(choix, nom, lambda c=cle: self.aller(appareil=c, i=0, aide=False, toutes=c == "tablette"), fort=cle == self.appareil).pack(side="left", padx=(0, 6))
        if self.appareil is None:
            tk.Label(self.cadre, text="Quel téléphone ?", font=self.police(14, True), bg=t["FOND"], fg=ORANGE).pack(anchor="w", padx=8, pady=(int(10 * s), 4))
            tk.Label(self.cadre, text=_insecable("Choisir au-dessus « Téléphone Android » (Samsung, Xiaomi, Google…) ou « iPhone » : les étapes dessinées s'affichent une par une."),
                     font=self.police(10), bg=t["FOND"], fg=t["TEXTE"], wraplength=large, justify="left").pack(anchor="w", padx=8)
            _dessiner(self.cadre, _maison, s * 1.25).pack(pady=int(8 * s))
            return
        if self.aide:
            tk.Label(self.cadre, text="Ça ne marche pas ?", font=self.police(14, True), bg=t["FOND"], fg=ORANGE).pack(anchor="w", padx=8)
            for titre, texte in AIDE:
                tk.Label(self.cadre, text=_insecable(titre), font=self.police(10, True), bg=t["FOND"], fg=t["TEXTE"], wraplength=large, justify="left").pack(
                    anchor="w", padx=8, pady=(int(6 * s), 0))
                tk.Label(self.cadre, text=_insecable(texte), font=self.police(10), bg=t["FOND"], fg=t["DISCRET"], wraplength=large, justify="left").pack(anchor="w", padx=8)
        elif self.toutes:
            ou = {"tablette": "la tablette", "iphone": "l'iPhone"}.get(self.appareil, "le téléphone")
            tk.Label(self.cadre, text=f"Sur {ou}, touchez ce qui est entouré en orange :" if self.appareil == "tablette" else f"Sur {ou}, toucher ce qui est entouré en orange :",
                     font=("Segoe UI", 12, "bold"), bg=t["FOND"], fg=ORANGE, wraplength=large, justify="left").pack(anchor="w", padx=8)
            _etapes(self.cadre, s, [(d, l) for d, _ou, l in GUIDES[self.appareil]]).pack()
        else:
            etapes = GUIDES[self.appareil]
            dessin, ou, legende = etapes[self.i]
            tk.Label(self.cadre, text=f"Étape {self.i + 1} sur {len(etapes)}  ·  {ou}", font=self.police(12, True), bg=t["FOND"], fg=ORANGE,
                     wraplength=large, justify="left").pack(anchor="w", padx=8)
            # quatre lignes réservées : la fenêtre ne change pas de taille d'une étape à l'autre
            tk.Label(self.cadre, text=_insecable(legende), font=self.police(11), bg=t["FOND"], fg=t["TEXTE"], wraplength=large, justify="left", anchor="nw",
                     height=4).pack(fill="x", padx=8, pady=(2, 0))
            _dessiner(self.cadre, dessin, s * 1.25).pack()
            barre = tk.Frame(self.cadre, bg=t["FOND"])
            barre.pack(pady=(int(6 * s), 0))
            self.bouton(barre, "Précédent", lambda: self.pas(-1), actif=self.i > 0).pack(side="left", padx=4)
            fin = self.i == len(etapes) - 1
            self.bouton(barre, "Terminé" if fin else "Suivant", self.fermer if fin else lambda: self.pas(1), fort=True).pack(side="left", padx=4)
        bas = tk.Frame(self.cadre, bg=t["FOND"])
        bas.pack(pady=(int(6 * s), 0))
        if self.aide:
            self.bouton(bas, "Revenir aux étapes", lambda: self.aller(aide=False), fort=True).pack(side="left", padx=4)
        else:
            self.bouton(bas, "Une étape à la fois" if self.toutes else "Voir toutes les étapes", lambda: self.aller(toutes=not self.toutes)).pack(side="left", padx=4)
            self.bouton(bas, "Ça ne marche pas ?", lambda: self.aller(aide=True)).pack(side="left", padx=4)


def _capturer(fen, chemin):
    try:
        import subprocess
        fen.update()
        x, y, l, h = fen.winfo_rootx(), fen.winfo_rooty(), fen.winfo_width(), fen.winfo_height()
        script = ("Add-Type -AssemblyName System.Drawing; "
                  "Add-Type -Name D -Namespace W -MemberDefinition '[DllImport(\"user32.dll\")] public static extern bool SetProcessDPIAware();'; "
                  "[void][W.D]::SetProcessDPIAware(); $e = [Drawing.Graphics]::FromHwnd([IntPtr]::Zero); $k = $e.DpiX / 96; "
                  f"$b = New-Object Drawing.Bitmap ([int]({l}*$k)),([int]({h}*$k)); $g = [Drawing.Graphics]::FromImage($b); "
                  f"$g.CopyFromScreen([int]({x}*$k),[int]({y}*$k),0,0,$b.Size); $b.Save('{chemin}')")
        subprocess.run(["powershell", "-NoProfile", "-Command", script], timeout=30,
                       creationflags=0x08000000)          # sans fenêtre noire qui clignote
    finally:
        fen.destroy()


def main():
    donnees = json.loads(sys.stdin.read() or "{}")
    reseau, cle = donnees.get("reseau", ""), donnees.get("cle", "")
    adresse = donnees.get("adresse", "")          # autre usage : une adresse à ouvrir (Jarvis sur la tablette)
    minutes = max(1, min(int(donnees.get("minutes", 5)), 30))
    if adresse:
        qr = segno.make(adresse, error="m")
    elif reseau and cle:
        qr = helpers.make_wifi(ssid=reseau, password=cle, security="WPA", hidden=False)
    else:
        return
    matrice = list(qr.matrix_iter(border=4))
    titre = donnees.get("titre") or "Wi-Fi invité"
    avec_etapes = bool(adresse and donnees.get("etapes"))

    fen = tk.Tk()
    fen.title(titre)
    import jarvis_theme_fenetre
    _THEME.clear()
    jarvis_theme_fenetre.appliquer(fen, _T())
    entete_prisme = jarvis_theme_fenetre.bandeau(fen, _T(), "J A R V I S    /    QR CODE")
    fen.attributes("-topmost", True)
    fen.resizable(False, False)
    hauteur_ecran, largeur_ecran = fen.winfo_screenheight(), fen.winfo_screenwidth()
    part = 0.36 if avec_etapes else 0.4
    case = max(4, min(14, int(hauteur_ecran * part / len(matrice))))     # assez grand pour un téléphone, sans déborder
    taille = case * len(matrice)

    # Le contenu est dans une zone qui défile : sur un petit écran (ou avec la mise à l'échelle de Windows), la
    # fenêtre ne dépasse jamais l'écran et on atteint tout à la molette.
    toile_fen = tk.Canvas(fen, bg=_T()["FOND"], highlightthickness=0)
    import jarvis_fenetre_adaptee as A
    ascenseur = A.ascenseur(fen, _T(), toile_fen.yview)
    toile_fen.configure(yscrollcommand=ascenseur.set)
    toile_fen.pack(side="left", fill="both", expand=True)
    hote = tk.Frame(toile_fen, bg=_T()["FOND"])
    fen_hote = toile_fen.create_window((0, 0), window=hote, anchor="n")

    def regler(_e=None):
        lt, ht = toile_fen.winfo_width(), toile_fen.winfo_height()
        besoin_h = hote.winfo_reqheight()
        toile_fen.coords(fen_hote, lt // 2, 0)
        toile_fen.itemconfigure(fen_hote, width=max(lt, hote.winfo_reqwidth()), height=max(ht, besoin_h))
        toile_fen.configure(scrollregion=(0, 0, lt, max(ht, besoin_h)))
    toile_fen.bind("<Configure>", regler)
    hote.bind("<Configure>", regler)
    fen.bind("<MouseWheel>", lambda e: toile_fen.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units"))

    tk.Label(hote, text=titre, font=("Segoe UI", 22, "bold"), bg=_T()["FOND"], wraplength=max(300, largeur_ecran - 80),
             justify="center").pack(pady=(16, 4))
    corps = tk.Frame(hote, bg=_T()["FOND"])
    corps.pack(padx=12)
    gauche = tk.Frame(corps, bg=_T()["FOND"])
    gauche.pack(side="left", anchor="n")
    tk.Label(gauche, text=donnees.get("texte") or "Vise ce code avec l'appareil photo du téléphone", font=("Segoe UI", 12),
             bg=_T()["FOND"], fg=_T()["DISCRET"], wraplength=max(360, taille + 20)).pack()
    toile = tk.Canvas(gauche, width=taille, height=taille, bg="white", highlightthickness=0)
    toile.pack(padx=12, pady=12)
    for y, ligne in enumerate(matrice):
        for x, noir in enumerate(ligne):
            if noir:
                toile.create_rectangle(x * case, y * case, (x + 1) * case, (y + 1) * case, fill="black", width=0)
    if adresse:                                   # l'adresse contient une clé : elle n'est pas écrite en clair
        for ligne in donnees.get("lignes") or []:
            tk.Label(gauche, text=str(ligne), font=("Segoe UI", 12), bg=_T()["FOND"], anchor="w", justify="left",
                     wraplength=max(360, taille + 20)).pack(fill="x", padx=12)
    else:
        tk.Label(gauche, text=f"Réseau : {reseau}", font=("Segoe UI", 13), bg=_T()["FOND"]).pack()
        tk.Label(gauche, text=f"Mot de passe : {cle}", font=("Consolas", 15, "bold"), bg=_T()["FOND"]).pack(pady=(2, 6))
    if avec_etapes:
        # Les écrans suivent la taille disponible, sans descendre sous 1,15 (en dessous, leurs textes se chevauchent) : la fenêtre défile
        s = max(1.15, min(1.15 * A.echelle(fen), (hauteur_ecran * 0.88 - 230) / 660, (largeur_ecran - taille - 160) / 520))
        droite = tk.Frame(corps, bg=_T()["FOND"])
        droite.pack(side="left", anchor="n", padx=(12, 0))
    pied = tk.Label(hote, text=f"Se ferme tout seul dans {minutes} minute{'s' if minutes > 1 else ''} (ou clique "
                    + ("ici)." if avec_etapes else "dessus)."), font=("Segoe UI", 9), bg=_T()["FOND"], fg=_T()["DISCRET"])
    pied.pack(pady=(4, 14))

    def placer():
        """La taille de la fenêtre, d'après son contenu : jamais plus grande que l'écran, et ce qui dépasse défile."""
        for colonne in (gauche, droite) if avec_etapes else ():
            colonne.pack_configure(side="left", anchor="n", padx=(12, 0) if colonne is droite else 0)
        fen.update_idletasks()
        if avec_etapes and hote.winfo_reqwidth() > largeur_ecran * 0.95:      # trop large : les écrans passent sous le code
            for colonne in (gauche, droite):
                colonne.pack_configure(side="top", anchor="center", padx=0)
            fen.update_idletasks()
        largeur = min(hote.winfo_reqwidth(), int(largeur_ecran * 0.95))
        haut = min(hote.winfo_reqheight()+entete_prisme.winfo_reqheight(), int(hauteur_ecran * 0.88))           # (la barre des tâches prend de la place)
        if haut < hote.winfo_reqheight() + entete_prisme.winfo_reqheight():
            ascenseur.pack(side="right", fill="y", before=toile_fen)
            largeur = min(largeur + ascenseur.winfo_reqwidth(), int(largeur_ecran * 0.95))
        else:
            ascenseur.pack_forget()
            toile_fen.yview_moveto(0)
        fen.geometry(f"{largeur}x{haut}+{max(0, (largeur_ecran - largeur) // 2)}+{max(0, (hauteur_ecran - haut) // 3)}")

    if avec_etapes:                               # des boutons à toucher : seule la ligne du bas ferme, un clic à côté ne perd pas le code
        guide = _Guide(droite, s, donnees.get("appareil") or "tablette", placer, fen.destroy)
        guide.cadre.pack()
        pied.bind("<Button-1>", lambda e: fen.destroy())
        fen.bind("<Left>", lambda e: guide.pas(-1))
        fen.bind("<Right>", lambda e: guide.pas(1))
    else:
        fen.bind("<Button-1>", lambda e: None if e.widget is ascenseur else fen.destroy())      # faire défiler ne ferme pas
    placer()
    fen.bind("<Escape>", lambda e: fen.destroy())
    fen.after(minutes * 60 * 1000, fen.destroy)
    fen.lift()
    fen.focus_force()
    if "--capture" in sys.argv:                   # essais : une image de la fenêtre, puis on ferme
        fen.after(1500, lambda: _capturer(fen, sys.argv[sys.argv.index("--capture") + 1]))
    fen.mainloop()


if __name__ == "__main__":
    main()
