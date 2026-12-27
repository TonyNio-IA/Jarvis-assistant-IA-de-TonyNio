# -*- coding: utf-8 -*-
"""2.24 : les guides en images pour relier la maison (Home Assistant) et les télés, une étape par écran.

Le guide explique et ouvre, à la fin, la fenêtre qui existait déjà : il ne cherche rien sur le réseau, n'enregistre rien et
n'envoie aucun ordre. Les dessins sont tracés par Jarvis (aucune image à télécharger). Profil adulte seulement : le guide se
ferme si le profil change. Les libellés de Home Assistant et des télés peuvent varier d'une version à l'autre."""

_fenetre = {"fen": None}
TITRES = {"maison": "La maison connectée, pas à pas", "tele": "Relier une télé, pas à pas"}

# (titre, texte, dessin, légendes du dessin)
_RELIER = ("Donnez la télé à Jarvis",
           "Cliquez sur « Ouvrir la connexion » à la dernière étape. Dans la liste, cliquez sur votre télé (son identifiant commence par "
           "media_player), écrivez sa pièce, par exemple salon, puis « Autoriser » et « Enregistrer ».", "liste", ("media_player • Télé", "salon", "Autoriser"))
_PHRASES = ("C'est prêt : parlez-lui",
            "Dites par exemple :\n• « Allume la télé du salon », « éteins la télé du salon »\n• « Monte le son de la télé », « coupe le son de la télé »\n"
            "• « Mets la télé sur HDMI 2 », « lance Netflix sur la télé », « mets la chaîne 3 »\n\nJarvis fait seulement ce que Home Assistant annonce "
            "pour votre télé, et il vous le dit quand un ordre n'est pas confirmé.", "parole", ("Mets la télé sur HDMI 2",))
_RESEAU = ("Préparez la télé",
           "Allumez la télé et connectez-la à la même box que ce PC (dans les réglages de la télé : Réseau). Il faut aussi Home Assistant, déjà installé "
           "chez vous : c'est lui qui parle à la télé, et Jarvis lui passe vos demandes.", "liaison", ("Jarvis", "Home Assistant", "Télé"))


def _marque(nom, integration, accord, reveil):
    return (_RESEAU,
            (f"Ajoutez la télé {nom} dans Home Assistant",
             "Dans Home Assistant : « Paramètres », puis « Appareils et services », puis « Ajouter une intégration ». Cherchez "
             f"« {integration} » et suivez les questions. Souvent, la télé est déjà proposée en haut de cette page.",
             "navigateur", ("Appareils et services", "Ajouter une intégration", integration)),
            ("Acceptez sur la télé", accord, "accord", ("Autoriser Home Assistant ?", "Autoriser")),
            ("Allumer la télé à distance", reveil, "reveil", ("réveil par le réseau",)),
            _RELIER, _PHRASES)


ETAPES = {
    "maison": (
        ("Ce qu'il vous faut",
         "Home Assistant est un petit boîtier, ou un programme, qui regroupe vos appareils connectés : lampes, prises, volets, télés, y compris Tuya. "
         "Il doit déjà fonctionner chez vous, avec vos appareils dedans. Jarvis lui passe vos demandes.", "liaison", ("Jarvis", "Home Assistant", "Vos appareils")),
        ("Étape 1 : l'adresse",
         "C'est l'adresse que vous tapez dans votre navigateur pour ouvrir Home Assistant, souvent http://homeassistant.local:8123. "
         "Vous l'écrirez dans la case « Serveur ».", "navigateur", ("homeassistant.local:8123", "Vue d'ensemble", "")),
        ("Étape 2 : le jeton",
         "Le jeton est une clé secrète. Le bouton « Créer un jeton » ouvre la bonne page de Home Assistant. Tout en bas, dans « Jetons d'accès de longue "
         "durée », cliquez sur « Créer un jeton », appelez-le Jarvis et copiez le texte affiché. Jarvis le repère tout seul. Ne le donnez à personne.",
         "jeton", ("Jetons d'accès", "Créer un jeton")),
        ("Étape 3 : le test",
         "Cliquez sur « Tester la connexion ». Jarvis lit seulement la liste de vos appareils : rien n'est allumé ni éteint.",
         "test", ("Jarvis", "Home Assistant")),
        ("Étape 4 : vos appareils",
         "Cliquez sur un appareil, écrivez sa pièce, par exemple salon, puis « Autoriser ». Recommencez pour chacun, puis « Enregistrer ». Par sécurité, "
         "ni chauffage, ni serrure, ni alarme. Portes, fenêtres et autres capteurs sont en lecture seule.", "liste", ("light • Lampe", "salon", "Autoriser")),
        ("C'est prêt : parlez-lui",
         "Dites par exemple :\n• « Allume la lampe du salon »\n• « Ferme les volets de la chambre »\n• « Est-ce que la fenêtre du bureau est ouverte ? »\n"
         "• « Quels appareils sont associés ? »", "parole", ("Allume la lampe du salon",))),
    "samsung": _marque("Samsung", "Samsung Smart TV",
                       "La télé affiche une demande d'autorisation. Avec sa télécommande, choisissez « Autoriser ». Rien ne s'affiche ? Sur la télé, regardez dans "
                       "les réglages, « Général », « Gestionnaire de périphériques externes » : la connexion y est peut-être refusée.",
                       "Éteinte, la télé ne répond plus : il faut la réveiller par le réseau. Sur la télé, activez « Mise sous tension avec mobile » (réglages du "
                       "réseau, options avancées). Dans Home Assistant, ajoutez une automatisation « allumage de la télé demandé » qui envoie un réveil "
                       "Wake on LAN. Sans cela, Jarvis sait l'éteindre mais pas l'allumer, et il vous le dit."),
    "lg": _marque("LG", "LG webOS TV",
                  "La télé affiche une demande de connexion. Avec sa télécommande, choisissez « Oui » ou « Accepter ». Rien ne s'affiche ? Éteignez puis rallumez la "
                  "télé, et recommencez l'ajout dans Home Assistant.",
                  "Éteinte, la télé ne répond plus : il faut la réveiller par le réseau. Sur la télé, activez « Allumer avec un mobile » (réglages généraux, "
                  "appareils ou périphériques). Dans Home Assistant, ajoutez une automatisation « allumage de la télé demandé » qui envoie un réveil Wake on LAN. "
                  "Sans cela, Jarvis sait l'éteindre mais pas l'allumer, et il vous le dit."),
    "android": (
        ("Préparez la télé", "Pour une télé Android TV ou Google TV (Sony, Philips, TCL, Xiaomi…), ou le Freebox Player Pop : allumez-la et connectez-la à la même box que ce "
         "PC. Home Assistant n'est pas nécessaire.", "liaison", ("Jarvis", "", "Télé")),
        ("Choisissez-la par son numéro", "Une petite fenêtre s'ouvre et cherche les télés. S'il y en a plusieurs, tapez le numéro écrit devant la bonne, puis Entrée. Un mauvais "
         "numéro ? Elle vous le redemande. Entrée sans rien : tout est annulé.", "numeros", ("Télé du salon", "Télé de la chambre")),
        ("Tapez le code", "La télé affiche un code de 6 caractères. Tapez-le dans la petite fenêtre, puis Entrée. Jarvis ne le garde pas.", "code", ("A1B2C3",)),
        ("C'est prêt : parlez-lui", "Dites par exemple :\n• « Allume la télé », « éteins la télé »\n• « Mets la 3 sur la télé »\n• « Monte le son de la télé »",
         "parole", ("Mets la 3 sur la télé",))),
    "apple": (
        ("Préparez l'Apple TV", "Allumez la télé et l'Apple TV, sur la même box que ce PC. Home Assistant n'est pas nécessaire.", "liaison", ("Jarvis", "", "Apple TV")),
        ("Tapez les codes", "Une petite fenêtre s'ouvre. Un code à 4 chiffres s'affiche sur la télé, deux fois de suite : tapez-le à chaque fois dans la fenêtre, puis Entrée.",
         "code", ("1 2 3 4",)),
        ("C'est prêt : parlez-lui", "Dites par exemple :\n• « Allume l'Apple TV »\n• « Mets l'Apple TV en pause »", "parole", ("Mets l'Apple TV en pause",))),
    "autre": (
        ("Une autre télé", "Jarvis passe par Home Assistant si votre marque y est proposée : dans Home Assistant, « Paramètres », « Appareils et services », « Ajouter une "
         "intégration », puis cherchez la marque.\n\nElle n'y est pas ? Un petit boîtier Android TV ou Google TV branché en HDMI peut se relier directement à Jarvis.",
         "navigateur", ("Appareils et services", "Ajouter une intégration", "marque de la télé")),
        _RELIER, _PHRASES),
}
MARQUES = (("samsung", "Samsung"), ("lg", "LG"), ("android", "Android TV, Google TV ou Freebox Player"), ("apple", "Apple TV"), ("autre", "Une autre marque"))


class Guide:
    """La marche du guide, sans fenêtre. page 0 du guide des télés : le choix de la marque."""

    def __init__(self, sujet="maison", marque=None):
        self.sujet, self.marque, self.i = ("tele" if sujet == "tele" else "maison"), None, 0
        if self.sujet == "tele" and marque in dict(MARQUES):
            self.choisir(marque)

    @property
    def choix(self):
        return self.sujet == "tele" and self.marque is None

    @property
    def etapes(self):
        return () if self.choix else ETAPES[self.marque or "maison"]

    def choisir(self, marque):
        if marque not in dict(MARQUES):
            return False
        self.marque, self.i = marque, 0
        return True

    @property
    def derniere(self):
        return not self.choix and self.i == len(self.etapes) - 1

    def suivant(self):
        if self.choix or self.derniere:
            return False
        self.i += 1
        return True

    def retour(self):
        if self.i:
            self.i -= 1
        elif self.sujet == "tele" and self.marque:
            self.marque = None
        else:
            return False
        return True

    def conclusion(self):
        """(libellé du dernier bouton, ce qu'il ouvre) : « connexion » pour Home Assistant, sinon la phrase d'association existante."""
        if self.marque == "android":
            return "Lancer l'association", "associe la télé"
        if self.marque == "apple":
            return "Lancer l'association", "associe l'apple tv"
        return "Ouvrir la connexion", "connexion"


def dessiner(c, nom, legendes, T, larg, haut):
    """Un dessin simple, à l'échelle de la place donnée (repère de 520 × 170)."""
    c.delete("all")
    k = max(0.3, min(larg / 520, haut / 170))
    dx, dy = (larg - 520 * k) / 2, (haut - 170 * k) / 2
    trait, vif, plein, texte = T["DISCRET"], T["ACCENT"], T["PANNEAU2"], T["TEXTE"]

    def p(*xy):
        return [v * k + (dx if n % 2 == 0 else dy) for n, v in enumerate(xy)]

    def boite(x, y, l, h, bord=trait, fond=plein, e=2):
        c.create_rectangle(*p(x, y, x + l, y + h), outline=bord, fill=fond, width=max(1, e * k))

    def dire(x, y, t, taille=11, couleur=texte, ancre="center", large=0):
        # taille négative : en points d'écran, donc à la même échelle que le dessin
        if t:
            c.create_text(*p(x, y), text=t, fill=couleur, anchor=ancre, font=("Segoe UI Semibold", -max(9, round(taille * k * 1.25))), width=large * k, justify="center")

    def fleche(x1, y1, x2, y2, deux=False):
        c.create_line(*p(x1, y1, x2, y2), fill=vif, width=max(2, 3 * k), arrow="both" if deux else "last", arrowshape=(10 * k, 12 * k, 5 * k))

    def tele(x, y, l=130, h=78, bord=trait):
        boite(x, y, l, h, bord, T["CREUX"], 3)
        c.create_line(*p(x + l / 2, y + h, x + l / 2, y + h + 12), fill=bord, width=max(1, 3 * k))
        c.create_line(*p(x + l / 2 - 24, y + h + 13, x + l / 2 + 24, y + h + 13), fill=bord, width=max(1, 3 * k))

    def pc(x, y):
        tele(x, y, 100, 62)
        c.create_oval(*p(x + 36, y + 17, x + 64, y + 45), outline=vif, width=max(2, 3 * k))

    def maison(x, y):
        c.create_polygon(*p(x, y + 34, x + 45, y, x + 90, y + 34), outline=vif, fill=plein, width=max(1, 2 * k))
        boite(x + 12, y + 34, 66, 44, vif)

    def bouton(x, y, l, t, vise=True):
        boite(x, y, l, 28, vif if vise else trait, vif if vise else plein)
        dire(x + l / 2, y + 14, t, 10, T["ENCRE"] if vise else texte)
        if vise:                                     # la souris, sur le bouton à cliquer
            c.create_polygon(*p(x + l - 12, y + 18, x + l - 12, y + 42, x + l - 6, y + 36, x + l + 4, y + 36), fill=texte, outline=T["FOND"])

    def navigateur(adresse):
        boite(60, 10, 400, 150)
        c.create_line(*p(60, 40, 460, 40), fill=trait)
        for n in range(3):
            c.create_oval(*p(72 + n * 16, 20, 82 + n * 16, 30), fill=trait, outline="")
        boite(130, 15, 310, 20, trait, T["CREUX"], 1)
        dire(140, 25, adresse, 10, vif, "w")
    a, b, d = (tuple(legendes) + ("", "", ""))[:3]
    if nom == "liaison":
        pc(30, 35); dire(80, 130, a)
        if b:
            maison(215, 28); dire(260, 130, b)
            fleche(145, 70, 205, 70); fleche(315, 70, 365, 70)
        else:
            fleche(145, 70, 365, 70)
        tele(375, 30, 120, 70, vif); dire(435, 130, d)
    elif nom == "navigateur":
        navigateur(a if ":" in a else "homeassistant.local:8123")
        dire(80, 62, a if ":" not in a else b, 12, texte, "w")
        if ":" not in a:
            boite(80, 82, 360, 26, trait, T["CREUX"], 1); dire(92, 95, d, 10, trait, "w")
            bouton(260, 118, 180, b)
        else:
            boite(125, 12, 320, 26, vif, "", 3)
            for n in range(4):
                boite(80 + n * 92, 82, 80, 56, trait, T["CREUX"], 1)
    elif nom == "jeton":
        navigateur("…/profile/security"); dire(80, 62, a, 12, texte, "w"); bouton(80, 82, 150, b)
        c.create_oval(*p(300, 84, 334, 118), outline=vif, width=max(2, 5 * k))
        c.create_line(*p(334, 101, 410, 101, 410, 116), fill=vif, width=max(2, 5 * k)); c.create_line(*p(390, 101, 390, 114), fill=vif, width=max(2, 5 * k))
    elif nom == "test":
        pc(60, 35); dire(110, 130, a); maison(370, 28); dire(415, 130, b); fleche(180, 70, 350, 70, True)
        c.create_line(*p(250, 32, 262, 46, 286, 16), fill=vif, width=max(2, 5 * k))
    elif nom == "liste":
        boite(50, 12, 420, 104, trait, T["CREUX"])
        boite(50, 12, 420, 34, vif); dire(64, 29, a, 11, texte, "w"); dire(456, 29, "« " + b + " »", 11, vif, "e")
        for n in (1, 2):
            c.create_line(*p(64, 29 + 34 * n, 260, 29 + 34 * n), fill=trait, width=max(1, 3 * k))
        boite(50, 126, 230, 28, trait, T["CREUX"]); dire(62, 140, b, 11, texte, "w"); bouton(300, 126, 170, d)
    elif nom == "accord":
        tele(120, 6, 280, 136, vif); dire(260, 48, a, 13, texte); bouton(195, 80, 130, b)
    elif nom == "reveil":
        maison(60, 34); tele(350, 30, 120, 70, vif); fleche(165, 70, 335, 70); dire(250, 48, a, 10, vif)
        c.create_arc(*p(393, 48, 427, 82), start=120, extent=300, style="arc", outline=vif, width=max(2, 4 * k)); c.create_line(*p(410, 44, 410, 64), fill=vif, width=max(2, 4 * k))
    elif nom == "numeros":
        boite(70, 10, 380, 150, trait, T["CREUX"])
        dire(90, 38, "1.  " + a, 13, texte, "w"); dire(90, 70, "2.  " + b, 13, vif, "w"); dire(90, 118, "Tapez le numéro :", 12, trait, "w"); boite(250, 102, 44, 32, vif); dire(272, 118, "2", 14, vif)
    elif nom == "code":
        tele(30, 20, 190, 104, vif); dire(125, 72, a, 20, vif); fleche(235, 72, 295, 72)
        boite(310, 30, 180, 90, trait, T["CREUX"]); dire(325, 52, "Code :", 11, trait, "w"); boite(325, 68, 150, 34, vif); dire(400, 85, a, 14, texte)
    elif nom == "parole":
        c.create_oval(*p(60, 40, 150, 130), outline=vif, width=max(2, 6 * k)); c.create_oval(*p(85, 65, 125, 105), outline=vif, width=max(1, 3 * k))
        boite(200, 35, 270, 86, trait); c.create_polygon(*p(201, 68, 175, 84, 201, 96), fill=plein, outline=""); dire(335, 78, "« " + a + " »", 13, texte, "center", 245)


def _association(phrase):
    """Lance l'outil d'association qui existe déjà. Séparé pour être remplacé dans les essais."""
    import jarvis_enfant
    import jarvis_tele
    return jarvis_tele.commande_associer(phrase, jarvis_enfant.actif())


def ouvrir(ui, sujet="maison", marque=None):
    """La fenêtre du guide, par-dessus les réglages (ou par-dessus la fenêtre Home Assistant). None si le profil ne le permet pas."""
    from tkinter import messagebox
    import jarvis_maison_ui
    import jarvis_theme_fenetre
    tk = ui.tk
    try:
        profil = jarvis_maison_ui._profil()
    except Exception:
        messagebox.showwarning("Guide", "Accès indisponible. Un profil adulte actif est nécessaire.", parent=ui.racine)
        return None
    try:
        if _fenetre["fen"] is not None and _fenetre["fen"].winfo_exists():
            _fenetre["fen"].fermer()
    except Exception:
        pass
    g, T = Guide(sujet, marque), jarvis_theme_fenetre.couleurs()
    fen = tk.Toplevel(ui.racine)
    _fenetre["fen"] = fen
    fen.title("Guide • Jarvis")
    fen.configure(bg=T["FOND"])
    try:
        dessous = ui.racine.grab_current()           # la fenêtre Home Assistant, si le guide est ouvert depuis elle
    except Exception:
        dessous = None
    fen.transient(dessous.winfo_toplevel() if dessous else ui.racine)
    larg, haut = min(ui.px(640), fen.winfo_screenwidth() - ui.px(40)), min(ui.px(560), fen.winfo_screenheight() - ui.px(90))
    fen.geometry(f"{larg}x{haut}+{max(0, (fen.winfo_screenwidth() - larg) // 2)}+{max(0, (fen.winfo_screenheight() - haut) // 3)}")
    fen.minsize(min(ui.px(420), larg), min(ui.px(380), haut))
    entete = tk.Label(fen, bg=T["FOND"], fg=T["DISCRET"], font=("Segoe UI", 10), anchor="w")
    entete.pack(fill="x", padx=ui.px(18), pady=(ui.px(12), 0))
    titre = tk.Label(fen, bg=T["FOND"], fg=T["TEXTE"], font=("Segoe UI Semibold", 15), anchor="w", justify="left")
    titre.pack(fill="x", padx=ui.px(18), pady=(ui.px(2), ui.px(6)))
    barre = tk.Frame(fen, bg=T["FOND"])
    barre.pack(side="bottom", fill="x", padx=ui.px(18), pady=ui.px(12))
    points = tk.Canvas(fen, bg=T["FOND"], height=ui.px(14), highlightthickness=0)
    points.pack(side="bottom", fill="x", padx=ui.px(18))
    texte = tk.Label(fen, bg=T["FOND"], fg=T["TEXTE"], font=("Segoe UI", 11), anchor="nw", justify="left")
    dessin = tk.Canvas(fen, bg=T["PANNEAU"], highlightthickness=0, height=ui.px(60))
    corps = tk.Frame(fen, bg=T["FOND"])

    def fermer():
        if fen.winfo_exists():
            fen.grab_release()
            fen.destroy()
        try:
            if dessous and dessous.winfo_exists():
                dessous.grab_set()
        except Exception:
            pass
    fen.fermer = fermer

    def bouton(parent, nom, action, principal=False):
        return tk.Button(parent, text=nom, command=action, font=("Segoe UI Semibold", 10), relief="flat", cursor="hand2", padx=ui.px(12), pady=ui.px(4),
                         bg=T["ACCENT"] if principal else T["PANNEAU2"], fg=T["ENCRE"] if principal else T["TEXTE"], activebackground=T["SURVOL"], activeforeground=T["TEXTE"])

    def peindre(_=None):
        if g.choix or not dessin.winfo_ismapped():
            return
        dessiner(dessin, g.etapes[g.i][2], g.etapes[g.i][3], T, dessin.winfo_width(), dessin.winfo_height())
        points.delete("all")
        n, e = len(g.etapes), ui.px(16)
        for j in range(n):
            x = points.winfo_width() / 2 + (j - (n - 1) / 2) * e
            points.create_oval(x - ui.px(4), ui.px(3), x + ui.px(4), ui.px(11), fill=T["ACCENT"] if j == g.i else T["PANNEAU2"], outline="")

    def conclure():
        ouvre = g.conclusion()[1]
        if not controle():
            return
        if ouvre == "connexion":
            deja = dessous is not None and dessous.winfo_exists()
            fermer()
            if not deja:
                jarvis_maison_ui.ouvrir(ui)
            return
        dit = _association(ouvre)
        fermer()
        if dit:
            messagebox.showinfo("Relier la télé", dit, parent=ui.racine)

    def montrer():
        for w in list(corps.winfo_children()) + list(barre.winfo_children()):
            w.destroy()
        for w in (texte, dessin, corps):
            w.pack_forget()
        points.delete("all")
        if g.choix:
            entete.config(text=TITRES["tele"])
            titre.config(text="Quelle est votre télé ?")
            corps.pack(fill="both", expand=True, padx=ui.px(18))
            for cle, nom in MARQUES:
                bouton(corps, nom, lambda m=cle: (g.choisir(m), montrer())).pack(fill="x", pady=ui.px(4))
            tk.Label(corps, text="Samsung et LG passent par Home Assistant. Ces deux marques n'ont pas encore été essayées sur de vraies télés par le créateur de Jarvis.",
                     bg=T["FOND"], fg=T["DISCRET"], font=("Segoe UI", 10), justify="left", anchor="w", wraplength=larg - ui.px(40)).pack(fill="x", pady=ui.px(8))
        else:
            t, corps_texte = g.etapes[g.i][:2]
            entete.config(text=TITRES[g.sujet] + (" • " + dict(MARQUES)[g.marque] if g.marque else "") + f" • {g.i + 1} sur {len(g.etapes)}")
            titre.config(text=t)
            texte.config(text=corps_texte)
            texte.pack(side="bottom", fill="x", padx=ui.px(18), pady=ui.px(8))
            dessin.pack(fill="both", expand=True, padx=ui.px(18), pady=ui.px(4))
        bouton(barre, "Fermer", fermer).pack(side="left")
        if g.derniere:
            bouton(barre, g.conclusion()[0], conclure, True).pack(side="right")
        elif not g.choix:
            bouton(barre, "Suivant", lambda: (g.suivant(), montrer()), True).pack(side="right")
        if g.i or g.marque:
            bouton(barre, "Retour", lambda: (g.retour(), montrer())).pack(side="right", padx=ui.px(8))
        fen.update_idletasks()
        ajuster()

    def ajuster(_=None):
        for w in (titre, texte):
            w.config(wraplength=max(200, fen.winfo_width() - ui.px(40)))
        peindre()

    def controle():
        try:
            if jarvis_maison_ui._profil() == profil:
                return True
        except Exception:
            pass
        fermer()
        return False

    def surveiller():
        if fen.winfo_exists() and controle():
            fen.after(500, surveiller)

    # À la première ouverture, Windows peut dimensionner le dessin avant de
    # l'afficher. Repeindre dès qu'il devient visible, même à taille constante.
    dessin.bind("<Map>", peindre)
    dessin.bind("<Configure>", peindre)
    fen.bind("<Configure>", lambda e: ajuster() if e.widget is fen else None)
    fen.bind("<Escape>", lambda e: fermer())
    fen.bind("<Right>", lambda e: (g.suivant(), montrer()))
    fen.bind("<Left>", lambda e: (g.retour(), montrer()))
    fen.protocol("WM_DELETE_WINDOW", fermer)
    fen.guide, fen.montrer = g, montrer              # pour les essais
    montrer()
    fen.grab_set()
    fen.focus_set()
    surveiller()
    return fen
