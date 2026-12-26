# -*- coding: utf-8 -*-
"""
JARVIS 2.14 - la page « ❤️ Soutenir Jarvis » des Réglages (maquette 2 validée par TonyNio le 16/12/2026).

Chargée seulement quand on ouvre l'onglet (rien au démarrage de Jarvis) : texte du créateur, carte de don aux angles
arrondis (QR code fait sur ce PC, bouton PayPal, « Copier le lien »), signature avec le logo de TonyNio, et le réglage
des suggestions. Deux colonnes si la place le permet, sinon la carte passe sous le texte ; tous les textes passent à
la ligne (jamais tronqués), à toutes les échelles de Windows. Aucun réseau : PayPal ne s'ouvre que sur un clic.
"""
import base64
import io
import math
import os

import jarvis_reglages_ui as R
import jarvis_soutien

TITRE = "Ensemble, faisons évoluer Jarvis"
ACCROCHE = "Jarvis est gratuit et le restera."
PARAGRAPHES = (
    "Je développe Jarvis avec passion et avec l'ambition de rendre l'intelligence artificielle accessible à tous.",
    "Chaque nouvelle version représente de nombreuses heures de recherche, de développement, de tests et de corrections.",
    "Votre soutien me permettra d'accélérer son développement, de financer de nouveaux outils, d'améliorer ses "
    "performances et de concrétiser des fonctionnalités toujours plus ambitieuses.",
    "Plus le projet sera soutenu, plus je pourrai investir dans son avenir et le faire évoluer rapidement.",
    "Chaque contribution, même d'un euro, participe à cette aventure. Il n'y a aucune obligation et chacun est libre "
    "de donner ce qu'il souhaite.")
ELAN = "Ensemble, allons encore plus loin."
MERCI = "Merci pour votre confiance et votre soutien."
ROUGE = "#ff3b5c"
PAYPAL, PAYPAL_SURVOL = "#0070ba", "#005ea6"
MODULES_QR = 33                        # QR version 3 (29 modules) + 2 modules de marge de chaque côté
LOGO = ("docs", "tonynio_logo.png")


# ---------------------------------------------------------------- couleurs
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _melange(a, b, x):
    ca, cb = _rgb(a), _rgb(b)
    x = max(0.0, min(1.0, x))
    return "#%02x%02x%02x" % tuple(int(round(ca[i] + (cb[i] - ca[i]) * x)) for i in range(3))


def _lum(h):
    def lin(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(v) for v in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def lisible(fg, bg, mini=4.5):
    """La couleur voulue, éclaircie (ou foncée sur fond clair) juste assez pour être bien lisible sur ce fond."""
    cible = "#ffffff" if _lum(bg) < 0.4 else "#000000"
    x, c = 0.0, fg
    while contraste(c, bg) < mini and x < 1.0:
        x += 0.04
        c = _melange(fg, cible, x)
    return c


# ---------------------------------------------------------------- images lissées (pygame, avec transparence)
_IMG = {}


def _png(surface):
    import pygame
    import tkinter as tk
    tampon = io.BytesIO()
    pygame.image.save(surface, tampon, "x.png")
    return tk.PhotoImage(data=base64.b64encode(tampon.getvalue()))


def image_vivante(img, interp=None):
    """2.16 : vrai si cette image Tk existe encore dans l'interpréteur Tk actuel.
    Une image fabriquée pour une fenêtre de réglages FERMÉE appartient à son ancien interpréteur : la réutiliser dans la
    fenêtre suivante donnait « image "pyimage1" does not exist » (reproduit : 1re ouverture puis réouverture)."""
    try:
        it = interp if interp is not None else _interpreteur()
        return it is not None and img.tk is it and str(img) in it.call("image", "names")
    except Exception:
        return False


def _interpreteur():
    """L'interpréteur Tk de la fenêtre de ce fil (2.23 : plus celui d'une autre fenêtre de Jarvis ouverte en même temps)."""
    import jarvis_tk_sur
    r = jarvis_tk_sur.racine()
    return r.tk if r is not None else None


def vider_images():
    """Oublie toutes les images gardées (appelé à l'ouverture et à la fermeture des réglages)."""
    _IMG.clear()


def _garder(cle, fabrique):
    it = _interpreteur()
    cle = (cle, id(it))                      # une image par fenêtre : jamais celle d'une autre
    img = _IMG.get(cle)
    if img is None or not image_vivante(img, it):
        if len(_IMG) > 300:
            _IMG.clear()
        img = _IMG[cle] = fabrique()
    return img


def image_coeur(taille, couleur):
    taille = max(6, int(taille))

    def fabrique():
        import pygame
        ss = 4
        t = taille * ss
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        pts = []
        for i in range(160):
            a = 2 * math.pi * i / 160
            x = 16 * math.sin(a) ** 3
            y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
            pts.append((t / 2 + x * t / 34, t / 2 - (y + 2.5) * t / 34))
        pygame.draw.polygon(s, _rgb(couleur) + (255,), pts)
        reflet = pygame.Surface((t, t), pygame.SRCALPHA)
        pygame.draw.ellipse(reflet, (255, 255, 255, 70), (t * 0.22, t * 0.2, t * 0.2, t * 0.14))
        s.blit(reflet, (0, 0))
        return _png(pygame.transform.smoothscale(s, (taille, taille)))
    return _garder(("coeur", taille, couleur), fabrique)


def image_arrondi(w, h, rayon, couleur, bord=None):
    w, h, rayon = max(2, int(w)), max(2, int(h)), max(1, int(rayon))

    def fabrique():
        import pygame
        ss = 3
        s = pygame.Surface((w * ss, h * ss), pygame.SRCALPHA)
        if bord:
            pygame.draw.rect(s, _rgb(bord) + (255,), (0, 0, w * ss, h * ss), border_radius=rayon * ss)
            pygame.draw.rect(s, _rgb(couleur) + (255,), (ss, ss, w * ss - 2 * ss, h * ss - 2 * ss),
                             border_radius=max(1, rayon * ss - ss))
        else:
            pygame.draw.rect(s, _rgb(couleur) + (255,), (0, 0, w * ss, h * ss), border_radius=rayon * ss)
        petit = pygame.transform.smoothscale(s, (w, h))
        b = 1 if bord else 0
        dedans = rayon + b                       # la réduction décale la couleur d'un niveau : fond exact au centre
        if w > 2 * dedans and h > 2 * b:
            petit.fill(_rgb(couleur) + (255,), (dedans, b, w - 2 * dedans, h - 2 * b))
        if h > 2 * dedans and w > 2 * b:
            petit.fill(_rgb(couleur) + (255,), (b, dedans, w - 2 * b, h - 2 * dedans))
        return _png(petit)
    return _garder(("arrondi", w, h, rayon, couleur, bord), fabrique)


def image_rond(d, couleur, couleur2):
    d = max(8, int(d))

    def fabrique():
        import pygame
        ss = 4
        s = pygame.Surface((d * ss, d * ss), pygame.SRCALPHA)
        for i in range(d * ss // 2, 0, -1):
            c = _rgb(_melange(couleur, couleur2, 1 - i / (d * ss / 2)))
            pygame.draw.circle(s, c + (255,), (d * ss // 2, d * ss // 2), i)
        return _png(pygame.transform.smoothscale(s, (d, d)))
    return _garder(("rond", d, couleur, couleur2), fabrique)


def image_logo(d):
    """Le logo de TonyNio (docs/tonynio_logo.png, rond), à la taille voulue ; None s'il manque."""
    d = max(8, int(d))

    def fabrique():
        import pygame
        import jarvis_config
        chemin = jarvis_config.chemin(*LOGO)
        if not os.path.exists(chemin):
            return None
        img = pygame.image.load(chemin)
        try:
            img = img.convert_alpha() if pygame.display.get_surface() else img
        except Exception:
            pass
        return _png(pygame.transform.smoothscale(img, (d, d)))
    try:
        return _garder(("logo", d), fabrique)
    except Exception as erreur:
        print("Soutien (logo) :", erreur)
        return None


def qr_png(echelle):
    """Le QR code du lien de soutien, fait sur ce PC (segno, sans Internet), en PNG noir sur blanc."""
    import segno
    tampon = io.BytesIO()
    segno.make(jarvis_soutien.LIEN_SOUTIEN, error="m").save(tampon, kind="png", scale=echelle, border=2,
                                                             dark="#000000", light="#ffffff")
    return tampon.getvalue()


def image_qr(echelle):
    import tkinter as tk
    return _garder(("qr", echelle, jarvis_soutien.LIEN_SOUTIEN),
                   lambda: tk.PhotoImage(data=base64.b64encode(qr_png(echelle))))


# ---------------------------------------------------------------- éléments
def police_qui_tient(police, mots, largeur):
    """La police, réduite si besoin pour que le mot le plus long tienne sur une ligne (jamais de mot coupé)."""
    import tkinter.font as tkfont
    f = tkfont.Font(font=police)
    famille, taille, poids = f.actual("family"), f.actual("size"), f.actual("weight")
    while taille > 7 and mots and max(f.measure(m) for m in mots) > largeur:
        taille -= 1
        f.configure(size=taille)
    return (famille, taille, "bold") if poids == "bold" else (famille, taille)


def envelopper(etiquette, conteneur, retrait=0):
    """Retour à la ligne automatique selon la largeur réelle du conteneur."""
    police0 = etiquette.cget("font")
    mots = (etiquette.cget("text") or "").split()

    def maj(_ev=None):
        largeur = conteneur.winfo_width() - retrait - 8
        if largeur > 20:
            largeur = largeur // 4 * 4
            try:
                if int(float(etiquette.cget("wraplength") or 0)) != largeur:
                    etiquette.configure(wraplength=largeur, font=police_qui_tient(police0, mots, largeur))
            except Exception:
                pass
    conteneur.bind("<Configure>", maj, add="+")
    etiquette.configure(wraplength=200)


def _classes():
    import tkinter as tk

    class Carte(tk.Canvas):
        """Une carte aux angles arrondis (lisses) ; sa hauteur suit son contenu."""
        def __init__(self, parent, fond_parent, fond, bord, rayon, marge):
            super().__init__(parent, bg=fond_parent, highlightthickness=0, bd=0, width=1, height=600)
            self.fond, self.bord, self.rayon, self.marge = fond, bord, rayon, int(marge)
            self.interieur = tk.Frame(self, bg=fond)
            self.fen = self.create_window(self.marge, self.marge, window=self.interieur, anchor="nw")
            self._vu = None
            self.bind("<Configure>", self._taille)
            self.interieur.bind("<Configure>", self._contenu)

        def _taille(self, ev):
            self.itemconfigure(self.fen, width=max(1, ev.width - 2 * self.marge))
            self._dessiner()

        def _contenu(self, _ev=None):
            h = self.interieur.winfo_reqheight() + 2 * self.marge
            if int(float(self.cget("height"))) != h:
                self.configure(height=h)
            self._dessiner()

        def _dessiner(self):
            w, h = self.winfo_width(), int(float(self.cget("height")))
            if w < 4 or (w, h) == self._vu:
                return
            self._vu = (w, h)
            self._img = image_arrondi(w, h, self.rayon, self.fond, self.bord)
            self.delete("fond")
            self.create_image(0, 0, image=self._img, anchor="nw", tags="fond")
            self.tag_lower("fond")

    class Bouton(tk.Canvas):
        """Bouton arrondi, avec un léger effet au survol (couleur plus profonde et un halo) ; le texte passe à la
        ligne si la place manque (jamais tronqué)."""
        def __init__(self, parent, fond_parent, texte, fond, survol, encre, police, commande, px, coeur=None, bord=None,
                     halo=None):
            super().__init__(parent, bg=fond_parent, highlightthickness=0, bd=0, width=1, height=px(40),
                             cursor="hand2", takefocus=1)
            self.texte, self.fond, self.survol, self.encre, self.police = texte, fond, survol, encre, police
            self.commande, self.px, self.coeur, self.bord, self.halo = commande, px, coeur, bord, halo
            self.fond_parent = fond_parent
            self.dessus = False
            self._vu = None
            self.bind("<Configure>", lambda ev: self._dessiner())
            self.bind("<Enter>", lambda ev: self._survol(True))
            self.bind("<Leave>", lambda ev: self._survol(False))
            self.bind("<Button-1>", lambda ev: self.commande())
            self.bind("<Return>", lambda ev: self.commande())
            self.bind("<space>", lambda ev: self.commande())

        def changer(self, texte):
            self.texte = texte
            self._vu = None
            self._dessiner()

        def _survol(self, oui):
            self.dessus = oui
            self._vu = None
            self._dessiner()

        def _dessiner(self):
            w = self.winfo_width()
            if w < 10:
                return
            px = self.px
            ico = px(17) if self.coeur else 0
            ecart = px(8) if self.coeur else 0
            cle = (w, self.texte, self.dessus)
            if cle == self._vu:
                return
            self._vu = cle
            self.delete("all")
            place = max(40, w - px(24) - ico - ecart)
            t = self.create_text(0, 0, text=self.texte, font=police_qui_tient(self.police, self.texte.split(), place),
                                 fill=self.encre, anchor="nw", justify="center", width=place)
            x0, y0, x1, y1 = self.bbox(t)
            tw, th = x1 - x0, y1 - y0
            h = max(px(42), th + px(22))
            if int(float(self.cget("height"))) != h:
                self.configure(height=h)
            if self.dessus and self.halo:          # le survol : un halo doux autour, et la couleur s'approfondit
                self._halo = image_arrondi(w, h, px(12), _melange(self.fond_parent, self.halo, 0.45))
                self.create_image(0, 0, image=self._halo, anchor="nw")
                self._img = image_arrondi(w - 4, h - 4, px(10), self.survol, self.bord)
                self.create_image(2, 2, image=self._img, anchor="nw")
            else:
                self._img = image_arrondi(w, h, px(10), self.survol if self.dessus else self.fond, self.bord)
                self.create_image(0, 0, image=self._img, anchor="nw")
            x = (w - (tw + ico + ecart)) / 2
            if self.coeur:
                self._coeur = image_coeur(ico, self.coeur)
                self.create_image(x, h / 2, image=self._coeur, anchor="w")
                x += ico + ecart
            self.coords(t, x, (h - th) / 2)
            self.tag_raise(t)

    return Carte, Bouton


# ---------------------------------------------------------------- la page
def page_soutien(ui):
    import tkinter as tk
    import tkinter.font as tkfont
    Carte, Bouton = _classes()
    px = ui.px
    ui.vider()
    c = {n: getattr(R, n) for n in ("PANNEAU", "PANNEAU2", "TEXTE", "DISCRET", "BORD", "FOND")}
    accent = ui.accent["c"] if isinstance(getattr(ui, "accent", None), dict) else R.ACCENT
    fond_page = c["PANNEAU"]
    texte_page = lisible(c["TEXTE"], fond_page, 7)
    discret_page = lisible(_melange(c["DISCRET"], c["TEXTE"], 0.35), fond_page, 4.5)
    accent_clair = lisible(_melange(accent, "#ffffff", 0.35), fond_page, 4.5)
    racine_page = tk.Frame(ui.page, bg=fond_page)
    racine_page.pack(fill="both", expand=True, padx=px(22), pady=(px(18), px(22)))
    etat = {"disposition": None}
    ui.soutien_etat = etat                         # (pour les essais : la disposition choisie)

    # en-tête : grand cœur + titre + accroche
    entete = tk.Frame(racine_page, bg=fond_page)
    entete.pack(fill="x")
    ligne_titre = tk.Frame(entete, bg=fond_page)
    ligne_titre.pack(fill="x")
    tk.Label(ligne_titre, image=image_coeur(px(34), ROUGE), bg=fond_page).grid(row=0, column=0, sticky="nw",
                                                                             pady=(px(4), 0))
    titre = tk.Label(ligne_titre, text=TITRE, font=("Segoe UI Semibold", 19), bg=fond_page, fg=texte_page,
                     anchor="w", justify="left")
    titre.grid(row=0, column=1, sticky="w", padx=(px(12), 0))
    ligne_titre.columnconfigure(1, weight=1)
    envelopper(titre, ligne_titre, px(34) + px(12) + 4)
    accroche = tk.Label(entete, text=ACCROCHE, font=("Segoe UI Semibold", 12), bg=fond_page, fg=accent_clair,
                        anchor="w", justify="left")
    accroche.pack(fill="x", pady=(px(6), 0))
    envelopper(accroche, entete)
    tk.Frame(racine_page, bg=c["BORD"], height=1).pack(fill="x", pady=(px(16), px(18)))

    # corps : le texte et la carte de don, côte à côte ou l'un sous l'autre
    corps = tk.Frame(racine_page, bg=fond_page)
    corps.pack(fill="x")
    col_texte = tk.Frame(corps, bg=fond_page)
    for para in PARAGRAPHES:
        et = tk.Label(col_texte, text=para, font=("Segoe UI", 10), bg=fond_page, fg=texte_page, anchor="w",
                      justify="left")
        et.pack(fill="x", pady=(0, px(10)))
        envelopper(et, col_texte)
    elan = tk.Label(col_texte, text=ELAN, font=("Segoe UI Semibold", 11), bg=fond_page, fg=texte_page, anchor="w",
                    justify="left")
    elan.pack(fill="x", pady=(px(2), px(6)))
    envelopper(elan, col_texte)
    merci = tk.Label(col_texte, text=MERCI + "  ", image=image_coeur(px(16), ROUGE), compound="right",
                     font=("Segoe UI", 10), bg=fond_page, fg=texte_page, anchor="w", justify="left")
    merci.pack(anchor="w", pady=(0, px(16)))
    envelopper(merci, col_texte, px(24))

    # la signature, mise en valeur (logo de TonyNio, sinon un badge « TN »)
    fond_sig = _melange(fond_page, accent, 0.10)
    sig = Carte(col_texte, fond_page, fond_sig, _melange(fond_sig, accent, 0.35), px(14), px(14))
    sig.pack(fill="x")
    ligne = tk.Frame(sig.interieur, bg=fond_sig)
    ligne.pack(fill="x")
    d = px(48)
    badge = tk.Canvas(ligne, width=d, height=d, bg=fond_sig, highlightthickness=0)
    badge.pack(side="left")
    logo = image_logo(d)
    if logo is not None:
        badge.create_image(0, 0, image=logo, anchor="nw")
    else:
        badge.create_image(0, 0, image=image_rond(d, _melange(accent, "#000000", 0.25),
                                                  _melange(accent, "#ffffff", 0.25)), anchor="nw")
        badge.create_text(d / 2, d / 2, text="TN", fill="#ffffff", font=("Segoe UI Semibold", 13))
    noms = tk.Frame(ligne, bg=fond_sig)
    noms.pack(side="left", fill="x", expand=True, padx=(px(12), 0))
    nom_sig = lisible(_melange(accent, "#ffffff", 0.45), fond_sig, 4.5)
    tk.Label(noms, text="TonyNio", font=("Segoe UI Semibold", 16), bg=fond_sig, fg=nom_sig, anchor="w").pack(fill="x")
    role = lisible(_melange(c["DISCRET"], c["TEXTE"], 0.4), fond_sig, 4.5)
    et_role = tk.Label(noms, text="Créateur de Jarvis", font=("Segoe UI", 10), bg=fond_sig, fg=role, anchor="w",
                       justify="left")
    et_role.pack(fill="x")
    envelopper(et_role, noms)
    police_nom = tkfont.Font(font=("Segoe UI Semibold", 16))

    def ranger_signature(_ev=None):
        """Pas assez de place à côté du logo : le nom passe dessous (jamais coupé)."""
        dessous = ligne.winfo_width() < d + px(12) + police_nom.measure("TonyNio") + 12
        if dessous != getattr(ranger_signature, "dessous", None):
            ranger_signature.dessous = dessous
            badge.pack_forget()
            noms.pack_forget()
            if dessous:
                badge.pack(side="top", anchor="w")
                noms.pack(side="top", fill="x", pady=(px(8), 0))
            else:
                badge.pack(side="left")
                noms.pack(side="left", fill="x", expand=True, padx=(px(12), 0))
    ligne.bind("<Configure>", ranger_signature, add="+")

    # la carte de don
    fond_carte = _melange(c["PANNEAU2"], accent, 0.07)
    carte = Carte(corps, fond_page, fond_carte, _melange(fond_carte, accent, 0.30), px(18), px(20))
    dedans = carte.interieur
    texte_carte = lisible(c["TEXTE"], fond_carte, 7)
    discret_carte = lisible(_melange(c["DISCRET"], c["TEXTE"], 0.4), fond_carte, 4.5)
    t = tk.Label(dedans, text="Faire un don", font=("Segoe UI Semibold", 13), bg=fond_carte, fg=texte_carte,
                 justify="center")
    t.pack(fill="x")
    envelopper(t, dedans)
    petit = jarvis_soutien.enfant()                # un enfant (ou un profil non reconnu) : ni QR code, ni PayPal
    ui.soutien_enfant = petit
    if petit:
        et = tk.Label(dedans, text="Les dons sont réservés aux adultes. Si vous voulez aider Jarvis, demandez à un adulte.",
                      font=("Segoe UI", 10), bg=fond_carte, fg=texte_carte, justify="center")
        et.pack(fill="x", pady=(px(12), 0))
        envelopper(et, dedans)
        cadre_qr, qr_etat = None, {}
    else:
        cadre_qr = tk.Canvas(dedans, width=10, height=10, bg=fond_carte, highlightthickness=0)
        cadre_qr.pack(pady=(px(12), px(6)))
        qr_etat = {"ech": None}
        sc = max(1.0, px(100) / 100)

        def maj_qr(_ev=None, largeur=None):
            """QR net (pixels entiers), un peu réduit, jamais plus large que la carte."""
            largeur = largeur or dedans.winfo_width()
            if largeur < 40:
                return
            bord = px(8)
            ech = max(2, min(max(3, int(3.5 * sc)), (largeur - 2 * bord) // MODULES_QR))
            if ech == qr_etat["ech"]:
                return
            qr_etat["ech"] = ech
            tuile = MODULES_QR * ech + 2 * bord
            cadre_qr.configure(width=tuile, height=tuile)
            cadre_qr.delete("all")
            cadre_qr._tuile = image_arrondi(tuile, tuile, px(12), "#ffffff")
            cadre_qr.create_image(0, 0, image=cadre_qr._tuile, anchor="nw")
            cadre_qr.create_image(tuile / 2, tuile / 2, image=image_qr(ech))
        maj_qr(largeur=10 ** 4)
        dedans.bind("<Configure>", maj_qr, add="+")
        et = tk.Label(dedans, text="Scannez avec votre téléphone", font=("Segoe UI", 9), bg=fond_carte, fg=discret_carte,
                      justify="center")
        et.pack(fill="x", pady=(0, px(14)))
        envelopper(et, dedans)

        def paypal():
            try:
                jarvis_soutien.ouvrir_paypal()
            except Exception as erreur:
                print("Soutien (PayPal) :", erreur)
        Bouton(dedans, fond_carte, "Faire un don avec PayPal", PAYPAL, PAYPAL_SURVOL, "#ffffff",
               ("Segoe UI Semibold", 11), paypal, px, coeur="#ffffff", halo=PAYPAL).pack(fill="x")
        fond_copier = _melange(fond_carte, c["TEXTE"], 0.08)
        copier = Bouton(dedans, fond_carte, "Copier le lien", fond_copier, _melange(fond_carte, c["TEXTE"], 0.16),
                        lisible(c["TEXTE"], fond_copier, 7), ("Segoe UI", 10), lambda: None, px,
                        bord=_melange(fond_carte, c["TEXTE"], 0.22))

        def copier_lien():
            try:
                ui.racine.clipboard_clear()
                ui.racine.clipboard_append(jarvis_soutien.LIEN_SOUTIEN)
                copier.changer("Lien copié ✓")
                ui.racine.after(2000, lambda: copier.winfo_exists() and copier.changer("Copier le lien"))
            except Exception as erreur:
                print("Soutien (copie du lien) :", erreur)
        copier.commande = copier_lien
        copier.pack(fill="x", pady=(px(8), 0))
        lien = tk.Label(dedans, text=jarvis_soutien.LIEN_SOUTIEN.replace("https://", ""), font=("Segoe UI", 10),
                        bg=fond_carte, fg=lisible(_melange(accent, "#ffffff", 0.4), fond_carte, 4.5), justify="center")
        lien.pack(fill="x", pady=(px(6), 0))
        envelopper(lien, dedans)
        tk.Frame(dedans, bg=_melange(fond_carte, c["TEXTE"], 0.15), height=1).pack(fill="x", pady=px(14))
        n1 = tk.Label(dedans, text="Montant libre, même 1 €.", font=("Segoe UI Semibold", 10), bg=fond_carte,
                      fg=texte_carte, justify="center")
        n1.pack(fill="x")
        envelopper(n1, dedans)
        n2 = tk.Label(dedans, text="Le paiement se fait directement sur PayPal. Jarvis ne voit et ne garde aucune donnée "
                                   "bancaire.", font=("Segoe UI", 9), bg=fond_carte, fg=discret_carte, justify="center")
        n2.pack(fill="x", pady=(px(4), 0))
        envelopper(n2, dedans)

    def disposer(largeur):
        """Deux colonnes si la place le permet, sinon la carte de don passe sous le texte."""
        if largeur < 50:
            return
        seuil = px(600)
        large = largeur >= seuil + (px(12) if etat["disposition"] == "etroit" else 0)
        if etat["disposition"] == "large" and largeur >= seuil - px(12):
            large = True
        voulu = "large" if large else "etroit"
        largeur_carte = int(max(px(280), min(px(350), largeur * 0.42)))
        cle = (voulu, largeur_carte if large else min(largeur, px(440)))
        if cle == etat.get("cle"):
            return
        etat.update(cle=cle, disposition=voulu)
        col_texte.grid_forget()
        carte.grid_forget()
        for i in range(2):
            corps.columnconfigure(i, weight=0, minsize=0)
        corps.columnconfigure(0, weight=1)
        if large:
            corps.columnconfigure(1, minsize=largeur_carte)
            carte.configure(width=1)
            col_texte.grid(row=0, column=0, sticky="new", padx=(0, px(24)))
            carte.grid(row=0, column=1, sticky="new")
        else:
            carte.configure(width=cle[1])
            col_texte.grid(row=0, column=0, sticky="new")
            carte.grid(row=1, column=0, sticky="n", pady=(px(22), 0))
    corps.bind("<Configure>", lambda ev: disposer(ev.width), add="+")
    racine_page.bind("<Configure>", lambda ev: disposer(corps.winfo_width()), add="+")
    corps.after_idle(lambda: disposer(corps.winfo_width() if corps.winfo_width() > 50 else ui.page.winfo_width()))

    # le réglage des suggestions (une carte ordinaire des Réglages) : pas pour un enfant (c'est le réglage du foyer)
    ui.soutien_widgets = {"carte": carte, "cadre_qr": cadre_qr, "dedans": dedans, "corps": corps,
                          "col_texte": col_texte, "qr": qr_etat}
    if petit:
        return
    ui.section("Suggestions de soutien")
    cadre = ui.ligne()
    tk.Label(cadre, text="Afficher de temps en temps les suggestions de soutien (bandeau et voix)", bg=c["PANNEAU2"],
             fg=c["TEXTE"], font=R.POLICE, justify="left", anchor="w").pack(side="left", padx=12, pady=9)

    def changer(v):
        R.regler("soutien_suggestions", bool(v))
        jarvis_soutien._memo.clear()
    ui.interrupteur(cadre, jarvis_soutien.suggestions_actives(), changer).pack(side="right", padx=12, pady=8)
    note = tk.Label(ui.page, text=R.AIDES.get("soutien_suggestions", ""), bg=fond_page, fg=discret_page,
                    font=R.POLICE, justify="left", anchor="w")
    note.pack(fill="x", padx=px(24), pady=(px(2), px(14)))
    envelopper(note, ui.page, px(48))
    ui.soutien_widgets = {"carte": carte, "cadre_qr": cadre_qr, "dedans": dedans, "corps": corps,
                          "col_texte": col_texte, "qr": qr_etat}
