# -*- coding: utf-8 -*-
"""Tk et les fils : une image ou une variable Tk ne doit être libérée que par le fil qui l'a créée.

Les fenêtres de Jarvis (réglages, rapports, QR...) tournent chacune dans leur propre fil. Quand le ramasse-miettes
de Python, lancé depuis un AUTRE fil (le réacteur, par exemple), libère une image ou une variable de cette
fenêtre, Tk doit réveiller le fil de la fenêtre pour exécuter la suppression et attend sa réponse : si ce fil est
occupé ou déjà terminé, ça bloque (ou ça affiche « main thread is not in main loop »). C'est ce qui pouvait figer la
fenêtre des réglages, voire Jarvis, qu'il fallait alors relancer.

Ici, une image ou une variable libérée depuis un autre fil est simplement laissée telle quelle (quelques octets,
nettoyés avec la fenêtre) ; libérée depuis son propre fil, rien ne change.
"""
import threading


def securiser():
    try:
        import tkinter
    except Exception:
        return
    if getattr(tkinter, "_jarvis_fils_surs", False):
        return
    tkinter._jarvis_fils_surs = True
    for classe in (tkinter.Image, tkinter.Variable):
        init_origine = classe.__init__
        suppr_origine = getattr(classe, "__del__", None)
        if suppr_origine is None:
            continue

        def init(self, *a, _o=init_origine, **k):
            self._jarvis_fil = threading.get_ident()
            _o(self, *a, **k)

        def suppr(self, _o=suppr_origine):
            fil = getattr(self, "_jarvis_fil", None)
            if fil is not None and fil != threading.get_ident():
                return                      # pas depuis ce fil : on ne réveille pas le fil de la fenêtre
            _o(self)

        classe.__init__ = init
        classe.__del__ = suppr
    _garder_les_interpreteurs(tkinter)


# 01/12/2026 (rapport d'un PC en 1.83 : « the Tcl interpreter is leaked because it was deallocated in a thread other
# than the one it was created », puis arrêt de Jarvis) : une fenêtre fermée (réglages, rapports...) laisse son
# interpréteur Tk ; si le ramasse-miettes le libère plus tard depuis le fil du réacteur, Tk peut faire tomber Jarvis.
# Les interpréteurs créés hors du fil principal sont donc gardés jusqu'à la fin de Jarvis : ils ne sont jamais
# libérés depuis un autre fil (une fenêtre fermée ne pèse presque rien). Les polices Tk suivent la même règle
# que les images et les variables.
_INTERPRETEURS = []


def _garder_les_interpreteurs(tkinter):
    init_tk = tkinter.Tk.__init__

    def init(self, *a, _o=init_tk, **k):
        _o(self, *a, **k)
        if threading.current_thread() is not threading.main_thread():
            _INTERPRETEURS.append(self)

    tkinter.Tk.__init__ = init
    try:
        import tkinter.font as police
        suppr_origine = getattr(police.Font, "__del__", None)
        init_origine = police.Font.__init__
        if suppr_origine is not None:
            def init_p(self, *a, _o=init_origine, **k):
                self._jarvis_fil = threading.get_ident()
                _o(self, *a, **k)

            def suppr_p(self, _o=suppr_origine):
                fil = getattr(self, "_jarvis_fil", None)
                if fil is not None and fil != threading.get_ident():
                    return
                _o(self)
            police.Font.__init__ = init_p
            police.Font.__del__ = suppr_p
    except Exception:
        pass


securiser()
