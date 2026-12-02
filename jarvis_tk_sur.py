# -*- coding: utf-8 -*-
"""Tk et les fils : une image, une variable ou une police Tk ne doit être libérée que par le fil qui l'a créée.

Les fenêtres de Jarvis (réglages, rapports, QR...) tournent dans leur propre fil. Si le ramasse-miettes, lancé
depuis un AUTRE fil (le réacteur), libère un objet Tk de cette fenêtre, Tk réveille le fil de la fenêtre et attend :
si ce fil est occupé ou terminé, ça bloque (« main thread is not in main loop »), voire ça fait tomber Jarvis.
Ici, un objet libéré depuis un autre fil est laissé tel quel (quelques octets, nettoyés avec la fenêtre), et les
interpréteurs Tk créés hors du fil principal sont gardés jusqu'à la fin de Jarvis (rapport d'un PC en 1.83).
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


def _garder_les_interpreteurs(tkinter):
    init_origine = tkinter.Tk.__init__

    def init(self, *a, **k):
        init_origine(self, *a, **k)
        if threading.current_thread() is not threading.main_thread():
            _INTERPRETEURS.append(self)

    tkinter.Tk.__init__ = init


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
    _garder_les_interpreteurs(tkinter)


securiser()
