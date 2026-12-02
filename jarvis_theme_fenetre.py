# -*- coding: utf-8 -*-
"""Les couleurs de Jarvis pour les petites fenêtres (QR code du Wi-Fi invité, rappel confié à Windows, IA locale) :
le même thème que les Réglages (celui choisi pour le réacteur).
Jarvis 2 : les couleurs viennent de jarvis_theme ; avant, ce module chargeait toute la fenêtre des réglages pour les
connaître. Si quelque chose manque, repli sur la palette violette : une fenêtre ne s'ouvre jamais en erreur à cause du thème."""
import jarvis_theme

DEFAUT = dict(jarvis_theme.DEFAUT)


def couleurs():
    """Un dictionnaire FOND, PANNEAU, PANNEAU2, BORD, SURVOL, ASCENS, OFF, CREUX, ENCRE, ACCENT, TEXTE, DISCRET."""
    try:
        t = jarvis_theme.couleurs()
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
    habiller(fenetre)
    return t


def habiller(fenetre):
    """Jarvis 2 : l'icône de Jarvis (au lieu de la plume de Tk) et la barre de titre sombre de Windows 10/11, comme
    la fenêtre des réglages. Rien ne casse si Windows ou le fichier d'icône ne suivent pas."""
    try:
        import jarvis_config
        icone = jarvis_config.chemin("installateur", "jarvis.ico")
        if hasattr(fenetre, "iconbitmap") and __import__("os").path.exists(icone):
            fenetre.iconbitmap(icone)
    except Exception:
        pass
    try:
        import ctypes
        fenetre.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(fenetre.winfo_id()) or fenetre.winfo_id()
        sombre = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(sombre), ctypes.sizeof(sombre))
    except Exception:
        pass
