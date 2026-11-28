# -*- coding: utf-8 -*-
"""Les couleurs de Jarvis pour les petites fenêtres (QR code du Wi-Fi invité, rappel confié à Windows, IA locale) :
le même thème que les Réglages (celui choisi pour le réacteur), sans rien changer d'autre.
Si quelque chose manque, repli sur la palette violette par défaut : une fenêtre ne s'ouvre jamais en erreur à cause du thème."""

DEFAUT = {"FOND": "#0f0b1a", "PANNEAU": "#171126", "PANNEAU2": "#211a35", "BORD": "#30264b", "SURVOL": "#41346a",
          "ASCENS": "#54458a", "OFF": "#3d3358", "CREUX": "#2d2447", "ENCRE": "#1a1030", "ACCENT": "#a98bff",
          "TEXTE": "#efe9fb", "DISCRET": "#a094c0"}


def couleurs():
    """Un dictionnaire FOND, PANNEAU, PANNEAU2, BORD, SURVOL, ASCENS, OFF, CREUX, ENCRE, ACCENT, TEXTE, DISCRET."""
    try:
        import jarvis_reglages_ui as ui
        ui._poser_theme(ui._nom_theme())
        t = dict(ui._couleurs_ui())
        if all(str(t.get(k, "")).startswith("#") for k in DEFAUT):
            return t
    except Exception:
        pass
    return dict(DEFAUT)


def appliquer(fenetre, t=None):
    """Fond et texte par défaut de la fenêtre : les éléments créés ensuite sans couleur sont lisibles."""
    t = t or couleurs()
    try:
        fenetre.configure(bg=t["FOND"])
        fenetre.option_add("*Foreground", t["TEXTE"])
        fenetre.option_add("*Label.Background", t["FOND"])
        fenetre.option_add("*Frame.Background", t["FOND"])
    except Exception:
        pass
    return t
