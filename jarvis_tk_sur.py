# -*- coding: utf-8 -*-
"""Tk et les fils : une image, une variable ou une police Tk ne doit être libérée que par le fil qui l'a créée.

Les fenêtres de Jarvis (réglages, rapports, QR...) tournent dans leur propre fil. Si le ramasse-miettes, lancé
depuis un AUTRE fil (le réacteur), libère un objet Tk de cette fenêtre, Tk réveille le fil de la fenêtre et attend :
si ce fil est occupé ou terminé, ça bloque (« main thread is not in main loop »), voire ça fait tomber Jarvis.
Ici, un objet libéré depuis un autre fil est laissé tel quel (quelques octets, nettoyés avec la fenêtre), et les
interpréteurs Tk créés hors du fil principal sont gardés jusqu'à la fin de Jarvis (rapport d'un PC en 1.83).

2.23 (n° 272) : Tk n'a qu'UNE fenêtre « par défaut » pour tout le programme. Avec « Trois petites questions » ou « Signaler
un problème » déjà ouverte, les images des réglages partaient dans cette autre fenêtre (« image pyimage2 does not exist »)
et les réglages ne s'ouvraient pas. Chaque fil a maintenant la sienne.
"""
import threading

_INTERPRETEURS = []


def _proteger_liberation(classe):
    """Retient le fil de création ; ignore une libération demandée depuis un autre fil."""
    init_origine, suppr_origine = classe.__init__, getattr(classe, "__del__", None)
    if suppr_origine is None:
        return

    def init(self, *a, **k):
        self._jarvis_fil = threading.get_ident()
        init_origine(self, *a, **k)

    def suppr(self):
        fil = getattr(self, "_jarvis_fil", None)
        if fil is None or fil == threading.get_ident():
            suppr_origine(self)

    classe.__init__, classe.__del__ = init, suppr


def _nom_pour_windows():
    """2.23 (n° 123) : sans ce nom, la barre des tâches montre le logo de Python."""
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("TonyNio.Jarvis2")
    except Exception:
        pass


def _icone_de_jarvis(tkinter):
    import os
    icone = os.path.join(os.path.dirname(os.path.abspath(__file__)), "installateur", "jarvis.ico")
    init_origine = tkinter.Tk.__init__

    def init(self, *a, **k):
        init_origine(self, *a, **k)
        try:
            if os.path.exists(icone):
                self.iconbitmap(default=icone)
        except Exception:
            pass

    tkinter.Tk.__init__ = init


def _garder_les_interpreteurs(tkinter):
    init_origine = tkinter.Tk.__init__

    def init(self, *a, **k):
        init_origine(self, *a, **k)
        if threading.current_thread() is not threading.main_thread():
            _INTERPRETEURS.append(self)

    tkinter.Tk.__init__ = init


def _une_fenetre_par_fil(tkinter):
    if not (hasattr(tkinter.Tk, "destroy") and hasattr(tkinter, "_get_default_root")):
        return                                    # Tk remplacé (essais sans fenêtre) : rien à séparer
    local = threading.local()
    init_origine, fin_origine, defaut_origine = tkinter.Tk.__init__, tkinter.Tk.destroy, tkinter._get_default_root

    def init(self, *a, **k):
        init_origine(self, *a, **k)
        local.racine = self

    def fin(self):
        if getattr(local, "racine", None) is self:
            local.racine = None
        fin_origine(self)

    def defaut(what=None):
        return getattr(local, "racine", None) or defaut_origine(what)

    tkinter.Tk.__init__, tkinter.Tk.destroy, tkinter._get_default_root = init, fin, defaut
    tkinter._jarvis_racine = lambda: getattr(local, "racine", None) or tkinter._default_root


def racine():
    """La fenêtre principale de ce fil (sinon celle du programme), ou None. Ne crée jamais de fenêtre."""
    import tkinter
    return getattr(tkinter, "_jarvis_racine", lambda: tkinter._default_root)()


def securiser():
    try:
        import tkinter
        import tkinter.font
    except Exception:
        return
    if getattr(tkinter, "_jarvis_fils_surs", False):
        return
    tkinter._jarvis_fils_surs = True
    for classe in (tkinter.Image, tkinter.Variable, tkinter.font.Font):
        _proteger_liberation(classe)
    _nom_pour_windows()
    _garder_les_interpreteurs(tkinter)
    _icone_de_jarvis(tkinter)
    _une_fenetre_par_fil(tkinter)


securiser()
