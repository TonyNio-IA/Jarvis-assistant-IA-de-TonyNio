# -*- coding: utf-8 -*-
"""1.82 : fenêtre de discussion au-dessus du réacteur : le clic droit y ouvre Coller / Copier / Couper / Tout effacer
(et plus le menu de Jarvis) ; Ctrl+C et Ctrl+X. Sans fenêtre et sans toucher au vrai presse-papiers."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, types
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
sys.path.insert(0, _RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import pygame
import jarvis_affichage as A
ok = ko = 0


def verif(nom, cond, detail=""):
    global ok, ko
    ok += bool(cond); ko += not cond
    print("OK " if cond else "NON", nom, ("| " + str(detail)) if detail and not cond else "")


presse = {"v": "texte copié ailleurs"}
A._presse_papiers = lambda: presse["v"]
A._copier_presse_papiers = lambda t: presse.update(v=t) or True
A.user32 = types.SimpleNamespace(SetForegroundWindow=lambda h: 1, GetForegroundWindow=lambda: 0)
A._clavier = types.SimpleNamespace(SetFocus=lambda h: 1)
a = A.Affichage.__new__(A.Affichage)
a.s, a.w, a.h, a.hwnd = 1.0, 400, 600, 0
a._saisie, a._menu_ouvert, a._menu_ferme_pos = None, None, None
a._zone_discussion = pygame.Rect(20, 20, 360, 120)
a.src = types.SimpleNamespace(texte_actuel="Il est 14 heures 30.")
a._menu = lambda choix: menus.append(choix)
menus = []

# clic droit dans la fenêtre de discussion : menu d'édition
a._ouvrir_menu((100, 60), "edition")
libelles = [l for c, _, l in a._entrees_menu() if c]
verif("menu d'édition : Coller, Copier, Couper, Tout effacer", libelles[:4] == ["Coller", "Copier", "Couper", "Tout effacer"], libelles)
verif("… et un accès au menu de Jarvis", "Menu de Jarvis…" in libelles)
a._ouvrir_menu((300, 400))
verif("ailleurs : le menu habituel (Réglages…)", "Tous les réglages" in [l for c, _, l in a._entrees_menu() if c])


def choisir(choix):
    a._menu_ouvert["zones"] = [(choix, pygame.Rect(0, 0, 10, 10))]
    a._clic_menu((5, 5))


a._ouvrir_menu((100, 60), "edition"); choisir(20)
verif("Coller : le texte arrive dans la saisie", a._saisie == "texte copié ailleurs", a._saisie)
a._saisie = "quelle heure est-il"
a._ouvrir_menu((100, 60), "edition"); choisir(21)
verif("Copier : ce qui est écrit", presse["v"] == "quelle heure est-il" and a._saisie == "quelle heure est-il")
a._ouvrir_menu((100, 60), "edition"); choisir(22)
verif("Couper : copié puis effacé", presse["v"] == "quelle heure est-il" and a._saisie == "")
a._saisie = None
a._ouvrir_menu((100, 60), "edition"); choisir(21)
verif("Copier sans rien d'écrit : la réponse affichée", presse["v"] == "Il est 14 heures 30.", presse["v"])
a._saisie = "abc"
a._ouvrir_menu((100, 60), "edition"); choisir(23)
verif("Tout effacer", a._saisie == "")
a._ouvrir_menu((100, 60), "edition"); choisir(24)
verif("Menu de Jarvis… : ouvre le menu habituel", a._menu_ouvert and a._menu_ouvert["mode"] == "", a._menu_ouvert)
a._menu_ouvert = None
a._ouvrir_menu((300, 400)); choisir(3)
verif("menu habituel : Réglages toujours là", menus == [3], menus)


# touches
class Ev:
    def __init__(self, key, ctrl=True): self.key, self.mod = key, (pygame.KMOD_CTRL if ctrl else 0)


a._saisie = "bonjour"
a._touche(Ev(pygame.K_c))
verif("Ctrl+C copie ce qui est écrit", presse["v"] == "bonjour" and a._saisie == "bonjour")
a._touche(Ev(pygame.K_x))
verif("Ctrl+X copie et efface", presse["v"] == "bonjour" and a._saisie == "")
presse["v"] = "collé"
a._touche(Ev(pygame.K_v))
verif("Ctrl+V colle toujours", a._saisie == "collé")
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
