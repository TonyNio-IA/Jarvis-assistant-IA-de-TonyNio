"""
JARVIS - affichage rapide du réacteur (60 images par seconde).

Même visuel que l'ancien affichage, mais dessiné avec pygame, beaucoup plus
rapide : environ 5 ms par image au lieu de 37. Le réacteur peut donc tourner
à 60 images par seconde quand Jarvis est actif.

Autour du réacteur, une couronne de graduations réagit au vrai son : le spectre de
ta voix quand Jarvis écoute, celui de sa voix quand il répond. Une onde part du cœur
à chaque réveil, et un léger halo lumineux entoure les filaments.

Au-dessus du réacteur, la fenêtre de discussion : ce que tu dis s'y écrit au fur et à mesure, puis la
réponse de Jarvis le remplace. Un clic dedans et tu peux écrire ta demande au clavier (Entrée l'envoie).
Sous le réacteur, le panneau affiche l'état de Jarvis, l'heure et des jauges :
processeur, mémoire, carte graphique, réseau (et température si le PC la fournit).

En veille, le réacteur se fait discret : il rétrécit, la fenêtre de discussion et le panneau disparaissent
(il reste les jauges). Il reprend sa taille dès que Jarvis t'entend, ou quand tu passes la souris dessus.
Un minuteur ou un rappel en attente se lit sur la couronne (elle se vide peu à peu) et dans le panneau.
Au lancement, le réacteur se forme ; à l'arrêt ou au redémarrage, il se referme.
"""

import ctypes
import ctypes.wintypes
import math
import json
import os
import random
import re
import threading
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np


def _mode_jeu_actif():
    """2.04 : vrai pendant le mode jeu (déjà chargé par Jarvis ; sinon, jamais)."""
    m = __import__("sys").modules.get("jarvis_mode_jeu")
    try:
        return bool(m is not None and m.actif())
    except Exception:
        return False
import pygame

import jarvis_claude
import jarvis_transparence
import jarvis_systeme
import jarvis_famille
import jarvis_vigilance
import jarvis_voix

CLE = (1, 2, 3)          # couleur rendue invisible (transparence de la fenêtre)
ELARGISSEMENT = 30       # largeur ajoutée au panneau de chaque côté du réacteur
NB_GRADUATIONS = 72      # traits de la couronne extérieure (ils dessinent le spectre du son)
MODE_DISCRET = True      # en veille, le réacteur rétrécit et le panneau disparaît
TAILLE_DISCRETE = 0.45   # taille du réacteur en veille (1 = taille normale)
DELAI_DISCRET = 90       # secondes de veille avant de rétrécir (0 : jamais, le réacteur reste à sa taille)
DELAI_PROFOND = 120      # 2.20 : secondes sans rien avant la veille profonde (IMAGES_VEILLE_PROFONDE)
VITESSE_REFLET = 174      # vitesse du reflet de lumière qui fait le tour des panneaux et du réacteur (points/s)
TOUR_REFLET_REACTEUR = 7.0   # secondes pour que le reflet fasse le tour du cercle du réacteur (vitesse régulière)
NB_REFLETS = 2          # nombre de reflets sur chaque contour, répartis à égale distance
LONGUEUR_REFLET = 160     # longueur du reflet (points)
PAUSE_REFLET = 0.0       # secondes de pause entre deux tours (0 : il tourne sans s'arrêter)
REFLET_REACTEUR = True   # le reflet fait aussi le tour du cercle du réacteur
DANSE_MUSIQUE = True     # en veille, le réacteur bouge au rythme du son du PC (musique, vidéo)
REGARD_SOURIS = True     # le cœur du réacteur se tourne un peu vers la souris quand elle approche
FORCE_DANSE = 0.22       # intensité de la danse sur la musique
FORCE_REGARD = 0.195     # intensité du suivi de la souris (décalage du cœur, en part du rayon)
DOUCEUR_NUIT = 0.72      # luminosité du réacteur en veille la nuit (1 = comme le jour)
JAUGES = ("CPU", "RAM", "GPU", "NET", "TMP")   # jauges affichées sous le réacteur
actuel = None            # l'affichage en cours (pour les réglages : position de la fenêtre)
GRAND_EN_MODE_ENFANT = True   # en mode enfant, le réacteur est bien plus grand (l'enfant voit s'il écoute, réfléchit...)
ECHELLE_ENFANT = 3.0     # 3 fois sa taille normale (limité à la hauteur de l'écran)
DOUX_LA_NUIT = True      # la nuit (après le coucher du soleil), le réacteur en veille est moins lumineux
FETES = True             # petite animation à minuit et le jour de l'anniversaire
DUREE_FETE = 8.0         # secondes
COULEURS_FETE = ((255, 215, 90), (255, 46, 151), (80, 220, 255), (157, 77, 255), (120, 255, 150))
DUREE_VIGILANCE = 12.0   # secondes d'animation quand une alerte météo de Météo-France est annoncée
COULEURS_VIGILANCE = {2: (255, 214, 0), 3: (255, 128, 0), 4: (255, 30, 30)}     # jaune, orange, rouge
ICONES_JAUGES = True     # petite icône entre le nom et la valeur de chaque jauge
PANNEAU_COMPACT = True   # en mode discret, les jauges restent visibles dans un petit panneau (sinon il disparaît)
DUREE_NAISSANCE = 2.4    # secondes que met le réacteur à se former au lancement
DUREE_ALERTE = 5.0       # secondes d'animation quand un minuteur ou un rappel sonne
DUREE_FERMETURE = 0.7    # secondes qu'il met à se refermer à l'arrêt
RELIEF = True            # effet de relief : biseau sur le disque et les panneaux (False = aplat, un peu plus rapide)
TRANSPARENCE_DOUCE = True  # vraie transparence pixel par pixel : lueurs sur le bureau, verre translucide (False : ancienne)
ASTRA = False           # Horizon par défaut, indépendant du mode léger
HOLO = True             # Mode Holo : le réacteur se tient sur une table holographique en 3D, des anneaux gravitent autour
VERRE_HOLO = 52          # Mode Holo : opacité du verre sombre (disque du réacteur, panneaux) ; 255 = opaque
HOLO_LARGEUR = 60        # largeur ajoutée de chaque côté pour la table (Mode Holo)
HOLO_SOCLE = 62          # hauteur ajoutée entre le réacteur et le panneau : le devant de la table (Mode Holo)
HALO = True              # léger halo lumineux autour des filaments (False = dessin net, un peu plus rapide)
HAUTEUR_DISCUSSION = 66  # hauteur de la fenêtre de discussion, au-dessus du réacteur
LIGNES_DISCUSSION = 3    # lignes de texte visibles (un texte plus long défile tout seul)
LONGUEUR_SAISIE = 400    # caractères au plus dans une demande écrite
ABANDON_SAISIE = 60      # secondes sans frappe avant d'abandonner une demande commencée
INVITE_SAISIE = "Clique ici pour écrire à Jarvis"
# Des idées de demandes, qui défilent dans la fenêtre de discussion quand elle est vide
IDEES = ("Quelle heure est-il ?", "Quel jour sommes-nous ?", "Mets un minuteur pâtes de 10 minutes",
         "Annule le minuteur", "Rappelle-moi demain à 9 heures d'appeler le garage", "Quels sont mes rappels ?",
         "Réveille-moi à 7 heures", "Lance un chrono", "Combien font 17 fois 23 ?", "Convertis 30 miles en kilomètres",
         "Ajoute du lait à la liste de courses", "Qu'est-ce qu'il y a sur ma liste de courses ?",
         "Retiens que mon plat préféré, ce sont les lasagnes", "Note que je dois racheter du café",
         "Ouvre le navigateur", "Où j'en étais ?", "Baisse le son du navigateur", "Ouvre l'explorateur de fichiers",
         "Ouvre le bloc-notes", "Ouvre le gestionnaire des tâches", "Ouvre les paramètres de Windows",
         "Ouvre le dossier téléchargements", "Ouvre le dernier téléchargement", "Mets le son à 30 pour cent",
         "Active le mode sombre", "Cherche des vidéos de chats sur YouTube", "Cherche un casque audio sur Amazon",
         "Relie ma boîte mail", "Relie mon agenda", "Montre-moi les premiers pas", "Quelle est ta version ?",
         "Mets les couleurs Aurore", "Mets les couleurs Vice City", "Prends une voix de femme", "Mets la voix d'homme",
         "Parle plus vite", "Parle plus lentement", "Active le mode nuit", "Ouvre les réglages",
         "Qu'est-ce que tu sais faire ?", "Coupe le micro", "Raconte-moi une blague", "Lance pile ou face",
         "Lance un dé", "Vide la corbeille", "Verrouille le PC", "Coupe le son", "Remets le son",
         "Mets le volume à fond", "Combien d'espace il me reste sur le disque ?", "Quel est le niveau de la batterie ?",
         "Traduis bonjour en anglais", "Mets un minuteur de 5 minutes", "Ouvre YouTube", "Quelle est la date d'aujourd'hui ?",
         "Ouvre le dossier documents", "Ouvre le bureau", "Cherche une recette de gratin sur Google",
         "Combien font 15 pour cent de 80 ?", "Convertis 20 degrés Celsius en Fahrenheit", "Quel temps fait-il demain ?",
         "Quels sont mes rendez-vous aujourd'hui ?", "Mets les couleurs Océan")
DUREE_IDEE = 6.0          # secondes par idée affichée
# 2.24 : ne pas envoyer à Windows les images que personne ne peut voir (réacteur caché, ou derrière un jeu en plein écran).
# ÉTEINT : à n'allumer qu'après la comparaison sur de vrais PC (outils/comparer_reacteur_224.py). Un logiciel qui filme la
# fenêtre de Jarvis derrière un jeu ne recevrait plus qu'une image par ENVOI_INVISIBLE_S.
ECONOMIE_INVISIBLE = False
ENVOI_INVISIBLE_S = 1.0   # une image quand même par seconde : jamais une très vieille image au retour
# Une fois sur 6 phrases, le nom de la chaîne YouTube du créateur (tutoriels) : https://www.youtube.com/@tonynio82
CHAINE_YOUTUBE = "Chaîne YouTube du Créateur : tonynio82 - Abonnez-vous"
DUREE_CHAINE_YOUTUBE = 12.0   # elle reste affichée plus longtemps que les autres phrases (6 secondes)


def _PHRASES_SOUTIEN():
    """2.14 : les phrases du soutien (et leurs versions courtes), seulement si jarvis_soutien est déjà chargé."""
    import sys
    m = sys.modules.get("jarvis_soutien")
    return (m.PHRASES_BANDEAU + tuple(m.PHRASES_COURTES.values())) if m else ()
# Pour ceux qui n'ont pas choisi le rapport « Complet » : montré au démarrage, puis rarement (au plus une fois
# toutes les 10 minutes), à un moment où la fenêtre de discussion est vide et déployée (donc vue)
DELAI_ENTRE_RAPPELS_RAPPORT = 600    # secondes
DUREE_RAPPEL_RAPPORT = 6.0           # secondes d'affichage
ENCOURAGER_RAPPORT = "Pour aider Jarvis à s'améliorer : Réglages, Rapports, niveau Complet (tes demandes sont envoyées)"
user32 = ctypes.windll.user32
try:                         # 2.23 : Windows ne recouvre plus jamais le réacteur d'une copie noire (« ne répond pas »)
    user32.DisableProcessWindowsGhosting()
except Exception:
    pass
user32.CreatePopupMenu.restype = ctypes.c_void_p
user32.AppendMenuW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_wchar_p]
user32.TrackPopupMenu.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
user32.DestroyMenu.argtypes = [ctypes.c_void_p]
# Sur un Windows 64 bits, « toujours au premier plan » (-1) doit être passé comme un pointeur :
# sans cette déclaration, la demande était ignorée et le réacteur passait derrière les fenêtres.
user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
PREMIER_PLAN = ctypes.c_void_p(-1)
TOUJOURS_DEVANT = False      # False : le réacteur reste sur le Bureau, derrière les fenêtres (il écoute et répond quand même)
_clavier = ctypes.WinDLL("user32")       # copie à part de user32, pour donner le clavier à la fenêtre
_clavier.SetFocus.argtypes = [ctypes.c_void_p]
_clavier.SetFocus.restype = ctypes.c_void_p
_clavier.GetFocus.restype = ctypes.c_void_p


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class RECT(ctypes.wintypes.RECT):
    """Le rectangle de Windows (même type que celui déclaré par jarvis_ecran : user32 est partagé entre
    les modules, et deux types différents faisaient planter le réacteur au survol de la souris)."""
    gauche = property(lambda self: self.left)
    haut = property(lambda self: self.top)
    droite = property(lambda self: self.right)
    bas = property(lambda self: self.bottom)


PLUS_PREMIER_PLAN = ctypes.c_void_p(-2)
_ecrans = ctypes.WinDLL("user32")        # copie à part de user32 (les déclarations ne gênent pas les autres modules)
_ecrans.GetForegroundWindow.restype = ctypes.c_void_p
_ecrans.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.wintypes.RECT)]
_ecrans.MonitorFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_ecrans.MonitorFromWindow.restype = ctypes.c_void_p
_ecrans.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
_ecrans.IsWindowVisible.argtypes = [ctypes.c_void_p]
_ecrans.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_ecrans.GetWindowLongW.restype = ctypes.c_long
_dwm = ctypes.WinDLL("dwmapi")
_dwm.DwmGetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]


_ecrans.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_ecrans.GetWindow.restype = ctypes.c_void_p
_ecrans.GetWindowRgnBox.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.wintypes.RECT)]


class _INFO_ECRAN(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", ctypes.wintypes.RECT), ("rcWork", ctypes.wintypes.RECT),
                ("dwFlags", ctypes.c_ulong)]


_ecrans.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_INFO_ECRAN)]
_FENETRES_BUREAU = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd")


def plein_ecran(soi=None):
    """Vrai si une vidéo, un jeu ou une présentation occupe tout l'écran : le réacteur ne reste pas devant."""
    try:
        etat = ctypes.c_int(0)                    # jeu en plein écran exclusif (Direct3D) ou mode présentation
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(etat)) == 0 and etat.value in (3, 4):
            return True
        hwnd = _ecrans.GetForegroundWindow()
        if not hwnd or (soi and (hwnd & 0xFFFFFFFF) == (soi & 0xFFFFFFFF)):
            return False
        nom = ctypes.create_unicode_buffer(64)
        _ecrans.GetClassNameW(hwnd, nom, 64)
        if nom.value in _FENETRES_BUREAU:
            return False
        # une fenêtre invisible, cachée par Windows ou « outil » (ex. WMPTransition) n'est pas une vidéo plein écran
        if not _ecrans.IsWindowVisible(hwnd):
            return False
        cache = ctypes.c_int(0)
        _dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cache), ctypes.sizeof(cache))
        if cache.value:
            return False
        style_ext = _ecrans.GetWindowLongW(hwnd, -20)
        if style_ext & 0x80:                      # WS_EX_TOOLWINDOW
            return False
        if style_ext & 0x20 and style_ext & 0x80000:   # transparente aux clics et superposée : une couche d'effet
            return False
        r = ctypes.wintypes.RECT()
        _ecrans.GetWindowRect(hwnd, ctypes.byref(r))
        info = _INFO_ECRAN()
        info.cbSize = ctypes.sizeof(_INFO_ECRAN)
        if not _ecrans.GetMonitorInfoW(_ecrans.MonitorFromWindow(hwnd, 2), ctypes.byref(info)):
            return False
        m = info.rcMonitor
        return r.left <= m.left and r.top <= m.top and r.right >= m.right and r.bottom >= m.bottom
    except Exception:
        return False


def recouvert(soi):
    """2.24 : vrai si la fenêtre active, opaque, occupe tout l'écran où se trouve « soi » et passe au-dessus d'elle.
    Lecture seule. Au moindre doute (transparence, autre écran, erreur) : faux, et le réacteur est envoyé comme toujours."""
    try:
        hwnd = _ecrans.GetForegroundWindow()
        if not hwnd or (hwnd & 0xFFFFFFFF) == (soi & 0xFFFFFFFF) or not _ecrans.IsWindowVisible(hwnd):
            return False
        # transparente aux clics, outil, superposée, ou sans surface propre : on pourrait voir au travers
        if _ecrans.GetWindowLongW(hwnd, -20) & (0x20 | 0x80 | 0x80000 | 0x200000):
            return False
        nom = ctypes.create_unicode_buffer(64)
        _ecrans.GetClassNameW(hwnd, nom, 64)
        if nom.value in _FENETRES_BUREAU:
            return False
        cache = ctypes.c_int(0)
        _dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cache), ctypes.sizeof(cache))
        jeu, moi = ctypes.wintypes.RECT(), ctypes.wintypes.RECT()
        if cache.value or _ecrans.GetWindowRgnBox(hwnd, ctypes.byref(jeu)):      # masquée, ou découpée
            return False
        info = _INFO_ECRAN()
        info.cbSize = ctypes.sizeof(_INFO_ECRAN)
        if not (_ecrans.GetWindowRect(hwnd, ctypes.byref(jeu)) and _ecrans.GetWindowRect(soi, ctypes.byref(moi))
                and _ecrans.GetMonitorInfoW(_ecrans.MonitorFromWindow(soi, 2), ctypes.byref(info))):
            return False
        m = info.rcMonitor
        if not (jeu.left <= m.left <= moi.left and jeu.top <= m.top <= moi.top
                and jeu.right >= m.right >= moi.right and jeu.bottom >= m.bottom >= moi.bottom):
            return False
        au_dessus = _ecrans.GetWindow(hwnd, 3)       # les fenêtres au-dessus du jeu : le réacteur en fait-il partie ?
        for _ in range(200):
            if not au_dessus:
                return True
            if (au_dessus & 0xFFFFFFFF) == (soi & 0xFFFFFFFF):
                return False
            au_dessus = _ecrans.GetWindow(au_dessus, 3)
        return False
    except Exception:
        return False


from functools import lru_cache


@lru_cache(maxsize=256)
def _rgb(c):
    try:
        if isinstance(c, str):
            c = c.strip()
            if re.fullmatch(r"#?[0-9A-Fa-f]{3}", c):
                c = "#" + "".join(x * 2 for x in c.lstrip("#"))
            c = c if c.startswith("#") else "#" + c
            return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
        return tuple(max(0, min(255, int(v))) for v in tuple(c)[:3]) if len(tuple(c)) >= 3 else (74, 163, 255)
    except (TypeError, ValueError):                    # 2.23 (n° 308) : jamais de plantage pour une couleur
        return (74, 163, 255)


def _melange(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t, c1[1] + (c2[1] - c1[1]) * t, c1[2] + (c2[2] - c1[2]) * t)


def _melange_ent(c1, c2, t):
    """Le même mélange, en nombres entiers (ce que pygame attend pour dessiner)."""
    return tuple(int(v) for v in _melange(c1, c2, t))


def _soleil(lat, lon, jour_annee, decalage_minutes):
    """Heures (en minutes, heure locale) du lever et du coucher du soleil : formule de la NOAA."""
    g = 2 * math.pi / 365 * (jour_annee - 1)
    equation = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                         - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(lat)
    x = math.cos(math.radians(90.833)) / (math.cos(phi) * math.cos(decl)) - math.tan(phi) * math.tan(decl)
    angle = math.degrees(math.acos(max(-1.0, min(1.0, x))))
    lever = 720 - 4 * (lon + angle) - equation + decalage_minutes
    coucher = 720 - 4 * (lon - angle) - equation + decalage_minutes
    return lever, coucher


def _reglages_ouverts():
    """2.23 (n° 157) : vrai si la fenêtre des réglages est ouverte (sans la charger)."""
    module = __import__("sys").modules.get("jarvis_reglages_ui")
    return bool(module and getattr(module, "_fenetre", {}).get("ouverte"))


def _fermer_menu_demarrer():
    """2.23 (n° 258) : le menu Démarrer ou la recherche de Windows ouverts gardent le clavier : Échap les ferme."""
    try:
        import jarvis_fenetres
        devant = user32.GetForegroundWindow()
        nom = ctypes.create_unicode_buffer(260)
        user32.GetClassNameW(ctypes.c_void_p(devant), nom, 260)
        if nom.value != "Windows.UI.Core.CoreWindow":
            return False
        jarvis_fenetres._touche(0x1B)
        time.sleep(0.15)
        return True
    except Exception as erreur:
        print("Menu Démarrer :", type(erreur).__name__)
        return False


def _presse_papiers():
    """Le texte du presse-papiers (pour Ctrl+V dans la fenêtre de discussion), ou « » s'il n'y en a pas."""
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")     # copies à part : types déclarés ici seulement
    u.GetClipboardData.restype = ctypes.c_void_p
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    texte = ""
    try:
        if not u.OpenClipboard(None):
            return ""
        try:
            poignee = u.GetClipboardData(13)               # 13 : texte Unicode
            if poignee:
                adresse = k.GlobalLock(poignee)
                if adresse:
                    try:
                        texte = ctypes.wstring_at(adresse)
                    finally:
                        k.GlobalUnlock(poignee)
        finally:
            u.CloseClipboard()
    except Exception as erreur:
        print("Presse-papiers :", erreur)
    return texte[:LONGUEUR_SAISIE]


def _copier_presse_papiers(texte):
    """1.82 : met un texte dans le presse-papiers (Copier / Couper de la fenêtre de discussion). Vrai si c'est fait."""
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = k.GlobalFree.argtypes = [ctypes.c_void_p]
    u.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    u.SetClipboardData.restype = ctypes.c_void_p
    donnees = ctypes.create_unicode_buffer(str(texte))
    taille = ctypes.sizeof(donnees)
    try:
        if not u.OpenClipboard(None):
            return False
        try:
            u.EmptyClipboard()
            poignee = k.GlobalAlloc(0x0002, taille)                    # GMEM_MOVEABLE
            if not poignee:
                return False
            adresse = k.GlobalLock(poignee)
            ctypes.memmove(adresse, donnees, taille)
            k.GlobalUnlock(poignee)
            if not u.SetClipboardData(13, poignee):                     # 13 : texte Unicode
                k.GlobalFree(poignee)
                return False
            return True
        finally:
            u.CloseClipboard()
    except Exception as erreur:
        print("Presse-papiers (copie) :", erreur)
        return False


def _degrade(couleurs, position):
    """Couleur à la « position » (0 à len(couleurs), en boucle) d'un dégradé circulaire."""
    n = len(couleurs)
    position %= n
    i = int(position)
    return _melange(couleurs[i], couleurs[(i + 1) % n], position - i)


demande_saisie = False       # mis à Vrai par le raccourci Ctrl + Alt + J : la fenêtre de discussion s'ouvre pour écrire
poignee_fenetre = None       # la fenêtre de Jarvis, pour la faire passer devant


class _Cam:
    """Petite caméra 3D du Mode Holo : tourne la scène (inclinaison rx, rotation ry) puis la met en perspective."""

    def __init__(self, cx, cy, f, rx, ry):
        self.cx, self.cy, self.f, self.rx, self.ry = cx, cy, f, rx, ry
        self.c1, self.s1, self.c2, self.s2 = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry)

    def p(self, x, y, z):
        x1 = x * self.c2 - z * self.s2
        z1 = x * self.s2 + z * self.c2
        y2 = y * self.c1 - z1 * self.s1
        z2 = y * self.s1 + z1 * self.c1
        q = self.f / max(1.0, self.f + z2)
        return (self.cx + x1 * q, self.cy + y2 * q, z2, q)


def _projection_astra():
    # Géométrie immuable et tampons créés uniquement à la sélection du modèle.
    import pygame as g
    import numpy as np
    from math import sin, cos, pi
    import random
    rnd = random.Random(217)
    W,H=546,524
    scr=g.Surface((W,H))
    rng=random.Random(16)
    def line(c,a,b):g.draw.aaline(scr,c,a,b)
    def poly(c,points):g.draw.aalines(scr,c,False,points)
    def glow(w,h,c):
        X,Y=np.ogrid[-1:1:complex(w),-1:1:complex(h)]
        z=X*X+Y*Y
        return g.surfarray.make_surface((np.exp(-5*z)[...,None]*np.array(c)).astype('uint8'))
    def add(im,x,y):scr.blit(im,im.get_rect(center=(x,y)),special_flags=g.BLEND_RGB_ADD)
    bg=g.Surface((W,H));bg.fill((3,8,15))
    cx,cy=273,289
    # Le relief est une carte de luminosité. Une seule composante suffit.
    x = np.arange(W, dtype=np.float32)[:, None]
    pixels = g.surfarray.pixels_red(bg)
    for debut in range(90, 524, 32):
        fin = min(debut + 32, 524)
        y = np.arange(debut, fin, dtype=np.float32)[None, :]
        r = np.hypot(x-cx, y-cy)
        a = np.arctan2(y-cy, x-cx)
        b = 3 + 46*np.exp(-(r/209)**2)
        for rayon, largeur, force in ((145,23,52),(143,2.7,76),(118,15,20),(0,50,135)):
            b += force*np.exp(-((r-rayon)/largeur)**2)
        for i in (68,113,132,151):
            b += 130*np.exp(-((r-i)/1.5)**2)*(.6+.4*np.sin(a*7+i))
        b += 76*np.exp(-((x-210)**2+(y-204)**2)/1500)
        b[:,(-debut)%3::3] *= .86
        pixels[:,debut:fin] = np.minimum(b,255)
    del pixels
    for i in range(600):
        u=rnd.randrange(10,W-10);v=rnd.randrange(89,510)
        g.draw.circle(bg,(rnd.randrange(35,90),40,23),(u,v),1)
    for j in range(240):
        th=j*pi/120
        if abs(sin(th))>.91 or abs(cos(th))>.96:continue
        p=lambda r:(cx+r*cos(th),cy+r*sin(th))
        g.draw.aaline(bg,(165,103,43) if j%5==0 else (82,55,34),p(178),p(190 if j%5==0 else 183))
    for j in range(-10,11):
        g.draw.aaline(bg,(46,51,53),(cx+j*6,441),(cx+j*29,544))
    for j in range(8):
        g.draw.line(bg,(53,53,44),(15,450+j*j*2),(530,450+j*j*2))
    N=2100
    u=np.array([rng.uniform(-1,1) for _ in range(N)])
    th=np.array([rng.uniform(0,2*pi) for _ in range(N)])
    radius=np.array(rng.choices([.42,.66,.91,1.],weights=[8,14,24,54],k=N))+np.array([rng.gauss(0,.012) for _ in range(N)])
    P=np.stack([np.sqrt(1-u*u)*np.cos(th),u,np.sqrt(1-u*u)*np.sin(th)],1)*radius[:,None]
    az=np.array([rng.uniform(-pi,pi) for _ in range(N)])
    lat=np.array([rng.randint(-8,8)*.16+rng.gauss(0,.026) for _ in az])+.035*np.sin(az*6)
    P=np.vstack((P,np.stack((np.cos(az)*np.cos(lat),np.sin(lat),np.sin(az)*np.cos(lat)),1)*.98))
    N=len(P)
    th=np.r_[th,az]
    T=np.linspace(0,2*pi,81)
    loops=[]
    for j in range(16):
        v=T+2*pi*j/16
        h=.19*np.sin(4*T+2*j)
        ring=np.stack([np.cos(v),h,np.sin(v)],1)*(.81+.2*cos(j*2.7))
        alpha=pi*j/16
        ring[:,0],ring[:,1] = (ring[:,0]*cos(alpha)-ring[:,1]*sin(alpha),
                               ring[:,0]*sin(alpha)+ring[:,1]*cos(alpha))
        loops.append(ring)
    threads=np.array(loops).reshape(-1,3)
    gold=(252,171,66);ice=(107,222,244);white=(255,241,208);dim=(140,106,65)
    core=glow(175,175,(121,66,8));star=glow(57,57,(255,193,78));flare=glow(350,12,(151,88,16));beam=glow(115,210,(47,35,13));base=glow(416,51,(132,71,7));dot=glow(27,27,(176,86,8))
    gem=glow(44,44,(246,123,14))
    sky=glow(36,36,(17,100,147));torch=glow(192,24,(255,145,35))
    for i in range(6):
        g.draw.arc(bg,(112-i*13,69-i*7,30),(72,460+i*4,402,54),pi,2*pi,2)
    for i in range(60):
        a0=i*pi/60
        for r0 in (182,201):
            g.draw.aaline(bg,(157,95,28),(cx+r0*cos(a0),487+.135*r0*sin(a0)),(cx+r0*cos(a0),493+.135*r0*sin(a0)))

    couche=g.Surface((W,434),depth=8)
    cadre=scr.subsurface((0,90,W,434))
    fond = g.Surface((W,H),depth=8)
    fond.set_palette([(v,0,0) for v in range(256)])
    g.surfarray.blit_array(fond,g.surfarray.pixels_red(bg))
    del bg

    cercle = [(cos(a), .39 * sin(a)) for a in T]
    intensite = np.arange(256)
    niveaux = [0,12,39,119,175,219,248,255]
    cle_palette = None
    phases = th * 4
    teinte_or = np.array(gold)[None,:]

    def tracer(t,gx,gy,amplitude,tons,eclat):
        nonlocal cle_palette
        scr.blit(fond,(0,0))
        mx,my=cx+gx*4,cy+gy*4
        rx=.24*sin(t*.71)+.13*(my-cy)/650
        ry=t*.32+mx/W*.35
        R=np.array([[cos(ry),-sin(ry)*sin(rx),sin(ry)*cos(rx)],
                    [0,cos(rx),sin(rx)],
                    [-sin(ry),-cos(ry)*sin(rx),cos(ry)*cos(rx)]])
        def project(Q):
            p=np.einsum('ij,jk->ik',Q,R)
            z=p[:,2]
            return p[:,:2]*((138+amplitude*18)/(1+.18*z))[:,None]+(cx,cy),z
        pts,z=project(P)
        data=g.surfarray.pixels3d(scr)
        lum=np.clip(.68-z*.47,.11,1.0)*(.8+.2*np.sin(phases+t*2))
        col=teinte_or*lum[:,None]
        ij=pts.astype(int)
        data[ij[:,0],ij[:,1]]=np.maximum(data[ij[:,0],ij[:,1]],col.astype('uint8'))
        del data
        paths,depth=project(threads)
        paths=paths.reshape(16,-1,2).tolist()
        for j,path in enumerate(paths):
            poly([(141,72,16),(237,131,32),(95,61,23),(195,113,26)][j%4],path)
        for ring in range(3):
            u=T+(.31 if ring==0 else -.24)*t
            tilt=.34+.14*sin(t*.71+ring)
            h=(-.38,.54,.25)[ring]+.19*sin(t*.41+ring)
            X=(176+ring*7)*np.cos(u)
            Z=(176+ring*7)*np.sin(u)
            Y=-Z*tilt
            persp=1/(1+Z/920)
            xx=cx+(X*cos(h)-Y*sin(h))*persp
            yy=cy+(X*sin(h)+Y*cos(h))*persp
            points=np.stack((xx,yy),1).tolist()
            for j in range(0,80,4):
                if Z[j+1]>0 and (xx[j+1]-cx)**2+(yy[j+1]-cy)**2<144**2:continue
                col=(255,190,69) if ring==0 else ((111,209,222) if ring==2 else (252,128,26))
                if Z[j+1]>0:col=(113,84,48)
                if ring==0:g.draw.lines(scr,(117,61,14),False,points[j:j+5],3)
                poly(col,points[j:j+4 if ring==2 else j+5])
                if j%20==0 and Z[j]<0:
                    add(sky if ring==2 else gem,xx[j],yy[j])
                    g.draw.circle(scr,white,points[j],2)
        for i in range(18):
            y=(i/18-.5)*2
            rad=145*math.sqrt(1-y*y)
            g.draw.arc(scr,(132,78,21),(cx-rad,cy+y*143-rad*.19,2*rad,rad*.38),pi+.22,2*pi-.22)
        for i in range(26):
            k=(i*107)%N
            if z[k]<0:
                p=pts[k];add(gem if i%4==0 else dot,*p);g.draw.circle(scr,white,p,2)
                for q in (k+7,k+41):
                    if math.dist(pts[q], p) < 99:line(gold,p,pts[q])
        for i in range(3):
            radius=158+i*8
            for j in range(6):
                a=t*(.22 if i!=1 else -.27)+j*pi/3+i*.42
                g.draw.arc(scr,[gold,dim,ice][i],(cx-radius,cy-radius,2*radius,2*radius),a,a+(.72 if i<2 else .16),1 if i else 2)
        for j in range(6):
            az=t*.48+j*pi/3
            p=[(cx+cos(az+q*.044)*q*2.35,cy+sin(az+q*.044)*q*2.35*.77) for q in range(7,44)]
            poly((188,83,12),p)
            q=8+int((t*15+j*6)%26)
            add(dot,*p[q]);poly(white,p[q:q+3])
        add(core,cx,cy);add(flare,cx,cy);add(star,cx,cy)
        for i in range(3):
            rr=25+i*10+4*sin(2*t+i)
            u, v = rr * cos(t+i), rr * sin(t+i)
            p=[(cx+u*x-v*y,cy+v*x+u*y) for x,y in cercle]
            poly(white if not i else gold,p)
        add(beam,cx,427);add(base,cx,487);add(torch,cx,487)
        for n in range(32):
            phase=(n*.342+t*.46)%1
            xx=cx+sin(n*2.4)*(34+phase*37)
            yy=484-phase*108
            col=(int(249*(1-phase)),int(181*(1-phase)),65)
            line(col,(xx,yy),(xx,yy-5))
        for n in range(40):
            u=n*pi/20+t*.33
            if sin(u)>0:
                p=[(cx+rr*cos(a),487+rr*.135*sin(a)) for a,rr in [(u,170),(u+.12,170),(u+.12,200),(u,200)]]
                g.draw.polygon(scr,(148,76,15) if n%4 else gold,p)
                poly(white,p[2:])
        for n in range(-4,5):line((127,86,39),(cx+n*7,488),(cx+n*15,cy+100+8*sin(n+t)))
        for j in range(6):
            rr=80+22*j
            g.draw.ellipse(scr,dim if j%2 else gold,(cx-rr,487-rr*.135,2*rr,rr*.27),1)
        cle = (tuple(tuple(c) for c in tons), min(1,max(0,eclat)))
        if cle != cle_palette:
            points = np.array([(0,0,0),(0,0,0),np.array(tons[2])*.23,np.array(tons[0])*.72,*tons,(255,251,235)])
            palette = np.stack([np.interp(intensite,niveaux,v) for v in points.T],1)
            couche.set_palette((palette*cle[1]).astype(int).tolist())
            cle_palette = cle
        g.surfarray.blit_array(couche,g.surfarray.pixels_red(scr)[:,90:524])
        cadre.blit(couche,(0,0))
        return cadre
    return tracer


class Affichage:
    def __init__(self, source):
        """source : le module jarvis_reacteur (réglages, état et texte à afficher)."""
        global actuel
        actuel = self
        self.src = source
        try:
            dpi = user32.GetDpiForSystem()
        except Exception:
            dpi = 96
        self._s0 = dpi / 96.0
        self._echelle = 1.0                        # 3 en mode enfant : le réacteur se voit de loin
        self._echelle_vue = 0.0
        self._calculer_tailles(1.0)
        s = self.s

        largeur_ecran, hauteur_ecran = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        x = largeur_ecran - self.w - int(source.MARGE_DROITE * s)
        y = hauteur_ecran - self.h - int(source.MARGE_BAS * s)
        migre = False
        try:                                  # dernière position choisie à la souris
            with open(source.FICHIER_POSITION, encoding="utf-8") as f:
                valeurs = [int(v) for v in f.read().split(",")]
            px, py = valeurs[0], valeurs[1]
            if len(valeurs) < 3:              # position retenue avant la fenêtre de discussion : la fenêtre
                py -= self.haut               # a grandi vers le haut, le réacteur reste où il était
                migre = True
            # Une position qui dépasse un peu du bord est ramenée dans l'écran (avant, elle était ignorée)
            x = max(0, min(largeur_ecran - self.w, px))
            y = max(0, min(hauteur_ecran - self.h, py))
            # 05/12/2026 : le réacteur peut être sur un AUTRE écran (« mets-toi sur l'écran de droite ») : sa place est
            # gardée telle quelle tant qu'elle tient en entier dans un écran branché (écran débranché : écran principal)
            if (x, y) != (px, py) and not migre:
                try:
                    import jarvis_placement
                    if jarvis_placement.place_visible(px, py, self.w, self.h):
                        x, y = px, py
                except Exception as erreur:
                    print("Affichage (autre écran) :", erreur)
        except (OSError, ValueError, IndexError):
            pass

        os.environ["SDL_VIDEO_WINDOW_POS"] = f"{x},{y}"
        os.environ.setdefault("SDL_MOUSE_FOCUS_CLICKTHROUGH", "1")   # le premier clic compte (pas seulement le deuxième)
        pygame.display.init()
        pygame.font.init()
        pygame.key.set_repeat(400, 35)        # une touche maintenue se répète (effacer)
        self.ecran = pygame.display.set_mode((self.w, self.h), pygame.NOFRAME)
        pygame.display.set_caption("Jarvis")
        self.hwnd = pygame.display.get_wm_info()["window"]
        globals()["poignee_fenetre"] = self.hwnd
        # Fenêtre transparente autour du dessin, sans bouton dans la barre des tâches
        user32.ShowWindow(self.hwnd, 0)
        style = user32.GetWindowLongW(self.hwnd, -20)
        user32.SetWindowLongW(self.hwnd, -20, style | 0x80000 | 0x80)
        self._compo = jarvis_transparence.Composeur(self.hwnd, CLE)
        self._douce = False                       # la transparence douce est-elle en place sur la fenêtre ?
        self._mode_fenetre(TRANSPARENCE_DOUCE)
        user32.ShowWindow(self.hwnd, 8)
        self._premier_plan()
        try:                                  # la frappe au clavier est prête dès le lancement
            pygame.key.start_text_input()
        except Exception:
            pass

        self.fond = _rgb(source.FOND)
        self.couleur = _rgb(source.ETATS["demarrage"][0])
        self.angle = 0.0
        self.t0 = self.t_prec = time.time()
        self._voix = self._micro = 0.0
        self._amp = 0.1
        self._dernier_actif = 0.0
        self._dernier_premier_plan = time.time()
        self.glisse = None
        self._etat_prec = None
        self._forme = 1.0                          # 1 = taille normale, 0 = mode discret
        self._alerte = -100.0                      # moment où le dernier rappel a sonné
        self._fermeture = None                     # moment où l'arrêt a été demandé
        self._sortie = 0                           # code de sortie à l'arrêt
        self._quitter = True
        self._rappel = None                        # prochain rappel (quand, début, message)
        self._rappel_lu = 0.0
        self._onde = -10.0                         # moment du dernier réveil (onde qui part du cœur)
        self._niveaux = np.zeros(NB_GRADUATIONS)   # hauteur lissée de chaque graduation
        self._jauges = {}                          # valeurs lissées des jauges
        self._musique = 0.0                        # niveau lissé du son du PC (le réacteur danse)
        self._regard = (0.0, 0.0)                  # décalage du cœur vers la souris
        self._fete, self._fete_vue = None, None    # animation de minuit ou d'anniversaire en cours
        self._vigilance_vue, self._vigilance = None, None    # alerte météo animée
        self._jour = time.strftime("%Y-%m-%d")
        self._nuit_calcul, self._nuit = 0.0, False
        ang = np.arange(NB_GRADUATIONS) * (2 * math.pi / NB_GRADUATIONS)
        self._grad_cos, self._grad_sin = np.cos(ang), np.sin(ang)
        # Chaque graduation suit une bande du spectre : graves en bas, aigus en haut, en miroir gauche/droite
        haut = (np.arange(NB_GRADUATIONS) + NB_GRADUATIONS // 4) % NB_GRADUATIONS
        self._grad_bande = np.abs(haut - NB_GRADUATIONS / 2) / (NB_GRADUATIONS / 2)   # 0 = haut, 1 = bas
        petit = max(8, self.d // 4)
        self._halo_petit = (petit, petit)
        self._zone = pygame.Rect(self.w // 2 - self.d // 2, self.yr, self.d, self.d)
        self._masque = pygame.Surface((self.d, self.d))
        self._masque.set_colorkey((255, 0, 255))
        self._polices()
        self._saisie = None                        # la demande en cours de frappe (None : on n'écrit pas)
        self._menu_ouvert = None                   # menu du clic droit (None : fermé)
        self._menu_ferme_pos = None                # où était le dernier menu (pour « Menu de Jarvis… »)
        self._saisie_touche = 0.0                  # moment de la dernière frappe
        self._zone_discussion = None               # rectangle de la fenêtre de discussion (pour le clic)
        self._fin_active = 0.0                     # dernier moment où Jarvis écoutait, réfléchissait ou parlait
        self._lignes = (None, [])                  # dernier texte mis en lignes (pour ne pas le recalculer)

        n = self.n = 160
        th = np.arange(n + 1) * (2 * math.pi / n)
        self.cos_t, self.sin_t = np.cos(th), np.sin(th)
        self.harm = {k: (np.sin(k * th), np.cos(k * th)) for k in (2, 3, 4, 5, 7)}
        self.idx_points = [np.arange(f % 6, n, 6) for f in range(source.NB_FILAMENTS)]
        self.poussiere = [{"a": random.uniform(0, 2 * math.pi), "r": random.uniform(0.15, 0.5),
                           "v": random.uniform(0.6, 1.4), "p": random.uniform(0, 6.3)}
                          for _ in range(source.NB_POUSSIERE)]

        self._historique = {}                       # jauge -> les valeurs des dernières minutes (petite courbe)
        self._histo_quand = 0.0
        self.meteo = None                           # (température, code du ciel) de la ville réglée
        threading.Thread(target=self._suivre_meteo, daemon=True).start()
        self._zone_compacte = None                  # rectangle du petit panneau (pour le survol de la souris)
        self._cercle = getattr(pygame.draw, "aacircle", pygame.draw.circle)
        if migre:
            self.enregistrer_position()

    def _calculer_tailles(self, echelle):
        """Tailles de la fenêtre pour cette échelle (1 = normale, 3 = mode enfant)."""
        source = self.src
        s = self.s = self._s0 * echelle
        self.d = int(source.TAILLE * s)
        self.m = int(4 * s)
        # Le panneau est un peu plus large que le réacteur, pour des jauges bien lisibles
        self.w = self.d + 2 * self.m + int((2 * ELARGISSEMENT if source.AFFICHER_SYSTEME else 0) * s)
        holo = self._holo_actif()
        self._holo_vu = holo
        self.socle = int(HOLO_SOCLE * s) if holo else 0
        if holo:
            self.w += 2 * int(HOLO_LARGEUR * s)
        # De haut en bas : la fenêtre de discussion, le réacteur, puis le panneau (état, heure et jauges)
        self.haut = int(HAUTEUR_DISCUSSION * s)
        self.yr = self.haut + self.m                       # haut du réacteur
        self.h = self.haut + self.d + 2 * self.m + self.socle + int((66 if source.AFFICHER_SYSTEME else 30) * s)
        self.yp = self.yr + self.d + self.socle            # haut du panneau (état, heure et jauges)

    def _polices(self):
        s = self.s
        # Mode Holo : la fenêtre est plus large, les textes du haut et du bas sont un peu plus grands (plus lisibles)
        g = 1.17 if self._holo_actif() else 1.0
        self.police_discussion = pygame.font.SysFont("segoeui", int(12 * s * g), bold=g > 1)
        self._lignes = (None, [])
        self.police_titre = pygame.font.SysFont("segoeui", int(13.5 * s * g), bold=True)
        self.police_jauge = pygame.font.SysFont("consolas", int(11 * s * g), bold=True)
        self.police_jauge_petite = pygame.font.SysFont("consolas", int(11 * s * g), bold=True)
        if g > 1:                                  # Mode Holo : police nette de tableau de bord pour les jauges
            nom_hud = pygame.font.match_font("bahnschrift")
            if nom_hud:
                self.police_jauge = pygame.font.Font(nom_hud, int(14 * s))
                self.police_jauge.set_bold(True)
                self.police_jauge_petite = pygame.font.Font(nom_hud, int(12.5 * s))   # 5 jauges : un peu plus petit
                self.police_jauge_petite.set_bold(True)
        self.police_compacte = pygame.font.SysFont("consolas", max(9, int(10 * s)), bold=True)
        self.police_texte = pygame.font.SysFont("segoeui", int(11 * s))
        self.police_holo_grand = pygame.font.SysFont("segoeui", int(30 * s), bold=True)
        self.police_holo_moyen = pygame.font.SysFont("segoeui", int(26 * s), bold=True)
        self.police_holo_petit = pygame.font.SysFont("segoeui", int(11.5 * s))
        self._textes = {}

    def _echelle_voulue(self):
        """3 quand le mode enfant est actif (profil enfant ou « active le mode enfant »), sinon 1."""
        if not GRAND_EN_MODE_ENFANT:
            return 1.0
        maintenant = time.time()
        if maintenant - self._echelle_vue < 1.0:
            return self._echelle
        self._echelle_vue = maintenant
        try:
            import jarvis_enfant
            voulue = ECHELLE_ENFANT if jarvis_enfant.actif() and not _reglages_ouverts() else 1.0
        except Exception:
            return self._echelle
        # jamais plus grand que l'écran
        hauteur_ecran = user32.GetSystemMetrics(1)
        hauteur_normale = self.h / self._echelle
        return max(1.0, min(voulue, 0.92 * hauteur_ecran / max(1.0, hauteur_normale)))

    def _bornes_ecran(self):
        """2.22 : l'écran où se trouve le réacteur (gauche, haut, droite, bas). Avant, l'écran principal était toujours pris :
        chaque passage en mode léger ou en mode jeu ramenait sur l'écran 1 un réacteur posé sur l'écran 2 (rapport d'un PC)."""
        try:
            info = _INFO_ECRAN()
            info.cbSize = ctypes.sizeof(_INFO_ECRAN)
            if _ecrans.GetMonitorInfoW(_ecrans.MonitorFromWindow(self.hwnd, 2), ctypes.byref(info)):
                m = info.rcWork                            # 2.23 (n° 232) : sans la barre des tâches
                if not (m.right > m.left and m.bottom > m.top):
                    m = info.rcMonitor
                if m.right > m.left and m.bottom > m.top:
                    return m.left, m.top, m.right, m.bottom
        except Exception as erreur:
            print("Affichage (écran du réacteur) :", erreur)
        return 0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

    def _place_dans_ecran(self, centre, bas, bornes):
        """Le coin de la fenêtre pour garder ce centre et ce bas, sans sortir de son écran."""
        gauche, haut, droite, fond = bornes
        return (int(max(gauche, min(droite - self.w, centre - self.w / 2))),
                int(max(haut, min(fond - self.h, bas - self.h))))

    def _changer_echelle(self, echelle):
        """Agrandit ou réduit le réacteur en gardant son centre et son bas au même endroit ; en revenant à la
        taille normale, il reprend exactement sa place d'avant."""
        ancien_x, ancien_y = self._position()
        bornes = self._bornes_ecran()                  # à lire avant de changer la fenêtre
        centre, bas = ancien_x + self.w / 2, ancien_y + self.h
        if self._echelle == 1.0 and echelle != 1.0:
            self._place_normale = (ancien_x, ancien_y)
        self._echelle = echelle
        self._calculer_tailles(echelle)
        x, y = self._place_dans_ecran(centre, bas, bornes)
        if echelle == 1.0 and getattr(self, "_place_normale", None):
            x, y = self._place_normale
            self._place_normale = None
        self.ecran = pygame.display.set_mode((self.w, self.h), pygame.NOFRAME)
        style = user32.GetWindowLongW(self.hwnd, -20)
        user32.SetWindowLongW(self.hwnd, -20, style | 0x80000 | 0x80)
        self._mode_fenetre(self._douce, force=True)
        user32.SetWindowPos(self.hwnd, PREMIER_PLAN, x, y, 0, 0, 0x0001 | 0x0010)
        petit = max(8, self.d // 4)
        self._halo_petit = (petit, petit)
        self._zone = pygame.Rect(self.w // 2 - self.d // 2, self.yr, self.d, self.d)
        self._masque = pygame.Surface((self.d, self.d))
        self._masque.set_colorkey((255, 0, 255))
        self._polices()

    # ---------- Fenêtre ----------

    def enregistrer_position(self):
        """Retient l'emplacement de la fenêtre pour les prochains démarrages (le « 2 » dit que la hauteur
        compte déjà la fenêtre de discussion)."""
        try:
            with open(self.src.FICHIER_POSITION, "w", encoding="utf-8") as f:
                f.write("%d,%d,2" % self._position())
        except OSError:
            pass

    def _premier_plan(self):
        # Une vidéo ou un jeu en plein écran : le réacteur passe derrière, et revient devant ensuite
        plein = plein_ecran(self.hwnd)
        if plein != getattr(self, "_derriere", False):
            self._derriere = plein
            print("(Plein écran : le réacteur passe derrière.)" if plein else "(Fin du plein écran : le réacteur revient.)")
        self._retour_ecran(plein)            # 2.24 : écran débranché, disposition ou DPI changés
        # Sur le Bureau (réglage par défaut) : derrière toutes les fenêtres, sauf pendant qu'on s'en sert
        # (on écrit, le menu du clic droit est ouvert, on le déplace)
        en_main = (getattr(self, "_saisie", None) is not None or getattr(self, "_menu_ouvert", None) is not None
                   or getattr(self, "glisse", None) is not None
                   or getattr(self, "_montre_jusqua", 0) > time.time())       # 2.22 : « montre-toi »
        if plein or not (TOUJOURS_DEVANT or en_main):
            user32.SetWindowPos(self.hwnd, PLUS_PREMIER_PLAN, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)
            user32.SetWindowPos(self.hwnd, ctypes.c_void_p(1), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # tout en dessous
            return
        user32.SetWindowPos(self.hwnd, PREMIER_PLAN, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)

    def _retour_ecran(self, plein=False):
        """2.24 : un réacteur resté sur un écran débranché (ou sorti des écrans après un changement de disposition ou de
        DPI) revient sur un écran branché, et retourne à sa place quand son écran revient. Logique commune :
        jarvis_placement.veiller (au plus un contrôle par seconde). Rien pendant un déplacement, « cache-toi » ou un plein
        écran ; ni focus, ni rang, ni position retenue changés (FICHIER_POSITION reste celle choisie)."""
        try:
            import jarvis_placement
            jarvis_placement.veiller("reacteur", self.hwnd, deplacement=getattr(self, "glisse", None) is not None,
                                     cachee=getattr(self, "_cachee", False), plein_ecran=plein)
        except Exception as erreur:
            print("Affichage (retour sur un écran) :", erreur)

    def _position(self):
        r = RECT()
        user32.GetWindowRect(self.hwnd, ctypes.byref(r))
        return r.gauche, r.haut

    def _curseur(self):
        p = POINT()
        user32.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    # ---------- Menu du clic droit, dessiné dans la fenêtre aux couleurs du réacteur ----------

    def _entrees_menu(self, mode=None):
        if mode is None:
            mode = (getattr(self, "_menu_ouvert", None) or {}).get("mode")
        if mode == "edition":            # 1.82 : clic droit dans la fenêtre de discussion -> copier, coller…
            return [(20, "", "Coller"),
                    (21, "", "Copier"),
                    (22, "", "Couper"),
                    (23, "", "Tout effacer"),
                    (None, None, None),
                    (24, "", "Menu de Jarvis…")]
        coupe = jarvis_claude.micro_coupe
        # 1.84 : rangé en rubriques (choix 0 = titre de rubrique, None = séparateur) : les gestes de tous les jours, les
        # Réglages et leurs raccourcis, l'aide ; « Arrêter Jarvis » tout en bas, à part
        # (1.84 : « Nouvelle conversation » n'est plus dans le menu : on le dit à la voix, « Jarvis, nouvelle conversation »)
        return [(0, None, "MICRO"),
                (4, "\ue720" if coupe else "\ue74f", "Rallumer le micro" if coupe else "Couper le micro"),
                (0, None, "RÉGLAGES"),
                (3, "\ue713", "Tous les réglages"),
                (8, "\ue774", "Assistants IA"),
                (9, "\ue8f1", "Mémoire de Jarvis"),
                (10, "\ue790", "Apparence"),
                (0, None, "AIDE"),
                (7, "\ue8f2", "Écrire au créateur"),
                (5, "\ue7ba", "Signaler un problème"),
                (6, "\uea80", "Proposer une amélioration"),
                (None, None, None),
                (2, "\ue7e8", "Arrêter Jarvis")]

    def _menu_vedettes(self):
        """Ce qu'on met en avant dans le menu : Gemini pas connecté, Obsidian pas relié (relu toutes les 20 s)."""
        maintenant = time.time()
        cache = self.__dict__.get("_vedettes")
        if cache and maintenant - cache[0] < 20:
            return cache[1]
        vedettes = {}
        try:
            import jarvis_enfant
            import jarvis_extras
            if not (jarvis_enfant.actif() or jarvis_extras.invite()):
                import jarvis_assistants
                if not any(c.get("fournisseur") == "gemini" for c in jarvis_assistants.charger().get("comptes", [])):
                    vedettes[8] = "GRATUIT"
                import jarvis_obsidian
                ob = jarvis_obsidian.reglages()
                if not (ob.get("actif") and os.path.isdir(ob.get("dossier") or "")):
                    vedettes[9] = "NOUVEAU"
        except Exception as erreur:
            print("Menu (mises en avant) :", erreur)
        self._vedettes = (maintenant, vedettes)
        return vedettes

    def _hauteurs_menu(self, entrees):
        """Hauteur de chaque ligne du menu ; resserrées si la fenêtre est trop petite (ancien réacteur, grande échelle)."""
        s = self.s
        hauteurs = [(12 * s if choix is None else 22 * s if choix == 0 else 29 * s) for choix, _, _ in entrees]
        dispo = self.h - 62 * s
        total = sum(hauteurs)
        if total > dispo:
            f = max(0.7, dispo / total)
            hauteurs = [h * f for h in hauteurs]
        return hauteurs

    def _ouvrir_menu(self, pos, mode=None):
        s = self.s
        largeur = (214 if mode == "edition" else 236) * s
        hauteur = 44 * s + sum(self._hauteurs_menu(self._entrees_menu(mode or ""))) + 10 * s
        x = max(4 * s, min(pos[0], self.w - largeur - 4 * s))
        y = max(4 * s, min(pos[1], self.h - hauteur - 4 * s))
        self._menu_ouvert = {"rect": pygame.Rect(int(x), int(y), int(largeur), int(hauteur)), "depuis": time.time(),
                             "zones": [], "mode": mode or "", "pos": pos}
        user32.SetForegroundWindow(self.hwnd)

    def _texte_visible(self):
        """Ce que montre la fenêtre de discussion : la demande en cours d'écriture, sinon la dernière demande ou réponse."""
        if self._saisie:
            return self._saisie
        return str(getattr(self.src, "texte_actuel", "") or "")

    def _edition(self, choix):
        """Coller, Copier, Couper, Tout effacer : le menu du clic droit dans la fenêtre de discussion (1.82)."""
        if choix == 20:
            self._ouvrir_saisie()
            colle = " ".join(_presse_papiers().split())
            self._saisie = ((self._saisie or "") + colle)[:LONGUEUR_SAISIE]
        elif choix in (21, 22):
            texte = self._texte_visible()
            if texte:
                _copier_presse_papiers(texte)
            if choix == 22 and self._saisie:
                self._saisie = ""
        elif choix == 23:
            if self._saisie is not None:
                self._saisie = ""
        elif choix == 24:
            self._ouvrir_menu(self._menu_ferme_pos or (0, 0))

    def _clic_menu(self, pos):
        """Un clic pendant que le menu est ouvert : choisit une entrée, ou referme le menu."""
        menu, self._menu_ouvert = self._menu_ouvert, None
        self._menu_ferme_pos = menu.get("pos")
        for choix, zone in menu["zones"]:
            if zone.collidepoint(pos):
                if choix >= 20:
                    self._edition(choix)
                else:
                    self._menu(choix)
                return

    def _dessiner_menu(self, surf, teinte, blanc):
        menu = getattr(self, "_menu_ouvert", None)
        if menu is None:
            return
        s = self.s
        # le menu se referme si on passe à une autre fenêtre
        if (time.time() - menu["depuis"] > 0.4
                and (user32.GetForegroundWindow() & 0xFFFFFFFF) != (self.hwnd & 0xFFFFFFFF)):
            self._menu_ouvert = None
            return
        apparition = min(1.0, (time.time() - menu["depuis"]) / 0.15)
        douce = (1 - (1 - apparition) ** 3)
        r = menu["rect"].copy()
        r.y += int((1 - douce) * 8 * s)
        if not hasattr(self, "police_icone"):
            self.police_icone = pygame.font.SysFont("segoemdl2assets", int(12 * s))
            self.police_menu = pygame.font.SysFont("segoeui", int(11.5 * s))
            self.police_menu_titre = pygame.font.SysFont("segoeui", int(9.5 * s), bold=True)
        police_hud = self._police_hud(9.5 * s)
        police_rubrique = self._police_hud(8.2 * s)
        police_pastille = self._police_hud(7.2 * s)
        arrondi = int(12 * s)
        fond_verre = tuple(int(c) for c in _melange(self.fond, teinte(1.0), 0.07))
        # 1) ombre douce, puis une plaque de verre sombre qui s'éclaire vers le haut (comme les fenêtres du réacteur)
        for i in range(4, 0, -1):
            pygame.draw.rect(surf, tuple(int(c) for c in _melange(self.fond, (0, 0, 0), 0.12 * (5 - i))),
                             r.inflate(int(i * 2 * s), int(i * 2 * s)).move(0, int(3 * s)), border_radius=arrondi + int(i * s))
        pygame.draw.rect(surf, fond_verre, r, border_radius=arrondi)
        haut_clair = _melange_ent(fond_verre, teinte(1.0), 0.10)
        for yy in range(int(70 * s)):
            f = (1 - yy / (70 * s)) ** 2
            pygame.draw.line(surf, _melange_ent(fond_verre, haut_clair, f), (r.x + arrondi // 2, r.y + 2 + yy),
                             (r.right - arrondi // 2, r.y + 2 + yy))
        pygame.draw.rect(surf, teinte(0.55), r, max(1, int(1.2 * s)), border_radius=arrondi)
        n_reflet = 20                                       # reflet lumineux sur le bord du haut
        for i in range(n_reflet):
            u = i / n_reflet
            f = max(0.0, 1 - abs(u - 0.35) / 0.45) ** 1.5
            pygame.draw.line(surf, teinte(0.55 + 0.45 * f, blanc if f > 0.6 else None),
                             (r.x + arrondi + (r.width - 2 * arrondi) * u, r.y),
                             (r.x + arrondi + (r.width - 2 * arrondi) * (u + 1 / n_reflet), r.y), max(1, int(1.2 * s)))
        if getattr(self, "_holo_doux", False):              # Mode Holo : le bord rayonne doucement sur le Bureau
            lum = self._lum
            pygame.draw.rect(lum, teinte(0.30 * douce), r.inflate(int(6 * s), int(6 * s)), max(3, int(5 * s)),
                             border_radius=arrondi + int(3 * s))
        # 2) en-tête : un petit réacteur, « JARVIS » et la version
        cx_l, cy_l = r.x + 22 * s, r.y + 22 * s
        pygame.draw.circle(surf, teinte(0.18), (cx_l, cy_l), 9 * s)
        pygame.draw.circle(surf, teinte(0.85), (cx_l, cy_l), 9 * s, max(1, int(1.2 * s)))
        orbite = pygame.Rect(0, 0, int(26 * s), int(8 * s))
        orbite.center = (int(cx_l), int(cy_l))
        pygame.draw.ellipse(surf, teinte(0.7, blanc), orbite, max(1, int(s)))
        pygame.draw.circle(surf, teinte(1.0, blanc), (cx_l, cy_l), 3 * s)
        titre = self._texte(police_hud, "J A R V I S", teinte(0.95, blanc))
        surf.blit(titre, titre.get_rect(midleft=(r.x + 40 * s, cy_l - 1 * s)))
        version = self._texte(police_rubrique, "VERSION " + str(jarvis_claude.VERSION), teinte(0.55))
        surf.blit(version, version.get_rect(midright=(r.right - 14 * s, cy_l)))
        pygame.draw.line(surf, teinte(0.9), (r.x + 14 * s, r.y + 38 * s), (r.x + 52 * s, r.y + 38 * s), max(1, int(2 * s)))
        for i in range(12):
            u0, u1 = i / 12, (i + 1) / 12
            pygame.draw.line(surf, teinte(0.35 * (1 - u0)), (r.x + 54 * s + (r.width - 68 * s) * u0, r.y + 38 * s),
                             (r.x + 54 * s + (r.width - 68 * s) * u1, r.y + 38 * s), 1)
        # 3) les entrées, rangées par rubriques
        souris = pygame.mouse.get_pos()
        vedettes = self._menu_vedettes() if menu.get("mode") != "edition" else {}
        y = r.y + 44 * s
        zones = []
        entrees = self._entrees_menu()
        for (choix, icone, libelle), haut in zip(entrees, self._hauteurs_menu(entrees)):
            if choix is None:
                pygame.draw.line(surf, teinte(0.20), (r.x + 14 * s, y + haut / 2), (r.right - 14 * s, y + haut / 2), 1)
                y += haut
                continue
            if choix == 0:                                   # titre de rubrique, petit et espacé
                rub = self._texte(police_rubrique, libelle, teinte(0.62))
                surf.blit(rub, rub.get_rect(bottomleft=(r.x + 16 * s, y + haut - 5 * s)))
                y += haut
                continue
            zone = pygame.Rect(int(r.x + 7 * s), int(y), int(r.width - 14 * s), int(haut - 2 * s))
            zones.append((choix, zone))
            survol = zone.collidepoint(souris)
            rouge = choix == 2
            vedette = vedettes.get(choix)
            if survol:
                accent = (255, 90, 90) if rouge else teinte(1.0)
                fond_survol = (95, 26, 36) if rouge else teinte(0.20)
                pygame.draw.rect(surf, fond_survol, zone, border_radius=int(8 * s))
                for xx in range(int(zone.width * 0.5)):          # la lumière du trait se diffuse vers la droite
                    f = (1 - xx / (zone.width * 0.5)) ** 2
                    pygame.draw.line(surf, _melange_ent(fond_survol, accent, 0.25 * f), (zone.x + xx, zone.y + 4 * s),
                                     (zone.x + xx, zone.bottom - 4 * s))
                pygame.draw.rect(surf, _melange_ent(fond_survol, accent, 0.55), zone, max(1, int(s)), border_radius=int(8 * s))
                pygame.draw.line(surf, accent, (zone.x + 3 * s, zone.y + 7 * s), (zone.x + 3 * s, zone.bottom - 7 * s),
                                 max(2, int(2.5 * s)))
            elif vedette:                                     # mis en avant : un contour qui respire doucement
                k = 0.5 + 0.5 * math.sin(time.time() * 3.0)
                pygame.draw.rect(surf, teinte(0.25 + 0.35 * k), zone, max(1, int(s)), border_radius=int(8 * s))
            couleur = (255, 130, 130) if rouge else (blanc if survol or vedette else teinte(0.88, blanc))
            ic = self._texte(self.police_icone, icone, (255, 110, 110) if rouge else teinte(1.0 if survol or vedette else 0.8))
            surf.blit(ic, ic.get_rect(center=(zone.x + 21 * s, zone.centery)))
            lib = self._texte(self.police_menu, libelle, couleur)
            surf.blit(lib, lib.get_rect(midleft=(zone.x + 40 * s, zone.centery)))
            if vedette:                                       # petite pastille « GRATUIT » / « NOUVEAU »
                txt = self._texte(police_pastille, vedette, (10, 12, 18))
                pastille = txt.get_rect(midright=(zone.right - 12 * s, zone.centery)).inflate(int(10 * s), int(5 * s))
                pygame.draw.rect(surf, teinte(1.0, blanc), pastille, border_radius=pastille.height // 2)
                surf.blit(txt, txt.get_rect(center=pastille.center))
            y += haut
        menu["zones"] = zones

    def _menu(self, choix):
        """Ce qu'on a choisi dans le menu du clic droit."""
        if choix == 3:
            try:
                import jarvis_reglages_ui
                jarvis_reglages_ui.ouvrir()
            except Exception as erreur:
                print("Réglages indisponibles :", erreur)
        elif choix in (7, 8, 9, 10):              # un raccourci : les Réglages, ouverts directement sur cette page
            try:
                import jarvis_reglages_ui
                jarvis_reglages_ui._fenetre["page"] = {7: "Assistance", 8: "Assistants", 9: "Mémoire", 10: "Apparence"}[choix]
                jarvis_reglages_ui.ouvrir()
            except Exception as erreur:
                print("Réglages indisponibles :", erreur)
        elif choix == 1:
            jarvis_claude.oublier_conversation()
        elif choix in (5, 6):
            try:
                import jarvis_rapports_ui
                jarvis_rapports_ui.ouvrir_message("probleme" if choix == 5 else "idee")
            except Exception as erreur:
                print("Fenêtre de message indisponible :", erreur)
        elif choix == 4:
            jarvis_claude.regler_micro(not jarvis_claude.micro_coupe, total=True)   # 2.20 : par le menu, coupure entière
            print("(Micro coupé par le menu du réacteur.)" if jarvis_claude.micro_coupe else "(Micro rallumé par le menu.)")
        elif choix == 2:
            print("(Arrêt demandé par le menu du réacteur.)")
            try:
                jarvis_claude.remonter_son()       # un son baissé pendant une écoute ne reste pas baissé
            except Exception:
                pass
            self.fermer(0)

    def fermer(self, code=0, quitter=True):
        """Le réacteur se referme. Avec quitter=True, Jarvis s'arrête ensuite avec ce code de sortie
        (sinon c'est celui qui a demandé la fermeture qui s'en charge, par exemple « redémarre-toi »)."""
        if self._fermeture is None:
            self._fermeture, self._sortie, self._quitter = time.time(), code, quitter

    def _survol(self):
        """Vrai si la souris est sur le réacteur (ou sur toute la fenêtre quand il est déployé)."""
        x, y = self._curseur()
        fx, fy = self._position()
        if self._forme > 0.5:
            return fx <= x <= fx + self.w and fy <= y <= fy + self.h
        rayon = self.d / 2 * (TAILLE_DISCRETE + 0.1)
        zone = self._zone_compacte
        if zone is not None and zone.collidepoint(x - fx, y - fy):
            return True
        return math.hypot(x - (fx + self.w / 2), y - (fy + self.yr + self.d / 2)) <= rayon

    # ---------- Écrire à Jarvis ----------

    def _ouvrir_saisie(self):
        """Un clic dans la fenêtre de discussion : on peut écrire sa demande."""
        self._clic_saisie = time.time()      # le curseur s'affiche aussitôt, même si une réponse est encore à l'écran
        if self._saisie is None:
            self._saisie = ""
            print("(Fenêtre de discussion : clic, prête pour une demande écrite.)")
        self._saisie_touche = self._saisie_clavier = time.time()
        _fermer_menu_demarrer()
        try:
            user32.SetForegroundWindow(self.hwnd)          # les touches du clavier arrivent ici
            # La toute première fois que la fenêtre passait au premier plan, Windows ne lui donnait pas le
            # clavier pour de bon : les touches arrivaient, mais pas les lettres. On le lui donne nous-mêmes.
            _clavier.SetFocus(ctypes.c_void_p(self.hwnd))
        except Exception as erreur:
            print("Fenêtre de discussion (clavier) :", erreur)

    def _fermer_saisie(self):
        self._saisie = None

    def _envoyer_saisie(self):
        """Entrée : la phrase part chez Jarvis. Elle reste affichée jusqu'à sa réponse, qui la remplace."""
        texte = " ".join((self._saisie or "").split())
        self._saisie = ""
        self._saisie_touche = time.time()
        if not texte:
            return
        self._message(texte)
        try:
            jarvis_claude.ecrire(texte)
        except Exception as erreur:
            print("Demande écrite :", erreur)

    def _touche(self, ev):
        """Une touche pendant qu'on écrit : Entrée envoie, Échap annule, Retour arrière efface, Ctrl+V colle."""
        self._saisie_touche = time.time()
        controle = bool(ev.mod & pygame.KMOD_CTRL) and not ev.mod & pygame.KMOD_ALT     # AltGr = Ctrl+Alt
        if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._envoyer_saisie()
        elif ev.key == pygame.K_ESCAPE:
            self._fermer_saisie()
        elif ev.key == pygame.K_BACKSPACE:
            if controle:                                   # Ctrl + Retour arrière : le dernier mot
                self._saisie = re.sub(r"\S+\s*$", "", self._saisie)
            else:
                self._saisie = self._saisie[:-1]
        elif ev.key == pygame.K_v and controle:
            colle = " ".join(_presse_papiers().split())
            self._saisie = (self._saisie + colle)[:LONGUEUR_SAISIE]
        elif ev.key == pygame.K_c and controle:            # 1.82 : Ctrl+C copie ce qui est écrit (ou la réponse affichée)
            texte = self._texte_visible()
            if texte:
                _copier_presse_papiers(texte)
        elif ev.key == pygame.K_x and controle:            # Ctrl+X : copie puis efface ce qui est écrit
            if self._saisie:
                _copier_presse_papiers(self._saisie)
                self._saisie = ""

    def _evenements(self):
        global demande_saisie
        if demande_saisie:                                 # raccourci Ctrl + Alt + J
            demande_saisie = False
            self._dernier_eveil = time.time()              # sort du mode discret : la discussion se déploie
            self._ouvrir_saisie()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                __import__("jarvis_incidents").sortir(0)
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and getattr(self, "_menu_ouvert", None):
                self._clic_menu(ev.pos)                    # menu ouvert : on choisit, ou on le referme
            elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE and getattr(self, "_menu_ouvert", None):
                self._menu_ouvert = None
            elif (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and getattr(self, "_zone_discord", None)
                  and self._zone_discord.collidepoint(ev.pos)):
                self._appui_discord = self._zone_discord
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and getattr(self, "_appui_discord", None):
                zone, self._appui_discord = self._appui_discord, None
                if zone == self._zone_discord and zone.collidepoint(ev.pos):
                    __import__("jarvis_discord").clic()
            elif (ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and getattr(self, "_zone_soutien", None) is not None
                  and self._zone_soutien.collidepoint(ev.pos)):
                self._appui_soutien = True                 # 2.14 : la pastille « Soutenir Jarvis » (pas la saisie)
            elif (ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and getattr(self, "_appui_soutien", False)):
                self._appui_soutien = False
                zone = getattr(self, "_zone_soutien", None)
                if zone is not None and zone.collidepoint(ev.pos):
                    threading.Thread(target=__import__("jarvis_soutien").ouvrir_page, daemon=True).start()
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                zone = self._zone_discussion
                if zone is not None and zone.collidepoint(ev.pos):
                    self._ouvrir_saisie()                  # clic dans la discussion : on écrit
                else:
                    if not self._saisie:
                        self._fermer_saisie()
                    self.glisse = (self._curseur(), self._position())
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.glisse:
                self.glisse = None
                self.enregistrer_position()   # la position est retenue pour les prochains démarrages
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 3:
                zone = self._zone_discussion          # 1.82 : dans la fenêtre de discussion, copier / coller
                self._ouvrir_menu(ev.pos, "edition" if zone is not None and zone.collidepoint(ev.pos) else None)
            elif ev.type == pygame.TEXTINPUT and self._saisie is not None:
                self._saisie = (self._saisie + ev.text)[:LONGUEUR_SAISIE]
                self._saisie_touche = time.time()
            elif ev.type == pygame.KEYDOWN and self._saisie is not None:
                self._touche(ev)
        if self._saisie is not None:
            maintenant = time.time()
            # On a cliqué ailleurs sans rien écrire : la saisie se referme (après 2 secondes sans le clavier,
            # pour ne pas la refermer sur un simple aller-retour entre deux fenêtres).
            if (user32.GetForegroundWindow() & 0xFFFFFFFF) == (self.hwnd & 0xFFFFFFFF):
                self._saisie_clavier = maintenant
            elif not self._saisie and maintenant - self._saisie_clavier > 2:
                self._fermer_saisie()
            # Une demande commencée puis laissée de côté est abandonnée au bout d'une minute
            if self._saisie is not None and maintenant - self._saisie_touche > ABANDON_SAISIE:
                self._fermer_saisie()
        if self.glisse:
            if not pygame.mouse.get_pressed()[0]:
                self.glisse = None
            else:
                (cx0, cy0), (fx0, fy0) = self.glisse
                cx, cy = self._curseur()
                user32.SetWindowPos(self.hwnd, 0, fx0 + cx - cx0, fy0 + cy - cy0, 0, 0,
                                    0x0001 | 0x0004 | 0x0010)

    # ---------- Dessin ----------

    def _texte(self, police, texte, couleur):
        cle = (id(police), texte, couleur)
        image = self._textes.get(cle)
        if image is None:
            if len(self._textes) > 400:
                self._textes.clear()
            image = self._textes[cle] = police.render(texte, True, couleur)
        return image

    def _filament(self, cx, cy, rayon, amp, harmoniques):
        onde = 0.0
        for k, poids, ph in harmoniques:
            sk, ck = self.harm[k]
            onde = onde + sk * (poids * math.cos(ph)) + ck * (poids * math.sin(ph))
        r = rayon * (1 + amp * onde)
        return np.column_stack((cx + r * self.cos_t, cy + r * self.sin_t))

    def image(self):
        voulue = self._echelle_voulue()
        if self._holo_actif() != getattr(self, "_holo_vu", HOLO):
            try:
                self._changer_echelle(self._echelle)
                if not self._holo_actif():
                    # Les tampons Holo ne servent plus tant que le mode léger est actif.
                    for cle in ("_lum", "_verre", "_holo_lignes", "_holo_surface", "_holo_fixe", "_holo_tampon",
                                "_holo_ombre", "_holo_globe_gris", "_holo_globe_tampon", "_holo_calque_reacteur",
                                "_holo_masque_reacteur", "_cache_lueurs", "_poids_lueurs", "_base_lueurs",
                                "_sprites_holo_poses", "_poids_sprites"):
                        self.__dict__.pop(cle, None)
            except Exception as erreur:
                print("Mode Holo :", erreur)
        if abs(voulue - self._echelle) > 0.01:
            try:
                self._changer_echelle(voulue)
            except Exception as erreur:
                print("Taille du réacteur :", erreur)
        src, s, surf = self.src, self.s, self.ecran
        e = src.etat_actuel
        maintenant = time.time()
        dt = max(0.0, min(0.25, maintenant - self.t_prec))   # (l'horloge de Windows peut reculer : plantage vu le 30/11)
        self.t_prec = maintenant
        self._dt_holo = dt
        t = maintenant - self.t0
        # Un rappel sonne : l'alerte dure au moins 5 secondes, même si Jarvis a fini de parler
        if e == "rappel" and self._etat_prec != "rappel":
            self._alerte = maintenant
        alerte = maintenant - self._alerte
        if FETES:
            self._detecter_fete(maintenant)
        vigilance = jarvis_vigilance.animation
        if vigilance and maintenant - vigilance[0] >= DUREE_VIGILANCE:
            vigilance = None
        if vigilance and vigilance[0] != self._vigilance_vue:
            self._vigilance_vue = vigilance[0]
            self._message("Vigilance " + jarvis_vigilance.COULEURS.get(vigilance[1], "") + " : "
                          + ", ".join(vigilance[2]))
        self._vigilance = vigilance
        if alerte < DUREE_ALERTE and e in ("veille", "pause", "reponse"):
            e = "rappel"
        self._en_alerte = e == "rappel"
        cible, vitesse, _, titre = src.ETATS[e]
        cible = _rgb(cible)
        palette = getattr(src, "COULEURS_VEILLE", None)
        if e == "veille" and palette:                  # veille : les couleurs défilent lentement
            cible = _degrade([_rgb(c) for c in palette], t / max(1.0, getattr(src, "CYCLE_VEILLE", 12)))
        if vigilance and e in ("veille", "pause", "reponse", "rappel"):    # alerte météo : couleur de la vigilance
            cible = COULEURS_VIGILANCE.get(vigilance[1], cible)
            if e in ("veille", "pause"):
                titre = "Alerte météo"
        self._micro_coupe = bool(getattr(jarvis_claude, "micro_coupe", False)) and e in ("veille", "pause")
        # 2.20 : coupure entière : le rappel « clic droit pour rallumer » reste affiché tout le temps, quel que soit l'état
        self._micro_total = bool(getattr(jarvis_claude, "micro_coupe", False)
                                 and getattr(jarvis_claude, "micro_total", False))
        if self._micro_total and getattr(self, "_cachee", False):  # micro coupé : seul le clic droit le rallume, donc jamais caché
            self._cachee = False
            user32.ShowWindow(self.hwnd, 8)
        if self._micro_coupe:
            titre = "Micro coupé"
        elif e == "erreur" and getattr(jarvis_claude, "raison_erreur", ""):
            titre = jarvis_claude.raison_erreur          # « Pas de micro » plutôt qu'« Erreur »
        elif e in ("veille", "pause") and getattr(jarvis_claude, "occupation", ""):
            titre = jarvis_claude.occupation             # 2.23 (n° 72) : « Installe VLC »
        elif e in ("veille", "pause") and self._sans_reseau(t):
            titre += " · sans réseau"
        self.couleur = _melange(self.couleur, cible, 1 - math.exp(-dt * 4))
        base = self.couleur
        if e == "erreur":
            base = _melange(base, self.fond, 0.45 + 0.45 * math.sin(t * 6))
        fond = self.fond
        blanc = _melange(base, (255, 255, 255), 0.55)

        memo_teintes = {}

        def teinte(force, vers=None):
            q = int(force * 64 + 0.5)
            q = 0 if q < 0 else 64 if q > 64 else q
            cle = (q, vers)
            try:
                c = memo_teintes.get(cle)
            except TypeError:                       # (couleur passée en liste : pas de mémoire)
                r, g, b = _melange(fond, vers or base, q / 64)
                return int(r), int(g), int(b)
            if c is None:
                r, g, b = _melange(fond, vers or base, q / 64)
                c = memo_teintes[cle] = (int(r), int(g), int(b))
            return c

        # L'anneau suit le vrai son : la voix de Jarvis quand il répond, le micro quand il écoute
        self._voix += (min(1.0, jarvis_voix.niveau * 1.6) - self._voix) * (1 - math.exp(-dt * 18))
        self._micro += (min(1.0, jarvis_claude.niveau_micro * 5) - self._micro) * (1 - math.exp(-dt * 10))
        voix = 0.0
        if e == "reponse":
            voix = self._voix
            amplitude, eclat = 0.08 + 0.24 * voix, 0.85 + 0.15 * voix
        elif e == "ecoute":
            amplitude, eclat = 0.11 + 0.16 * self._micro, 1.0
        elif e == "traitement":
            amplitude, eclat = 0.16, 1.0
        elif e == "erreur":
            amplitude, eclat = 0.20, 0.95
        elif e == "rappel":
            # la voix de Jarvis anime aussi l'anneau pendant qu'il annonce le rappel
            amplitude, eclat = 0.14 + 0.2 * self._voix + 0.05 * math.sin(t * 8), 1.0
        elif e == "veille" and getattr(src, "COULEURS_VEILLE", None):
            amplitude, eclat = 0.10, 0.95          # couleurs Vice City : plus vives qu'une veille ordinaire
        else:
            amplitude, eclat = 0.10, 0.8
        # Le son du PC (musique, vidéo) fait danser le réacteur en veille
        brut = min(1.0, jarvis_claude.niveau_musique * 1.4) if DANSE_MUSIQUE and e in ("veille", "pause") else 0.0
        self._musique += (brut - self._musique) * (1 - math.exp(-dt * (22 if brut > self._musique else 5)))
        if self._musique > 0.02:
            amplitude += FORCE_DANSE * self._musique
            eclat = min(1.0, eclat + 0.25 * self._musique)
        # La nuit, en veille, il se fait plus doux
        if DOUX_LA_NUIT and e in ("veille", "pause") and self._est_nuit(maintenant):
            eclat *= DOUCEUR_NUIT
        if jarvis_famille.dodo["actif"] and e in ("veille", "pause"):     # l'enfant dort : lumière très douce
            eclat *= 0.4
            amplitude *= 0.5
        self._amp += (amplitude - self._amp) * (1 - math.exp(-dt * 14))
        amplitude = self._amp
        self.angle += vitesse * 0.6 * dt
        ph = self.angle

        if src.etat_actuel != self._etat_prec:
            e_vrai = src.etat_actuel
            if e_vrai == "ecoute" or (e_vrai == "reponse" and self._etat_prec != "traitement"):
                self._onde = maintenant
            if e_vrai == "arret":
                self.fermer(quitter=False)
            # Jarvis se remet à écouter : l'ancienne réponse s'efface (un texte tout neuf, lui, reste)
            if (e_vrai == "ecoute" and src.texte_actuel and not getattr(src, "texte_en_direct", False)
                    and maintenant - src.texte_depuis > 0.5):
                src.texte_actuel = ""
            self._etat_prec = e_vrai

        # Le texte de la discussion reste tant que Jarvis écoute, réfléchit ou parle, puis encore un moment
        if src.etat_actuel not in ("veille", "pause", "demarrage"):
            self._fin_active = maintenant
        self._reste_texte = max(src.texte_depuis + getattr(src, "duree_texte", src.DUREE_TEXTE),
                                self._fin_active + 8) - maintenant if src.texte_actuel else 0.0
        if src.texte_actuel and self._reste_texte <= 0:
            src.texte_actuel = ""
        ecrit = self._saisie is not None

        # Taille du réacteur : discret en veille, normal dès qu'il se passe quelque chose
        en_fete = self._fete is not None and maintenant - self._fete[0] < DUREE_FETE
        actif = (e not in ("veille", "pause") or self.glisse is not None or alerte < DUREE_ALERTE or en_fete
                 or self._vigilance is not None or ecrit
                 or getattr(self, "_menu_ouvert", None) is not None
                 or self._reste_texte > 0)
        if actif:
            self._dernier_eveil = maintenant
        deploye = (not MODE_DISCRET or DELAI_DISCRET <= 0 or actif
                   or maintenant - getattr(self, "_dernier_eveil", self.t0 if ASTRA and self._holo_actif() else maintenant) < DELAI_DISCRET
                   or self._survol())
        self._forme += ((1.0 if deploye else 0.0) - self._forme) * (1 - math.exp(-dt * (9 if deploye else 4)))
        k = TAILLE_DISCRETE + (1 - TAILLE_DISCRETE) * self._forme
        naissance = min(1.0, t / DUREE_NAISSANCE)
        # Au lancement, le réacteur prend vite sa taille, puis s'allume couche par couche :
        # la couronne, le disque, les filaments du bord, ceux de l'intérieur, et enfin le cœur
        k *= 1 - (1 - min(1.0, t / (DUREE_NAISSANCE * 0.35))) ** 3

        def couche(debut, fin):
            if naissance >= 1:
                return 1.0
            x = max(0.0, min(1.0, (naissance - debut) / (fin - debut)))
            return x * x * (3 - 2 * x)
        self._naissance_couronne = couche(0.0, 0.35)
        if naissance < 1 and naissance >= 0.72 and not getattr(self, "_coeur_allume", False):
            self._coeur_allume = True
            self._onde = maintenant                        # le cœur s'allume : une onde part vers le bord
        if self._fermeture is not None:                    # à l'arrêt, il se referme
            k *= max(0.0, 1 - (maintenant - self._fermeture) / DUREE_FERMETURE) ** 2
        self._naissance = naissance
        self._k = k
        s = s * (0.55 + 0.45 * min(1.0, k))                # traits et points un peu plus fins quand il est petit

        cx, cy = self.w / 2, self.yr + self.d / 2
        self._zone_discussion = None
        if k < 0.03:                                       # trop petit pour être dessiné
            surf.fill(CLE)
            return
        Rext = (self.d / 2 - 2 * self.s) * k   # bord de la couronne de graduations
        R = Rext * 0.83                    # le réacteur lui-même
        R0 = R * 0.68
        ligne, aaligne, cercle = pygame.draw.lines, pygame.draw.aalines, self._cercle
        gx, gy = self._suivre_regard(cx, cy, R, dt)    # le cœur se tourne un peu vers la souris
        # Réacteur rétréci (veille) : un point sur deux suffit à tracer les filaments, les courbes restent
        # aussi lisses à cette taille et le dessin coûte moins cher
        fin = 2 if self._k < 0.6 else 1
        surf.fill(CLE)
        # Mode Holo : la table et le dos des anneaux sont dessinés à part, puis posés autour du réacteur (après
        # son halo, qui efface tout ce qui dépasse de son contour)
        holo_fond = None
        self._holo_doux = self._holo_actif() and self._douce
        if ASTRA and self._holo_actif():
            if getattr(self, '_astra', None) is None:
                for cle in ("_holo_fixe", "_holo_tampon", "_holo_ombre", "_holo_globe_gris", "_holo_globe_tampon",
                            "_holo_calque_reacteur", "_holo_masque_reacteur", "_sprites_holo_poses", "_poids_sprites",
                            "_cache_lueurs", "_poids_lueurs", "_base_lueurs", "_halo_etendu", "_halo_reduit", "_cle_halo"):
                    self.__dict__.pop(cle, None)
                self._astra = _projection_astra()
            self._temps_astra = getattr(self, '_temps_astra', 0.) + dt * (
                .62 if e == 'veille' else 1.36 if e == 'reponse' else 1.08)
            tons = [_rgb(v) for v in (getattr(src,'COULEURS_VEILLE',None) or ())[:3]]
            if len(tons) < 3 or e != 'veille':
                tons = [teinte(1), teinte(1,blanc), teinte(.86)]
            image = self._astra(self._temps_astra, gx, gy, amplitude, tons, eclat * naissance)
            taille = surf.get_size()
            if self._holo_doux:
                if getattr(self, '_lum', None) is None or self._lum.get_size() != taille:
                    self._lum, self._verre = pygame.Surface(taille), pygame.Surface(taille)
                self._lum.fill((0,0,0))
                self._verre.fill((0,0,0))
            facteur = Rext / 177
            dimensions = (max(1,round(546*facteur)),max(1,round(434*facteur)))
            dest = self._lum if self._holo_doux else surf
            if getattr(self, '_astra_image', None) is None or self._astra_image.get_size()!=dimensions:
                self._astra_image = pygame.Surface(dimensions)
            pygame.transform.scale(image, dimensions, self._astra_image)
            self._astra_image.set_colorkey(None if self._holo_doux else (0,0,0))
            dest.blit(self._astra_image,(int(cx-273*facteur),int(cy-199*facteur)))
        else:
            if getattr(self, '_astra', None) is not None:
                self._astra = self._astra_image = None
            if self._holo_doux:
                taille = surf.get_size()
                if getattr(self, "_lum", None) is None or self._lum.get_size() != taille:
                    self._lum, self._verre = pygame.Surface(taille), pygame.Surface(taille)
                self._lum.fill((0, 0, 0))
                self._verre.fill((0, 0, 0))
                self._holo(self._lum, teinte, blanc, eclat, t, cx, cy, Rext, "arriere")
            elif self._holo_actif():
                holo_fond = getattr(self, "_holo_surface", None)
                if holo_fond is None or holo_fond.get_size() != surf.get_size():
                    holo_fond = self._holo_surface = pygame.Surface(surf.get_size())
                    holo_fond.set_colorkey(CLE)
                holo_fond.fill(CLE)
                self._holo(holo_fond, teinte, blanc, eclat, t, cx, cy, Rext, "arriere")

            # Fond : le contour du disque ondule lui aussi (il n'est plus un cercle fixe),
            # puis dégradé sombre, plus lumineux au centre
            ondulation = 0.022 + amplitude * 0.12
            contour = self._filament(cx, cy, R * 0.975, ondulation,
                                     [(4, 0.6, ph * 0.7), (7, 0.4, -ph * 1.1)])
            c_fond, c_bord = couche(0.12, 0.4), couche(0.3, 0.55)
            c_fil, c_coeur = couche(0.45, 0.75), couche(0.68, 0.95)
            # Pygame parcourt les séquences point par point. Convertir en bloc une seule fois
            # évite de reconstruire des milliers de petits tableaux pour chaque trait.
            bord_liste = contour.tolist()
            pygame.draw.polygon(surf, teinte(0.03 * c_fond), bord_liste)
            aaligne(surf, teinte(0.22 * eclat * c_fond), True, bord_liste)
            for k in range(1, 7):
                pygame.draw.circle(surf, teinte((0.03 + k * 0.022 * eclat) * c_fond), (cx, cy), R * (7 - k) / 7)

            if RELIEF and c_fond > 0.05:
                # Relief : le disque est une lentille de verre bombée. Le bord suit le vrai contour (qui ondule) :
                # clair en haut à gauche, sombre en bas à droite, et un reflet de verre en croissant près du haut.
                n_c = len(contour)
                # le dôme : des disques de plus en plus petits et clairs, décalés vers la lumière (haut à gauche)
                for i in range(1, 6):
                    f = i / 5
                    rr = R * (0.97 - 0.80 * f)
                    dec = R * 0.30 * f
                    pygame.draw.circle(surf, _melange_ent(teinte(0.05 + 0.18 * f * eclat), blanc, 0.07 * f * eclat * c_fond),
                                       (cx - dec * 0.72, cy - dec * 0.82), rr)

            # Anneau extérieur : fins filaments qui ondulent au bord du cercle
            for f in range(src.NB_FILAMENTS_BORD if c_bord > 0 else 0):
                phi = f * 2.2
                pts = self._filament(cx, cy, R * (0.925 - 0.014 * f), ondulation,
                                     [(4, 0.6, ph * 0.7 + phi), (7, 0.4, -ph * 1.1 + 2 * phi)])
                trace = pts[::fin].tolist()
                ligne(surf, teinte(0.12 * eclat * c_bord), True, trace, max(2, int(3 * s)))
                aaligne(surf, teinte((0.35 + 0.2 * math.sin(t * 0.8 + phi)) * eclat * c_bord), True, trace)

            # Filaments intérieurs, qui tournent en sens inverse
            for f in range(src.NB_FILAMENTS_INT if c_fil > 0 else 0):
                phi = f * 1.9
                pts = self._filament(cx + gx * 0.5, cy + gy * 0.5, R0 * (0.50 + 0.03 * f), amplitude * 0.8,
                                     [(2, 0.6, -ph * 0.8 + phi), (4, 0.4, ph * 0.5 + 2 * phi)])
                force = (0.35 + 0.15 * math.sin(t * 0.9 + phi)) * eclat * c_fil
                trace = pts[::fin].tolist()
                ligne(surf, teinte(0.3 * force), True, trace, max(2, int(3 * s)))
                aaligne(surf, teinte(force), True, trace)

            # Poussière lumineuse à l'intérieur de l'anneau
            for q in self.poussiere:
                if e == "ecoute":
                    q["r"] -= 0.12 * q["v"] * dt
                    q["a"] += 0.4 * q["v"] * dt
                    if q["r"] < 0.12:
                        q["r"], q["a"] = 0.52, random.uniform(0, 6.3)
                elif e == "reponse":
                    q["r"] += (0.06 + 0.3 * voix) * q["v"] * dt
                    q["a"] += 0.3 * q["v"] * dt
                    if q["r"] > 0.52:
                        q["r"], q["a"] = 0.14, random.uniform(0, 6.3)
                elif e == "traitement":
                    q["a"] += 2.2 * q["v"] * dt
                else:
                    q["a"] += 0.15 * q["v"] * dt
                scint = 0.5 + 0.5 * math.sin(t * 3 * q["v"] + q["p"])
                bord = min(1.0, (0.55 - q["r"]) / 0.1, (q["r"] - 0.1) / 0.06)
                force = max(0.0, scint * bord) * eclat * c_coeur
                if force > 0.1:
                    r = q["r"] * R0
                    cercle(surf, teinte(force * 0.9, blanc),
                           (cx + gx * 0.4 + r * math.cos(q["a"]), cy + gy * 0.4 + r * math.sin(q["a"])),
                           (0.7 + 0.7 * scint) * s)

            # Cœur lumineux
            rc = R * (0.10 + 0.05 * voix) if e == "reponse" else R * (0.10 + 0.01 * math.sin(t * 3))
            rc *= 1 + 0.45 * self._musique                     # il bat au rythme de la musique
            rc *= 0.3 + 0.7 * c_coeur                          # au lancement, le cœur grossit en s'allumant
            xc, yc = cx + gx, cy + gy
            for k, force in ((1.6, 0.10), (1.25, 0.2), (1.0, 0.32)):
                cercle(surf, teinte(force * eclat * c_coeur), (xc, yc), rc * k)
            cercle(surf, teinte(0.8 * eclat * c_coeur), (xc, yc), rc, max(1, int(1.2 * s)))
            if e == "traitement":
                r = rc * 0.65
                for i in range(3):
                    debut = ph * 6 + i * (2 * math.pi / 3)
                    pygame.draw.arc(surf, teinte(1.0, blanc), (xc - r, yc - r, 2 * r, 2 * r),
                                    debut, debut + math.pi / 3, max(2, int(2 * s)))
            else:
                cercle(surf, teinte(0.9 * eclat * c_coeur, blanc), (xc, yc), rc * 0.28)

            # Anneau principal de filaments, avec ses particules (au lancement, ils apparaissent l'un après l'autre)
            for f in range(src.NB_FILAMENTS if c_fil > 0 else 0):
                phi = f * 2.399
                un_par_un = 1.0 if c_fil >= 1 else max(0.0, min(1.0, c_fil * src.NB_FILAMENTS - f))
                force = (0.6 + 0.4 * (0.5 + 0.5 * math.sin(t * 0.7 + phi))) * eclat * un_par_un
                amp_f = amplitude * (0.6 + 0.8 * ((f * 0.37) % 1))
                decal = 0.05 * math.sin(phi * 1.7 + t * 0.5)
                pts = self._filament(cx, cy, R0 * (1 + decal), amp_f,
                                     [(3, 0.55, ph * 1.3 + phi), (5, 0.30, -ph * 0.9 + 2 * phi),
                                      (2, 0.15, ph * 0.6 + 3 * phi)])
                trace = pts[::fin].tolist()
                ligne(surf, teinte(0.3 * force), True, trace, max(2, int(4 * s)))
                aaligne(surf, teinte(force), True, trace)
                idx = self.idx_points[f]
                scints = 0.5 + 0.5 * np.sin(t * 4 + idx * 0.7 + phi)
                for i, scint in zip(idx.tolist(), scints.tolist()):
                    if scint >= 0.35:
                        cercle(surf, teinte(force * scint, blanc), pts[i], (0.9 + 0.9 * scint) * s)

            # Rappel : des ondes partent du cœur l'une après l'autre, comme un sonar
            if self._en_alerte:
                fondu = min(1.0, (DUREE_ALERTE - alerte) / 0.8) if alerte < DUREE_ALERTE else 1.0
                for i in range(3):
                    p = ((alerte if alerte < DUREE_ALERTE else t) / 1.2 + i / 3) % 1
                    cercle(surf, teinte((1 - p) ** 1.3 * fondu, blanc), (cx, cy), R * (0.12 + 0.86 * p),
                           max(1, int((3 - 2 * p) * s)))

            # Onde de réveil : un cercle part du cœur et s'efface en atteignant le bord
            age = maintenant - self._onde
            if 0 <= age < 0.8:
                p = age / 0.8
                cercle(surf, teinte((1 - p) ** 1.5, blanc), (cx, cy), R * (0.12 + 0.8 * (1 - (1 - p) ** 2)),
                       max(1, int(2 * s)))

            # Minuit, anniversaire : des anneaux de toutes les couleurs et des étincelles tout autour
            if self._fete is not None and maintenant - self._fete[0] < DUREE_FETE:
                age = maintenant - self._fete[0]
                fondu = min(1.0, age / 0.4, (DUREE_FETE - age) / 1.5)
                for i, couleur in enumerate(COULEURS_FETE):
                    p = (age * 0.55 + i / len(COULEURS_FETE)) % 1
                    cercle(surf, teinte((1 - p) ** 1.2 * fondu, couleur), (cx, cy), R * (0.14 + 0.84 * p),
                           max(1, int(2.2 * s)))
                for j in range(28):
                    a = j * (2 * math.pi / 28) + age * (1.4 if j % 2 else -1.1)
                    rr = R * (0.99 + 0.06 * math.sin(age * 5 + j))
                    eclair = fondu * (0.55 + 0.45 * math.sin(age * 9 + j * 1.7))
                    cercle(surf, teinte(eclair, COULEURS_FETE[j % len(COULEURS_FETE)]),
                           (cx + rr * math.cos(a), cy + rr * math.sin(a)), (1.2 + 1.2 * eclair) * s)

            # Alerte météo : des ondes à la couleur de la vigilance et le symbole du phénomène au centre
            if self._vigilance is not None:
                age = maintenant - self._vigilance[0]
                fondu = min(1.0, age / 0.4, (DUREE_VIGILANCE - age) / 1.5)
                couleur = COULEURS_VIGILANCE.get(self._vigilance[1], (255, 214, 0))
                for i in range(3):
                    p = (age / 1.6 + i / 3) % 1
                    cercle(surf, teinte((1 - p) ** 1.3 * fondu, couleur), (cx, cy), R * (0.2 + 0.8 * p),
                           max(1, int((3 - 2 * p) * s)))
                battement = 0.75 + 0.25 * math.sin(age * 5)
                self._symbole_meteo(surf, self._vigilance[2][0], cx, cy, R * 0.34,
                                    teinte(fondu * battement, _melange(couleur, (255, 255, 255), 0.25)), s)

            # Halo : le dessin est réduit puis agrandi (ce qui le rend flou) et ajouté par-dessus
            if HALO:
                zone = self._zone
                cle_halo = (self._halo_petit, zone.size, surf.get_masks(), surf.get_bitsize())
                if getattr(self, "_cle_halo", None) != cle_halo:
                    self._halo_reduit = pygame.Surface(self._halo_petit, 0, surf)
                    self._halo_etendu = pygame.Surface(zone.size, 0, surf)
                    self._cle_halo = cle_halo
                petit = pygame.transform.smoothscale(surf.subsurface(zone), self._halo_petit, self._halo_reduit)
                petit.fill((150, 150, 150), special_flags=pygame.BLEND_MULT)      # halo adouci
                pygame.transform.smoothscale(petit, zone.size, self._halo_etendu)
                surf.blit(self._halo_etendu, zone, special_flags=pygame.BLEND_ADD)
                # ... puis tout ce qui dépasse du contour redevient transparent
                self._masque.fill(CLE)
                pygame.draw.polygon(self._masque, (255, 0, 255), (contour - (zone.x, zone.y)).tolist())
                surf.blit(self._masque, zone)
                aaligne(surf, teinte(0.22 * eclat), True, bord_liste)
            if holo_fond is not None:
                pygame.draw.polygon(holo_fond, CLE, bord_liste)
                surf.blit(holo_fond, (0, 0))
            if self._holo_actif() and c_fond > 0.05 and self._fermeture is None:
                self._holo_bord(surf, teinte, blanc, eclat * c_fond, t, bord_liste, cx, cy)
            elif RELIEF and c_fond > 0.05:
                self._biseau_disque(surf, contour, cx, cy, R, fond, blanc, eclat, c_fond, s)
            if REFLET_REACTEUR and naissance >= 1:           # le reflet fait aussi le tour du cercle du réacteur
                self._reflet(surf, teinte, blanc, contour, time.time(), tour_fixe=TOUR_REFLET_REACTEUR)

            self._couronne(surf, teinte, blanc, eclat, e, t, dt, cx, cy, Rext)
            self._holo_reacteur(surf, teinte, blanc, eclat, t, cx, cy, Rext)
            self._holo(surf, teinte, blanc, eclat, t, cx, cy, Rext, "avant")
        if (getattr(self, "_micro_coupe", False) or getattr(self, "_micro_total", False)) and naissance >= 1:
            self._badge_micro(surf, teinte, blanc, cx + R * 0.62, cy + R * 0.62, max(7.0, R * 0.16))
            if getattr(self, "_micro_total", False) and not self._en_alerte:
                # 2.23 (TonyNio, 23/12) : le message remonte vers le centre, le symbole du micro barré reste entièrement visible
                self._bandeau_micro(surf, teinte, blanc, cx, cy, min(surf.get_width() - 8 * self.s, R * 2.4),
                                    cy + R * 0.62 - max(7.0, R * 0.16) - 10 * self.s)
        if self._en_alerte and naissance >= 1 and self._k > 0.6:
            symbole = getattr(self, "_micro_coupe", False) or getattr(self, "_micro_total", False)
            self._bandeau_rappel(surf, teinte, blanc, cx, cy + R * 0.58, R * 1.5,
                                 cy + R * 0.62 - max(7.0, R * 0.16) - 10 * self.s if symbole else None)
        self._zone_compacte = None
        if self._forme > 0.5 and naissance >= 1 and self._fermeture is None:
            # le panneau et la discussion apparaissent en fondu pendant que le réacteur s'agrandit
            revele = min(1.0, (self._forme - 0.5) / 0.4)
            self._panneau(surf, teinte, blanc, eclat * revele, titre, cx, dt)
            self._discussion(surf, teinte, blanc, eclat * revele, cx, maintenant)
            if getattr(self, "_holo_doux", False):
                self._holo_panneaux(surf, teinte, blanc, eclat * revele, t)
            if self._holo_actif():
                self._holo_infos(surf, teinte, blanc, eclat * revele, cx, cy, Rext / max(0.05, self._k))
        elif PANNEAU_COMPACT and src.AFFICHER_SYSTEME and naissance >= 1 and self._fermeture is None:
            # mode discret : un petit panneau juste sous le réacteur, avec seulement les jauges
            self._panneau_compact(surf, teinte, blanc, e, t, cx, cy + Rext + 5 * self.s, dt)
        self._dessiner_menu(surf, teinte, blanc)

    # ---------- Mode Holo : table holographique en 3D ----------

    def _holo_actif(self):
        """Mode Holo : sur les PC performants ; les PC modestes (mode léger décidé par Jarvis, automatique ou réglé à la
        main dans les réglages) gardent l'ancien réacteur, plus économe."""
        return HOLO and not getattr(self, "_leger", False)

    def _mode_fenetre(self, douce, force=False):
        """Met la fenêtre en transparence douce (par pixel) ou en ancienne transparence (couleur clé)."""
        if douce == self._douce and not force:
            return
        style = user32.GetWindowLongW(self.hwnd, -20)
        if douce != self._douce:                  # Windows demande de retirer puis remettre le mode « calques »
            user32.SetWindowLongW(self.hwnd, -20, style & ~0x80000)
        user32.SetWindowLongW(self.hwnd, -20, style | 0x80000 | 0x80)
        if not douce:
            user32.SetLayeredWindowAttributes(self.hwnd, CLE[0] | CLE[1] << 8 | CLE[2] << 16, 0, 1)
        self._douce = douce

    def _montrer(self):
        """Envoie l'image à l'écran : avec sa transparence par pixel si possible, sinon comme avant."""
        voulue = TRANSPARENCE_DOUCE and self._compo.actif and not getattr(self, "_leger", False)
        if voulue != self._douce:
            self._mode_fenetre(voulue)
        if self._douce:
            scan = None
            lum = self._lum if getattr(self, "_holo_doux", False) else None
            effets = None
            if lum is not None:
                # hologramme : lignes qui défilent lentement vers le bas, et de temps en temps un bref scintillement
                maintenant = time.time()
                pas = max(3, int(3 * self.s))
                lignes = self.__dict__.get("_holo_lignes")
                if lignes is None or lignes.get_size() != (lum.get_width(), lum.get_height() + pas):
                    lignes = self._holo_lignes = pygame.Surface((lum.get_width(), lum.get_height() + pas))
                    lignes.fill((255, 255, 255))
                    for y in range(0, lignes.get_height(), pas):
                        pygame.draw.line(lignes, (170, 170, 170), (0, y), (lignes.get_width(), y))
                lum.blit(lignes, (0, int(maintenant * 14 * self.s) % pas - pas), special_flags=pygame.BLEND_MULT)
            zones = None
            if lum is not None:
                zones = [(int(5 * self.s), int(self.yp), int(self.w - 5 * self.s), int(self.h))]
                zd = getattr(self, "_zone_discussion", None)
                if zd is not None:
                    zones.append((zd.left, zd.top, zd.right, zd.bottom))
                menu_o = getattr(self, "_menu_ouvert", None)
                if menu_o is not None:
                    mr = menu_o["rect"]
                    zones.append((mr.left, mr.top - int(10 * self.s), mr.right, mr.bottom + int(4 * self.s)))
            self._compo.zones_lisibles = zones
            self._compo.fonds_lisibles, self._fonds_lisibles = self.__dict__.get("_fonds_lisibles"), []
            if self._compo.afficher(self.ecran, lum, self._verre if lum is not None else None,
                                    _melange_ent((4, 8, 14), self.couleur, 0.06),
                                    verre_opaque=VERRE_HOLO if lum is not None else None, holo=effets):
                return
            self._mode_fenetre(False)             # Windows a refusé : ancienne méthode, pour de bon
        pygame.display.flip()

    def _retenir_image(self, cache, cle, img, compteur, maximum, limite_mo):
        """Éviction progressive en octets, même en haute résolution. Aucun changement de dessin."""
        taille = img.get_pitch() * img.get_height()
        limite = limite_mo * 1024 * 1024
        if taille > limite:
            return
        poids = getattr(self, compteur, 0) + taille
        while cache and (poids > limite or len(cache) >= maximum):
            ancienne = cache.pop(next(iter(cache)))
            poids -= ancienne.get_pitch() * ancienne.get_height()
        setattr(self, compteur, poids)
        cache[cle] = img

    def _lueur_holo(self, cible, x, y, rx, ry, couleur):
        """Une tache de lumière ovale au dégradé très doux (images gardées en mémoire)."""
        rx, ry = max(2, int(rx)), max(2, int(ry))
        couleur = tuple(int(v) // 8 * 8 for v in couleur)
        cle = (couleur, rx, ry)
        cache = self.__dict__.setdefault("_cache_lueurs", {})
        img = cache.get(cle)
        if img is None:
            base = self.__dict__.setdefault("_base_lueurs", {}).get(couleur)
            if base is None:
                base = pygame.Surface((128, 128))
                for r in range(64, 0, -1):
                    pygame.draw.circle(base, tuple(int(v * (1 - r / 64) ** 2.2) for v in couleur), (64, 64), r)
                # La palette tourne en permanence, les dégradés ne doivent pas s'accumuler.
                if len(self._base_lueurs) >= 96:
                    self._base_lueurs.pop(next(iter(self._base_lueurs)))
                self._base_lueurs[couleur] = base
            img = pygame.transform.smoothscale(base, (2 * rx, 2 * ry))
            self._retenir_image(cache, cle, img, "_poids_lueurs", 300, 16)
        cible.blit(img, img.get_rect(center=(int(x), int(y))), special_flags=pygame.BLEND_ADD)

    def _police_hud(self, taille):
        """Police nette de tableau de bord (Bahnschrift, livrée avec Windows 10 et 11 ; sinon Segoe UI)."""
        cache = self.__dict__.setdefault("_polices_hud", {})
        cle = int(taille)
        if cle not in cache:
            nom = pygame.font.match_font("bahnschrift") or pygame.font.match_font("segoeui")
            cache[cle] = pygame.font.Font(nom, max(8, cle)) if nom else pygame.font.SysFont("segoeui", max(8, cle))
        return cache[cle]

    def _lueur_texte(self, police, texte, couleur):
        """Une vraie lueur douce derrière un texte (le texte flouté), gardée en mémoire."""
        cle = ("lueur_douce", id(police), texte, couleur)
        img = self._textes.get(cle)
        if img is None:
            net = police.render(texte, True, (255, 255, 255), (0, 0, 0))
            marge = max(6, net.get_height() // 3)
            grand = pygame.Surface((net.get_width() + 2 * marge, net.get_height() + 2 * marge))
            grand.fill((0, 0, 0))
            grand.blit(net, (marge, marge))
            petit = pygame.transform.smoothscale(grand, (max(1, grand.get_width() // 4), max(1, grand.get_height() // 4)))
            img = pygame.transform.smoothscale(petit, grand.get_size())
            img.fill(couleur, special_flags=pygame.BLEND_MULT)
            self._textes[cle] = img
        return img

    def _fond_lisible(self, rect):
        """2.23 (n° 259) : les petits textes posés sur du verre restent lisibles devant une fenêtre claire. Seul ce qui est
        déjà dessiné dans ce rectangle devient presque opaque : la forme (cadran rond, pastille…) ne change pas."""
        self.__dict__.setdefault("_fonds_lisibles", []).append(
            (int(rect[0]) - 1, int(rect[1]) - 1, int(rect[0] + rect[2]) + 2, int(rect[1] + rect[3]) + 2))

    def _holo_cadran(self, surf, teinte, blanc, eclat, x, y, r, progression, couleur_arc):
        """Un cadran rond en verre : disque sombre translucide et anneau fin gradué (sans anneau lumineux autour,
        retiré le 30/11/2026 : jugé moche)."""
        s = self.s
        doux = getattr(self, "_holo_doux", False)
        pygame.draw.circle(surf, teinte(0.05), (x, y), r)                     # verre sombre (translucide)
        self._fond_lisible((x - r, y - r, 2 * r, 2 * r))
        self._cercle(surf, teinte(0.5 * eclat), (x, y), r, max(1, int(1 * s)))
        self._cercle(surf, teinte(0.22 * eclat), (x, y), r * 0.84, max(1, int(1 * s)))
        # Demi-lune biseautée.
        for i in range(3):
            rayon = r+(i+2)*s
            pygame.draw.arc(surf,teinte((.86-i*.23)*eclat),(x-rayon,y-rayon,2*rayon,2*rayon),.62,2.52,max(1,int(s)))
        # Fixations en suspension de part et d'autre des cadrans.
        for cote in (-1,1):
            p=x+cote*r
            pygame.draw.aalines(surf,teinte(.8*eclat),False,[(p,y-r*.42),(p+cote*s*4,y-r*.27),
                                    (p+cote*s*4,y+r*.27),(p,y+r*.42)])
        # Indicateur réel des secondes ou de la température, dessiné sur un secteur de 270°.
        for i in range(13):
            a=math.radians(135+22.5*i)
            dx,dy=math.cos(a),math.sin(a)
            pygame.draw.aaline(surf,teinte((.8 if i%3==0 else .45)*eclat),
                               (x+r*.86*dx,y+r*.86*dy),(x+r*.95*dx,y+r*.95*dy))
        angle=math.radians(225-270*max(0.,min(1.,progression)))
        if progression>0:
            pygame.draw.arc(surf,couleur_arc,(x-r,y-r,2*r,2*r),angle,math.radians(225),max(1,int(s*2)))
        pygame.draw.circle(surf,couleur_arc,(x+r*math.cos(angle),y-r*math.sin(angle)),max(1,int(2*s)))

    def _icone_meteo_hud(self, surf, code, x, y, r, couleur):
        """Icône météo en traits fins (soleil, nuage, pluie, neige, orage), style tableau de bord."""
        s = self.s
        ep = max(1, int(1.6 * s))
        if code <= 1:                                                          # soleil
            self._cercle(surf, couleur, (x, y), r * 0.42, ep)
            for i in range(8):
                a = i * math.pi / 4
                pygame.draw.line(surf, couleur, (x + r * 0.62 * math.cos(a), y + r * 0.62 * math.sin(a)),
                                 (x + r * 0.9 * math.cos(a), y + r * 0.9 * math.sin(a)), ep)
            return
        if code == 2:                                                          # éclaircies : petit soleil derrière
            sx, sy = x + r * 0.35, y - r * 0.35
            self._cercle(surf, (255, 214, 90), (sx, sy), r * 0.3, ep)
        # nuage : trois arcs et une base
        for cx_, cy_, rr, a0, a1 in ((-0.38, 0.05, 0.34, 0.5 * math.pi, 1.5 * math.pi), (0.0, -0.18, 0.44, 0.0, math.pi),
                                     (0.42, 0.08, 0.3, -0.5 * math.pi, 0.5 * math.pi)):
            rect = pygame.Rect(0, 0, 2 * rr * r, 2 * rr * r)
            rect.center = (x + cx_ * r, y + cy_ * r)
            pygame.draw.arc(surf, couleur, rect, a0, a1, ep)
        pygame.draw.line(surf, couleur, (x - 0.38 * r, y + 0.39 * r), (x + 0.42 * r, y + 0.38 * r), ep)
        if 51 <= code < 71 or 80 <= code < 95:                                 # pluie, averses
            for dx in (-0.3, 0.05, 0.4):
                pygame.draw.line(surf, (110, 190, 255), (x + dx * r, y + 0.6 * r), (x + (dx - 0.12) * r, y + 0.92 * r), ep)
        elif 71 <= code < 80:                                                  # neige
            for dx in (-0.3, 0.05, 0.4):
                self._cercle(surf, (235, 245, 255), (x + dx * r, y + 0.75 * r), 1.6 * s)
        elif code >= 95:                                                       # orage
            pygame.draw.lines(surf, (255, 220, 90), False, [(x + 0.05 * r, y + 0.5 * r), (x - 0.12 * r, y + 0.78 * r),
                                                            (x + 0.08 * r, y + 0.78 * r), (x - 0.08 * r, y + 1.05 * r)], ep)

    def _holo_infos(self, surf, teinte, blanc, eclat, cx, cy, Rext):
        """L'heure (à droite) et la météo (à gauche) dans deux cadrans holographiques, dans les coins hauts autour du
        réacteur : l'arc de l'heure suit les secondes, celui de la météo la température (bleu froid, orange chaud)."""
        s = self.s
        r = 30 * s
        y = max(self.haut+49*s,cy - .74*Rext)
        clair = teinte(1.0, blanc)
        doux = getattr(self, "_holo_doux", False)
        chiffres = self._police_hud(19 * s)
        petite = self._police_hud(12.5 * s)
        net = _melange_ent(teinte(1.0, blanc), (255, 255, 255), 0.55)        # texte des étiquettes : bien lisible

        def etiquette(texte, x, y_haut):
            """Une petite étiquette de verre sous le cadran, avec un texte clair et net."""
            img = self._texte(petite, texte, net)
            rect = img.get_rect(midtop=(x, y_haut + 3 * s))
            fond = rect.inflate(14 * s, 6 * s)
            pygame.draw.rect(surf, teinte(0.06), fond, border_radius=int(fond.height / 2))
            pygame.draw.rect(surf, teinte(0.55 * eclat), fond, max(1, int(1 * s)), border_radius=int(fond.height / 2))
            self._fond_lisible(fond)
            if doux:
                pygame.draw.rect(self._lum, teinte(0.25 * eclat), fond.inflate(4 * s, 4 * s), max(2, int(3 * s)),
                                 border_radius=int(fond.height / 2 + 2 * s))
            surf.blit(img, rect)

        def ecrire(police, texte, couleur, **position):
            img = self._texte(police, texte, couleur)
            rect = img.get_rect(**position)
            if doux:
                lueur = self._lueur_texte(police, texte, _melange_ent((0, 0, 0), couleur, 0.55 * eclat))
                self._lum.blit(lueur, lueur.get_rect(center=rect.center), special_flags=pygame.BLEND_ADD)
            surf.blit(img, rect)
            return rect

        # l'heure
        xd = self.w - 30 * s - r
        maintenant = time.time()
        secondes = (maintenant % 60) / 60
        self._holo_cadran(surf, teinte, blanc, eclat, xd, y, r, secondes, teinte(1.0, blanc))
        ecrire(chiffres, time.strftime("%H:%M"), clair, center=(xd, y))
        jours = ("LUN.", "MAR.", "MER.", "JEU.", "VEN.", "SAM.", "DIM.")
        mois = ("JANV.", "FÉVR.", "MARS", "AVR.", "MAI", "JUIN", "JUIL.", "AOÛT", "SEPT.", "OCT.", "NOV.", "DÉC.")
        lt = time.localtime()
        etiquette(f"{jours[lt.tm_wday]} {lt.tm_mday} {mois[lt.tm_mon - 1]}", xd, y + r * 1.25)
        # la météo
        if self.meteo is not None:
            temp, code = self.meteo
            xg = 30 * s + r
            froid, chaud = (90, 170, 255), (255, 150, 60)
            u = max(0.0, min(1.0, (temp + 5) / 40))
            couleur_arc = _melange_ent(froid, chaud, u)
            self._holo_cadran(surf, teinte, blanc, eclat, xg, y, r, u, couleur_arc)
            self._icone_meteo_hud(surf, code, xg, y - r * 0.32, r * 0.36, teinte(1.0, blanc))
            ecrire(chiffres, f"{temp}°", clair, center=(xg + 2 * s, y + r * 0.3))
            mots = ("CIEL CLAIR" if code <= 1 else "ÉCLAIRCIES" if code == 2 else "NUAGEUX" if code < 45 else
                    "BROUILLARD" if code < 51 else "PLUIE" if code < 71 else "NEIGE" if code < 80 else
                    "AVERSES" if code < 95 else "ORAGE")
            etiquette(mots, xg, y + r * 1.25)

    def _holo_panneaux(self, surf, teinte, blanc, eclat, t):
        """Les fenêtres du haut (discussion) et du bas (état, jauges) en verre holographique : fines lignes de
        balayage, un reflet de lumière qui les traverse de temps en temps, et des bords qui rayonnent sur le bureau."""
        s = self.s
        k = 9 * s
        cadres = [(5 * s, self.yp + 4 * s, self.w - 5 * s, self.h - 3 * s)]
        zone = getattr(self, "_zone_discussion", None)
        if zone is not None:
            cadres.append((zone.left, zone.top, zone.right, zone.bottom))
        # Coques à double paroi. Garder la zone centrale libre pour les textes et les jauges.
        for n,(x0,y0,x1,y1) in enumerate(cadres):
            self._lum.fill((0,0,0),pygame.Rect(x0,y0,x1-x0,y1-y0))
            xc=(x0+x1)/2
            rail=y1 if n else y0
            sens=1 if n else -1
            froid=teinte(.58*eclat)
            net=teinte(.95*eclat,blanc)
            ombre=teinte(.14*eclat)
            for signe in (-1,1):
                def pt(u,v):
                    return xc+signe*u*s,rail+sens*v*s
                bout=(x1-x0)/(2*s)-12
                # Rail suspendu, en retrait du verre. Le centre porte le témoin vocal.
                pol=[pt(0,0),pt(bout,0),pt(bout-9,4),pt(66,4),pt(57,10),pt(0,10)]
                pygame.draw.polygon(self._lum,ombre,pol)
                pygame.draw.aalines(self._lum,froid,False,pol[1:])
                pygame.draw.aaline(self._lum,net,pt(63,5),pt(57,10))
                for i in range(5):
                    a=bout-18-i*7
                    pygame.draw.aaline(self._lum,teinte(eclat*(.92-i*.13)),pt(a,1),pt(a-4,4))
                # Guides latéraux en perspective, hors de la zone de lecture.
                x=x0 if signe<0 else x1
                ligne=[(x,y0+12*s),(x+signe*3*s,y0+17*s),(x+signe*3*s,y1-17*s),(x,y1-12*s)]
                pygame.draw.lines(self._lum,froid,False,ligne,max(1,int(s*2)))
                pygame.draw.aaline(self._lum,net,ligne[1],ligne[2])
                pygame.draw.line(surf,net,pt(76,-2),pt(bout-18,-2))
            energie=max(.04,min(1.,max(self._voix,self._micro)))
            for i in range(-10,11):
                x=xc+i*4*s
                h=1.5+(.7+energie*3.3)*(.5+.5*math.cos(4*t+i*.93))
                pygame.draw.line(self._lum,net,(x,rail+sens*(5-h)*s),(x,rail+sens*(5+h)*s),max(1,int(2*s)))
            if n==0:
                # Diodes de projection sous les indicateurs.
                for signe in (-1,1):
                    for j in range(6):
                        x=xc+signe*(94+5*j)*s
                        h=(1.8+1.6*math.sin(3*t+j*.51))*s
                        pygame.draw.line(self._lum,teinte(.75*eclat),(x,rail-5*s),(x,rail-5*s-h),max(1,int(s*2)))
            # Guidage optique : un faisceau rejoint chacune des extrémités du verre.
            for signe in (-1,1):
                pied=xc+signe*.36*(x1-x0)
                angle=pied-signe*14*s
                pygame.draw.aalines(self._lum,froid,False,[(pied,rail+sens*s*4),(angle,rail+sens*14*s),
                    (xc+signe*77*s,rail+sens*14*s),(xc+signe*68*s,rail+sens*9*s)])
                for i in range(3):
                    x=angle-signe*(5+6*i)*s
                    pygame.draw.aaline(self._lum,net,(x,rail+sens*12*s),(x-signe*4*s,rail+sens*8*s))
            # Reflet spéculaire mobile sur le rail seul.
            x=xc+math.sin(t*1.1+n)*.33*(x1-x0)
            self._lueur_holo(self._lum,x,rail,26*s,3*s,teinte(.87*eclat,blanc))

    def _holo_fixe_dessiner(self, cam, Y, zc, Rp, Rext, c0, demi_l, demi_h, taille):
        """La partie fixe de la plateforme, en gris (sa couleur est donnée à chaque image) : lueur, grille circulaire,
        bord, graduations, et le cône de lumière flouté."""
        fixe = pygame.Surface(taille)
        fixe.fill((0, 0, 0))

        def gris(v):
            g = int(max(0.0, min(1.0, v)) * 255)
            return (g, g, g)

        def plat(r, a):
            return cam.p(r * math.cos(a), Y, zc + r * math.sin(a))[:2]

        aa, aas = pygame.draw.aaline, pygame.draw.aalines
        epais = max(2, int(3 * self.s))
        self._lueur_holo(fixe, c0[0], c0[1], demi_l * 1.05, demi_h * 1.05, gris(0.55))
        for i in range(24):                                     # rayons qui s'éteignent vers le bord
            a = 2 * math.pi * i / 24
            for k, (r1, r2) in enumerate(((0.3, 0.65), (0.65, 0.98), (0.98, 1.28))):
                aa(fixe, gris((0.34 if i % 3 == 0 else 0.18) * (1 - 0.3 * k)), plat(r1 * Rext, a), plat(r2 * Rext, a))
        for r, v in ((0.45, 0.35), (0.7, 0.3), (0.95, 0.26), (1.2, 0.2)):     # cercles
            aas(fixe, gris(v), True, [plat(r * Rext, 2 * math.pi * i / 64) for i in range(64)])
        bord = [plat(Rp, 2 * math.pi * i / 96) for i in range(96)]
        pygame.draw.lines(fixe, gris(0.3), True, bord, epais)
        aas(fixe, gris(0.95), True, bord)
        for i in range(90):                                     # graduations du bord
            a = 2 * math.pi * i / 90
            l = 0.07 if i % 15 == 0 else 0.035
            aa(fixe, gris(0.8 if i % 15 == 0 else 0.45), plat(Rp + 0.03 * Rext, a), plat(Rp + (0.03 + l) * Rext, a))
        # cône de lumière : étroit au centre de la plateforme, il s'évase vers le réacteur ; plusieurs cônes emboîtés,
        # puis flouté : une lumière volumétrique, sans aucun bord droit
        cone = pygame.Surface(taille)
        cone.fill((0, 0, 0))
        tranches = 12
        for largeur, v0 in ((1.0, 0.07), (0.7, 0.08), (0.42, 0.1)):
            for k in range(tranches):
                u1, u2 = k / tranches, (k + 1) / tranches
                y1, y2 = Y - u1 * 1.05 * Rext, Y - u2 * 1.05 * Rext
                l1, l2 = (0.18 + 0.85 * u1) * largeur * Rext, (0.18 + 0.85 * u2) * largeur * Rext
                quad = [cam.p(-l1, y1, zc)[:2], cam.p(l1, y1, zc)[:2], cam.p(l2, y2, zc)[:2], cam.p(-l2, y2, zc)[:2]]
                pygame.draw.polygon(cone, gris(v0 * (1 - u1) ** 1.3), quad)
        lc, hc = taille
        petit = pygame.transform.smoothscale(cone, (max(1, lc // 12), max(1, hc // 12)))
        fixe.blit(pygame.transform.smoothscale(petit, (lc, hc)), (0, 0), special_flags=pygame.BLEND_ADD)
        return fixe

    def _sprite_holo(self, nom, fonction):
        """Image en niveaux de gris (128 x 128) calculée une seule fois."""
        cache = self.__dict__.setdefault("_sprites_holo", {})
        img = cache.get(nom)
        if img is None:
            img = pygame.Surface((128, 128))
            img.fill((0, 0, 0))
            for r in range(64, 0, -1):
                g = int(255 * max(0.0, min(1.0, fonction(r / 64))))
                pygame.draw.circle(img, (g, g, g), (64, 64), r)
            cache[nom] = img
        return img

    def _poser_sprite(self, cible, nom, fonction, x, y, rx, ry, couleur):
        """Pose une image de lumière (mise à l'échelle et colorée, gardée en mémoire) en l'ajoutant."""
        rx, ry = max(2, int(rx)), max(2, int(ry))
        couleur = tuple(int(v) // 6 * 6 for v in couleur)
        cache = self.__dict__.setdefault("_sprites_holo_poses", {})
        cle = (nom, rx, ry, couleur)
        img = cache.get(cle)
        if img is None:
            img = pygame.transform.smoothscale(self._sprite_holo(nom, fonction), (2 * rx, 2 * ry))
            img.fill(couleur, special_flags=pygame.BLEND_MULT)
            self._retenir_image(cache, cle, img, "_poids_sprites", 240, 8)
        cible.blit(img, img.get_rect(center=(int(x), int(y))), special_flags=pygame.BLEND_ADD)

    def _holo_bord(self, surf, teinte, blanc, eclat, t, contour, cx, cy):
        """Le bord extérieur du réacteur en verre lumineux : une lueur douce qui déborde sur le bureau (translucide),
        un liseré irisé dont les couleurs glissent tout autour, un second liseré fin juste à l'intérieur (l'épaisseur
        du verre), plus clair en haut à gauche (la lumière) et plus sombre en bas à droite, et deux étincelles qui
        font le tour."""
        s = self.s
        pts = [(float(x), float(y)) for x, y in contour]
        n = len(pts)
        if n < 8:
            return
        f = eclat
        # lueur qui déborde sur le bureau (dans la lumière : elle n'est visible qu'en dehors du disque)
        if getattr(self, "_holo_doux", False):
            pygame.draw.lines(self._lum, teinte(0.22 * f), True, pts, max(6, int(12 * s)))
            pygame.draw.lines(self._lum, teinte(0.45 * f), True, pts, max(3, int(5 * s)))
            pygame.draw.aalines(self._lum, teinte(0.95 * f, blanc), True, pts)
        # liseré irisé : les couleurs de l'arc-en-ciel glissent le long du bord, mêlées à la couleur de Jarvis
        irise = ((90, 255, 200), (90, 170, 255), (190, 110, 255), (255, 110, 210), (255, 200, 110))
        pygame.draw.lines(surf, teinte(0.35 * f), True, pts, max(2, int(3 * s)))
        liste_irise = list(irise)
        pas_b = 4
        for i in range(0, n, pas_b):
            morceau = [pts[(i + j) % n] for j in range(pas_b + 1)]
            a = morceau[0]
            angle = math.atan2(a[1] - cy, a[0] - cx)
            lumiere = 0.6 + 0.4 * math.cos(angle + 2.35)      # plus clair vers le haut à gauche
            c = _melange_ent(_degrade(liste_irise, i / n * len(irise) * 2 - t * 0.25), self.couleur, 0.4)
            pygame.draw.aalines(surf, teinte(f * lumiere, c), False, morceau)
        # second liseré, fin, juste à l'intérieur : l'épaisseur du verre
        interieur = [(cx + (x - cx) * 0.965, cy + (y - cy) * 0.965) for x, y in pts]
        for i in range(0, n, 8):
            morceau = [interieur[(i + j) % n] for j in range(9)]
            angle = math.atan2(morceau[0][1] - cy, morceau[0][0] - cx)
            lumiere = max(0.0, math.cos(angle + 2.35))
            pygame.draw.aalines(surf, teinte((0.15 + 0.55 * lumiere) * f, blanc), False, morceau)
        # deux étincelles qui font le tour du bord
        for k in range(2):
            j = int(((t * 0.11 + k / 2) % 1.0) * n)
            for d in range(10):
                a, b = pts[(j - d) % n], pts[(j - d + 1) % n]
                pygame.draw.aaline(surf, teinte(f * (1 - d / 10), blanc), a, b)
            x, y = pts[j]
            self._cercle(surf, teinte(0.5 * f, blanc), (x, y), 3.2 * s)
            self._cercle(surf, teinte(f, blanc), (x, y), 1.6 * s)
            if getattr(self, "_holo_doux", False):
                self._lueur_holo(self._lum, x, y, 14 * s, 14 * s, teinte(0.9 * f, blanc))

    def _holo_reacteur(self, surf, teinte, blanc, eclat, t, cx, cy, Rext):
        """Le réacteur en sphère de verre holographique : bord qui s'illumine (comme une bulle de verre), reflet doux
        en haut à gauche, reflet coloré de la plateforme en bas, sphère en fils de lumière qui tourne en 3D autour du
        cœur, anneau incliné avec son satellite, cœur plus profond et trait de lumière. Tout reste dans le disque."""
        if not self._holo_actif() or self._fermeture is not None or Rext < 12 or getattr(self, "_naissance", 1) < 0.6:
            return
        s = self.s
        R = Rext * 0.83
        zone = self._zone
        calque = self.__dict__.get("_holo_calque_reacteur")
        if calque is None or calque.get_size() != zone.size:
            calque = self._holo_calque_reacteur = pygame.Surface(zone.size)
        calque.fill((0, 0, 0))
        ox, oy = cx - zone.x, cy - zone.y                   # centre dans le calque
        gx, gy = getattr(self, "_regard", (0.0, 0.0))
        f = eclat
        aa = pygame.draw.aaline
        # 1) le verre : le bord s'illumine (plus clair près du bord), reflet en haut à gauche, lumière de la plateforme en bas
        self._poser_sprite(calque, "bord", lambda u: (u ** 5) * 0.9 if u < 0.985 else 0.0, ox, oy, 0.93 * R, 0.93 * R,
                           teinte(0.55 * f))
        self._poser_sprite(calque, "doux", lambda u: (1 - u) ** 2, ox, oy + 0.72 * R, 0.62 * R, 0.17 * R,
                           teinte(0.45 * f))
        # 1 bis) Modulation de la grille du noyau en fonction de la profondeur

        # Balayage sur la sphère, couleur et rayon selon la perspective.
        hauteur=math.sin(t*1.62)*.78
        rr=R*math.sqrt(.79-hauteur*hauteur)
        pygame.draw.ellipse(calque,teinte(.69*f),(ox-rr,oy+hauteur*R-.15*rr,2*rr,.3*rr),max(1,int(s)))
        # Faisceau de projection et niveaux de coupe du globe.
        for j in range(1,8):
            h = (j/8.-.5)*1.6
            rayon = R*math.sqrt(.78-h*h)
            pygame.draw.ellipse(calque,teinte(.14*f),
                                (ox-rayon,oy+h*R-.14*rayon,2*rayon,.28*rayon),1)
        # Turbine volumétrique. Couronnes, bobines biseautées et iris sont dans le même repère.
        cam = _Cam(ox+gx*.72, oy+gy*.72+R*.025*math.sin(1.7*t), 3.2*R,
                   .25+.24*math.sin(t*.85)-gy/R, gx/R+.38*math.sin(.73*t))
        etain = teinte(.86*f,blanc)
        palette = getattr(self.src,"COULEURS_VEILLE",())
        accent = _rgb(palette[1]) if self.src.etat_actuel=="veille" and len(palette)>1 else blanc
        def vertex(a,r,z):
            return cam.p(R*r*math.cos(a),R*r*math.sin(a),z*R)[:2]
        for j in range(12):
            a=t*.22+j*math.pi/6
            b=a+.408
            facade = [vertex(a,.38,-.16),vertex(b,.38,-.16),vertex(b,.56,-.16),vertex(a,.56,-.16)]
            flanc = [vertex(a,.56,.05),vertex(b,.56,.05)]
            pygame.draw.polygon(calque,teinte(.32*f),[facade[3],facade[2]]+flanc[::-1])
            pygame.draw.polygon(calque,teinte((.42+.2*math.cos(a))*f),facade)
            pygame.draw.aalines(calque,etain,True,facade)
            for i in (1,2,3):
                u=a+.098*i
                aa(calque,teinte(.86*f,accent),vertex(u,.415,-.16),vertex(u,.524,-.16))
        for r,z,v in ((.6,-.12,.87),(.58,.04,.5),(.34,-.16,.83),(.25,-.2,1.)):
            pygame.draw.aalines(calque,teinte(v*f,blanc),True,[vertex(j*math.pi/20,r,z) for j in range(40)])
        for k in range(3):
            a=-t*.39+2*math.pi*k/3
            pts=[vertex(a+.12*j,.7,-.02) for j in range(13)]
            pygame.draw.lines(calque,teinte(.38*f,accent),False,pts,max(2,int(3*s)))
            pygame.draw.aalines(calque,teinte(.96*f,accent),False,pts)
        centre=cam.p(0,0,-.22)
        self._poser_sprite(calque,"doux",lambda u:(1-u)**2,centre[0],centre[1],R*.31,R*.31,teinte(f,blanc))
        # 3) anneau incliné autour du cœur, avec son satellite
        ra, incl = 0.54 * R, .81 + 0.1 * math.sin(t * 0.5)
        ci, si = math.cos(incl), math.sin(incl)
        pts = []
        for i in range(49):
            th = 2 * math.pi * i / 48 - t * 0.8
            x, y = ra * math.cos(th), ra * math.sin(th)
            pts.append(cam.p(x, y * ci, y * si))
        courant, devant_c = [], None                      # par morceaux : devant (épais et clair) / derrière (fin)
        for q in pts + [None]:
            devant = None if q is None else q[2] < 0
            if courant and devant != devant_c:
                if q is not None:
                    courant.append(q[:2])
                if len(courant) >= 2:
                    if devant_c:
                        pygame.draw.lines(calque, teinte(0.25 * f), False, courant, max(2, int(3 * s)))
                    pygame.draw.aalines(calque, teinte((0.9 if devant_c else 0.3) * f, blanc if devant_c else None),
                                        False, courant)
                courant = []
            if q is not None:
                courant.append(q[:2])
            devant_c = devant
        sat = pts[0]
        self._poser_sprite(calque, "doux", lambda u: (1 - u) ** 2, sat[0], sat[1], 9 * s, 9 * s,
                           teinte((1.0 if sat[2] < 0 else 0.4) * f, blanc))
        # 4) cœur plus profond, et un trait de lumière horizontal qui le traverse
        xc, yc = ox + gx, oy + gy
        bat = 1 + 0.06 * math.sin(t * 2.4) + 0.25 * getattr(self, "_voix", 0.0)
        self._poser_sprite(calque, "doux", lambda u: (1 - u) ** 2.2, xc, yc, 0.36 * R * bat, 0.36 * R * bat, teinte(0.6 * f))
        self._poser_sprite(calque, "doux", lambda u: (1 - u) ** 2.2, xc, yc, 0.8 * R * bat, 0.035 * R, teinte(0.75 * f, blanc))
        self._poser_sprite(calque, "doux", lambda u: (1 - u) ** 2.2, xc, yc, 0.12 * R * bat, 0.12 * R * bat,
                           teinte(0.9 * f, blanc))
        # le calque ne sort pas du disque : tout ce qui dépasse du cercle est retiré, puis il est ajouté au réacteur
        masque = self.__dict__.get("_holo_masque_reacteur")
        if masque is None or masque.get_size() != zone.size or self.__dict__.get("_holo_masque_r") != int(R):
            masque = self._holo_masque_reacteur = pygame.Surface(zone.size)
            masque.fill((0, 0, 0))
            pygame.draw.circle(masque, (255, 255, 255), (int(ox), int(oy)), int(0.93 * R))
            self._holo_masque_r = int(R)
        calque.blit(masque, (0, 0), special_flags=pygame.BLEND_MULT)
        surf.blit(calque, zone, special_flags=pygame.BLEND_ADD)
        # ombrage de sphère : le disque s'assombrit vers son bord et vers le bas à droite (blanc = inchangé autour)
        cle_o = (zone.size, int(R), int(ox), int(oy))
        ombre = self.__dict__.get("_holo_ombre")
        if ombre is None or self.__dict__.get("_holo_ombre_cle") != cle_o:
            # un globe : chaque point du disque reçoit la normale d'une vraie sphère, éclairée en haut à gauche
            lw, lh = zone.size
            xx, yy = np.meshgrid(np.arange(lw) - ox, np.arange(lh) - oy, indexing="ij")
            rg_ = 0.97 * R
            nx, ny = xx / rg_, yy / rg_
            rn2 = nx * nx + ny * ny
            dedans = rn2 <= 1.0
            nz = np.sqrt(np.clip(1.0 - rn2, 0.0, 1.0))
            lx, ly, lz = -0.45, -0.55, 0.70                      # la lumière vient du haut à gauche, devant
            ln = math.sqrt(lx * lx + ly * ly + lz * lz)
            lx, ly, lz = lx / ln, ly / ln, lz / ln
            diffus = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
            bord = np.clip(rn2, 0, 1) ** 2.5                      # le verre s'assombrit franchement vers son bord
            v = 255 * (0.47 + 0.53 * diffus) * (1 - 0.37 * bord)
            v = np.where(dedans, np.clip(v, 70, 255), 255).astype(np.uint8)
            ombre = self._holo_ombre = pygame.surfarray.make_surface(np.repeat(v[:, :, None], 3, axis=2))
            # la lumière du globe (ajoutée) : reflet spéculaire net, croissant de reflet en haut à gauche,
            # contre-jour fin sur le bord en bas à droite (la lumière qui traverse le verre)
            hx, hy, hz = lx, ly, lz + 1.0                        # demi-vecteur lumière / regard
            hn = math.sqrt(hx * hx + hy * hy + hz * hz)
            spec = np.clip((nx * hx + ny * hy + nz * hz) / hn, 0.0, 1.0) ** 60
            rn = np.sqrt(rn2)
            croissant = np.clip(1 - np.abs(rn - 0.86) / 0.06, 0, 1) * np.clip(-(nx * 0.6 + ny * 0.8) - 0.15, 0, 1)
            contre = np.clip(1 - np.abs(rn - 0.95) / 0.04, 0, 1) * np.clip((nx * 0.6 + ny * 0.8) - 0.2, 0, 1)
            # Optique gravée dans le calque existant, une seule fois par taille.
            angle = np.arctan2(ny, nx)
            bord_fin = np.clip(1-np.abs(rn-.931)*150,0,1)
            graduations = (np.cos(96*angle)>.65) & (rn>.875) & (rn<.91)
            facettes = (np.cos(12*angle)>.15) & (rn>.949) & (rn<.966)
            iris = np.clip(1-np.abs(rn-.359)*80,0,1) * (.5+.5*np.cos(8*angle))
            reflets = .68*croissant**1.5 + .55*contre + .22*spec
            # Fines caustiques du verre et contre-jour. Réutiliser les deux calques existants.
            reflets += .18*np.clip(1-np.abs(rn-.786)*24,0,1)*np.maximum(0,-ny)
            reflets += .23*np.clip(1-np.abs(rn-.818)*130,0,1)
            reflets += .19*np.clip(1-np.abs(rn-.60)*64,0,1)*np.maximum(0,ny)
            lum = 255*np.clip(reflets+.78*bord_fin+.45*graduations+.54*facettes+.72*iris,0,1)
            lum = np.where(dedans, lum, 0).astype(np.uint8)
            self._holo_globe_gris = pygame.surfarray.make_surface(np.repeat(lum[:, :, None], 3, axis=2))
            self._holo_globe_tampon = pygame.Surface(zone.size)
            self._holo_ombre_cle = cle_o
        surf.blit(ombre, zone, special_flags=pygame.BLEND_MULT)
        tampon = self._holo_globe_tampon
        tampon.blit(self._holo_globe_gris, (0, 0))
        tampon.fill(_melange_ent(teinte(0.9 * f, blanc), (255, 255, 255), 0.6), special_flags=pygame.BLEND_MULT)
        surf.blit(tampon, zone, special_flags=pygame.BLEND_ADD)

    def _holo(self, surf, teinte, blanc, eclat, t, cx, cy, Rext, couche):
        """Le réacteur est projeté par une plateforme holographique ronde, vue en perspective : verre lumineux qui
        s'efface vers les bords, grille circulaire, anneaux segmentés qui tournent, graduations, ondes qui partent
        du centre (plus vives quand Jarvis parle), cône de lumière et poussière qui monte. Deux anneaux gravitent
        autour du réacteur. La souris incline un peu la scène (avec le regard du cœur).
        couche « arriere » : dessiné avant le réacteur ; « avant » : ce qui passe devant lui."""
        if not self._holo_actif() or self._fermeture is not None or Rext < 8:
            return
        force = max(0.0, min(1.0, (self._forme - 0.35) / 0.45)) * getattr(self, "_naissance_couronne", 1.0)
        if force <= 0.02:
            return
        s = self.s
        aa, aas, lines = pygame.draw.aaline, pygame.draw.aalines, pygame.draw.lines
        epais = max(2, int(3 * s))
        gx, gy = getattr(self, "_regard", (0.0, 0.0))
        cam = _Cam(cx, cy, 7.0 * Rext, 0.24 - gy / Rext * 0.42, gx / Rext * 1.2)
        pal = [_rgb(c) for c in (getattr(self.src, "COULEURS_VEILLE", None) or ())] or [blanc]
        if self.src.etat_actuel != "veille":
            pal = [teinte(1.),teinte(.9,blanc)]
        f = force * eclat
        doux = getattr(self, "_holo_doux", False)
        parle = min(1.0, getattr(self, "_voix", 0.0) + getattr(self, "_micro", 0.0) + getattr(self, "_musique", 0.0))

        def trait(points, couleur_lueur, couleur, ferme=False):
            if len(points) >= 2:
                lines(surf, couleur_lueur, ferme, points, epais)
                aas(surf, couleur, ferme, points)

        if couche == "arriere":
            Y, zc = 1.04 * Rext, 0.0                         # plan de la plateforme, sous le réacteur
            Rp = 1.16 * Rext                                   # rayon de la plateforme

            def cercle_plat(r, n=64, debut=0.0, arc=2 * math.pi):
                return [cam.p(r * math.cos(debut + arc * i / n), Y, zc + r * math.sin(debut + arc * i / n))[:2]
                        for i in range(n + 1)]

            c0 = cam.p(0, Y, zc)
            demi_l = (cam.p(Rp, Y, zc)[0] - cam.p(-Rp, Y, zc)[0]) / 2
            demi_h = abs(cam.p(0, Y, zc + Rp)[1] - cam.p(0, Y, zc - Rp)[1]) / 2
            if doux:                    # le verre de la plateforme : un ovale qui s'efface doucement vers le bord
                o = int(170 * force)
                self._lueur_holo(self._verre, c0[0], c0[1], demi_l * 1.08, demi_h * 1.08, (o, o, o))
            # partie fixe (en gris, gardée en mémoire tant que la vue ne change pas), colorée d'un coup
            cle_fixe = (surf.get_size(), round(Rext, 1), round(cam.rx, 4), round(cam.ry, 4), round(cx, 1), round(cy, 1))
            fixe = self.__dict__.get("_holo_fixe")
            if fixe is None or self.__dict__.get("_holo_fixe_cle") != cle_fixe:
                fixe = self._holo_fixe_dessiner(cam, Y, zc, Rp, Rext, c0, demi_l, demi_h, surf.get_size())
                self._holo_fixe, self._holo_fixe_cle = fixe, cle_fixe
            couleur = teinte(f)
            tampon = self.__dict__.get("_holo_tampon")
            if tampon is None or tampon.get_size() != fixe.get_size():
                tampon = self._holo_tampon = pygame.Surface(fixe.get_size())
            tampon.blit(fixe, (0, 0))
            tampon.fill(couleur, special_flags=pygame.BLEND_MULT)
            surf.blit(tampon, (0, 0), special_flags=pygame.BLEND_ADD)
            self._lueur_holo(surf, c0[0], c0[1], demi_l * 0.55, demi_h * 0.55, teinte(0.7 * f, blanc))
            for i in (-2,-1,0,1,2):
                start=(c0[0]+i*.08*Rext,c0[1])
                end=(cx+i*.27*Rext,cy+.28*Rext)
                lines(surf,teinte(.12*f),False,[start,end],max(1,int(5*s)))
                aa(surf,teinte(.57*f),start,end)
            # Tuiles lumineuses disposées en perspective sur la couronne du socle.
            for j in range(24):
                a=t*.17+j*math.pi/12
                if math.sin(a)>0:
                    continue
                pts=[cam.p(Rext*r*math.cos(th),Y,zc+Rext*r*math.sin(th))[:2]
                     for r,th in ((1.12,a),(1.24,a),(1.24,a+.19),(1.12,a+.19))]
                pygame.draw.polygon(surf,teinte(f*(.82 if j%4==0 else .35)),pts)
            # Colonnes de lumière montant du socle, parallaxées avec le regard.
            for signe in (-1,1):
                for i in range(6):
                    x=c0[0]+signe*(.76+.05*i)*Rext
                    hauteur=(.16+.1*math.sin(2*t+i*.78)+.24*parle)*Rext
                    y=c0[1]+demi_h*(.72-i*.05)
                    aa(surf,teinte(.48*f),(x,y),(x,y-hauteur))
                    pygame.draw.circle(surf,teinte(.86*f,blanc),(x,y-hauteur),max(1,int(s)))
            # Trois étages de projection avec un bord avant plus lumineux.
            for i, rayon in enumerate((.76,.92,1.04)):
                x,y=c0[0],c0[1]+(3-i)*s*2
                a,b=demi_l*rayon,demi_h*rayon
                pygame.draw.arc(surf,teinte((.32+i*.22)*f),(x-a,y-b,2*a,2*b),math.pi,2*math.pi,max(1,int(s)))
            # anneaux segmentés qui tournent en sens contraires (couleurs du thème)
            for n, (r, v, arcs) in enumerate(((1.1, 0.35, ((0.0, 1.4), (2.1, 0.6), (3.6, 1.9))),
                                              (0.86, -0.55, ((0.4, 2.2), (3.3, 2.4))),
                                              (0.55, 0.9, ((0.0, 0.8), (1.6, 0.8), (3.2, 0.8), (4.8, 0.8))))):
                coul = pal[n % len(pal)] if n != 1 else None
                for debut_a, longueur in arcs:
                    trait(cercle_plat(r * Rext, 16, debut_a + t * v, longueur), teinte(0.3 * f, coul), teinte(f, coul))
            # ondes qui partent du centre (plus vives et plus rapides quand Jarvis parle ou écoute)
            periode = 2.6 - 1.4 * parle
            for k in range(2):
                ph = ((t / periode) + k / 2) % 1.0
                r = (0.2 + 1.1 * ph) * Rext
                v = (1 - ph) ** 2 * (0.55 + 0.45 * parle) * f
                if v > 0.03:
                    trait(cercle_plat(r, 72), teinte(0.25 * v, blanc), teinte(v, blanc))
            for i in range(7):                                   # filets de lumière qui ondulent dans le cône
                x = (-1 + 2 * i / 6 + 0.08 * math.sin(t * 0.9 + i * 1.7))
                h = (0.55 + 0.3 * math.sin(t * 1.1 + i)) * 1.05 * Rext
                bas, haut = cam.p(0.16 * x * Rext, Y, zc), cam.p((0.16 + 0.85 * h / (1.05 * Rext)) * x * Rext, Y - h, zc)
                milieu = ((bas[0] + haut[0]) / 2, (bas[1] + haut[1]) / 2)
                aa(surf, teinte(0.3 * f, blanc), bas[:2], milieu)
                aa(surf, teinte(0.12 * f, blanc), milieu, haut[:2])
            if not hasattr(self, "_holo_poussiere"):
                self._holo_poussiere = [[random.uniform(0, 6.3), random.uniform(0.1, 0.95), random.random(),
                                         random.uniform(0.4, 1.0)] for _ in range(40)]
            for q in self._holo_poussiere:                       # poussière lumineuse qui monte de la plateforme
                q[2] += (0.12 + 0.16 * parle) * q[3] * getattr(self, "_dt_holo", 1 / 30)
                if q[2] > 1:
                    q[0], q[1], q[2] = random.uniform(0, 6.3), random.uniform(0.1, 0.95), 0.0
                r = q[1] * 1.0 * Rext
                a = cam.p(r * math.cos(q[0] + t * 0.3), Y - q[2] * 1.9 * Rext, zc + r * math.sin(q[0] + t * 0.3))
                v = (1 - q[2]) * q[3] * f
                pygame.draw.circle(surf, teinte(v, blanc), a[:2], max(1, int(1.4 * s * a[3])))
                if q[3] > 0.85:
                    self._lueur_holo(surf, a[0], a[1], 7 * s, 7 * s, teinte(0.6 * v, blanc))

        if couche == "avant" and doux and self._forme>.9:
            # Deux lignes de mire latérales avec une impulsion qui remonte vers les cadrans.
            for signe in (-1,1):
                x=cx+signe*(self.w/2-23*s)
                y=cy+Rext*.25
                dx=-signe*12*s
                aa(surf,teinte(.58*f),(x,y-.45*Rext),(x,y+.32*Rext))
                aa(surf,teinte(.62*f),(x,y+.32*Rext),(x+dx,y+.32*Rext+12*s))
                for i in range(9):
                    v=.5+.5*math.cos(t*3+i*.68)
                    yy=y+(.27-i*.075)*Rext
                    aa(surf,teinte((.38+.58*v)*f,blanc),(x+dx*.22,yy),(x+dx*(.4+v*.45),yy))
                pygame.draw.circle(surf,teinte(.94*f,blanc),(x,y-.45*Rext),max(1,2*s))
        # Repères de télémétrie latéraux, sur le plan de la projection.
        if couche=="avant" and doux and self._forme>.9 and Rext>85*s:
            for sign in (-1,1):
                x=cx+sign*(self.w/2-49*s)
                y=cy+Rext*.78
                val=max(0.,min(1.,self._voix if sign==1 else self._micro))
                cl=pal[1%len(pal)]
                pts=[(x-sign*u*s,y+v*s) for u,v in ((-13,-15),(15,-15),(23,-7),(23,19),(-13,19))]
                pygame.draw.polygon(surf,teinte(.05),pts)                  # 2.23 (n° 259) : la plaque suit ses propres pans coupés
                self._fond_lisible((min(p[0] for p in pts),min(p[1] for p in pts),38*s,36*s))
                pygame.draw.aalines(surf,teinte(.68*f,cl),True,pts)
                for j in range(5):
                    xx=x+sign*(8-j*6)*s
                    aa(surf,teinte((.32+val*.6)*f,cl),(xx,y+13*s),(xx,y+(9-j*1.6-val*4)*s))
                texte=self._texte(self._police_hud(10*s),"MIC" if sign<0 else "VOX",_melange_ent(teinte(1.0,blanc),(255,255,255),.4))
                surf.blit(texte,texte.get_rect(center=(x-sign*4*s,y-7*s)))
                pygame.draw.aalines(surf,teinte(.56*f,cl),False,[(x-sign*23*s,y),(x-sign*33*s,y),
                        (x-sign*54*s,y-21*s),(x-sign*72*s,y-21*s)])
        # Gyroscope. Deux couronnes en vraie perspective, flanc extrudé et arêtes lumineuses.
        avant = couche == "avant"
        for n in range(2):
            angle = (.48 if n else -.48) + .29*math.sin(t*.69+n*3)
            ca,sa=math.cos(angle),math.sin(angle)
            incl=.32+.22*math.sin(t*.94+n*2)
            ci,si=math.cos(incl),math.sin(incl)
            rayon=Rext*(1.17 if n else 1.26)
            debut=t*(-.44 if n else .53)
            couleur=pal[n%len(pal)] if n else None
            for piece in range(12):
                a=debut+piece*math.pi/6
                if (math.sin(a+.23)<0)!=avant:
                    continue
                haut,bas=[],[]
                for j in range(6):
                    u=a+.091*j
                    x,z=math.cos(u)*rayon,math.sin(u)*rayon
                    prof=1/(1+z*ci/(Rext*5))
                    for pts,y in ((haut,-z*si),(bas,-z*si+(3 if n else 7)*s)):
                        pts.append((cx+(x*ca-y*sa)*prof,cy+(x*sa+y*ca)*prof))
                v=f*(.96 if avant else .36)*(.52+.48*abs(math.sin(a)))
                cible=surf
                if avant and doux:
                    cible=self.ecran
                if not n:
                    pygame.draw.polygon(cible,teinte(.32*v,couleur),haut+bas[::-1])
                    aas(cible,teinte(.71*v,couleur),False,bas)
                    aa(cible,teinte(v,blanc),haut[0],bas[0])
                lines(cible,teinte(.55*v,couleur),False,haut,max(1,int(s*(2 if n else 3))))
                aas(cible,teinte(v,blanc if piece%3==0 else couleur),False,haut)
                if piece%4==0:
                    pygame.draw.circle(cible,teinte(.42*v,couleur),haut[2],max(2,4*s))
                    self._cercle(cible,teinte(v,blanc),haut[2],max(1,2*s))

    def _badge_micro(self, surf, teinte, blanc, x, y, r):
        """Micro coupé : une petite pastille avec un micro barré, posée sur le bord du réacteur.
        Elle scintille doucement : une lueur qui va et vient autour, et la barre rouge qui s'éclaircit."""
        niveau = self._niveau_scintillement()
        self._rond_micro = pygame.Rect(int(x - r - 2), int(y - r - 2), int(2 * r + 4), int(2 * r + 4))
        for k, force in ((3, 0.16), (2, 0.30), (1, 0.50)):      # la lueur : trois anneaux de plus en plus proches
            pygame.draw.circle(surf, teinte(force * (0.35 + 0.65 * niveau)), (int(x), int(y)),
                               int(r + 2 + k * 2.2 * self.s), max(2, int(2.2 * self.s)))
        pygame.draw.circle(surf, self.fond, (int(x), int(y)), int(r + 2))
        self._fond_lisible((x - r - 2, y - r - 2, 2 * r + 4, 2 * r + 4))
        pygame.draw.circle(surf, teinte(0.9 + 0.1 * niveau), (int(x), int(y)), int(r), max(1, int(r / 6)))
        ep = max(1, int(r / 6))
        lc, hc = r * 0.42, r * 0.78
        pygame.draw.rect(surf, blanc, pygame.Rect(int(x - lc / 2), int(y - r * 0.62), int(lc), int(hc)),
                         border_radius=int(lc / 2))
        pygame.draw.arc(surf, blanc, pygame.Rect(int(x - r * 0.5), int(y - r * 0.45), int(r * 1.0), int(r * 0.85)),
                        math.pi, 2 * math.pi, ep)
        pygame.draw.line(surf, blanc, (x, y + r * 0.4), (x, y + r * 0.62), ep)
        pygame.draw.line(surf, blanc, (x - r * 0.25, y + r * 0.62), (x + r * 0.25, y + r * 0.62), ep)
        barre = _melange_ent((235, 80, 80), (255, 190, 190), 0.8 * niveau)
        pygame.draw.line(surf, barre, (x - r * 0.55, y - r * 0.55), (x + r * 0.55, y + r * 0.55), ep + 1)

    # 2.20 (TonyNio) : micro entièrement coupé : Jarvis n'entend plus rien, donc le réacteur dit lui-même comment rallumer.
    TEXTES_MICRO_COUPE = ("Clic droit sur le réacteur pour le rallumer", "Clic droit pour le rallumer", "Clic droit : rallumer")

    def _bandeau_micro(self, surf, teinte, blanc, cx, cy, largeur_max, bas_max=None):
        """Coupure entière : une pastille fixe « Micro coupé » et, dessous, comment le rallumer (la phrase la plus longue
        qui tient dans la largeur ; sur un très petit réacteur, « Micro coupé » seul)."""
        s = self.s
        grand, petit = self.police_titre, self.police_compacte
        lignes = [self._texte(grand, "Micro coupé", blanc)]
        for texte in self.TEXTES_MICRO_COUPE:
            if petit.size(texte)[0] <= largeur_max - 20 * s:
                lignes.append(self._texte(petit, texte, blanc))
                break
        lw = max(i.get_width() for i in lignes) + 18 * s
        lh = sum(i.get_height() for i in lignes) + 6 * s + 2 * s * (len(lignes) - 1)
        if bas_max is not None:                              # jamais plus bas que le haut du symbole ; jamais hors de la fenêtre
            cy = max(lh / 2 + 2 * s, min(cy, bas_max - lh / 2))
        boite = pygame.Rect(int(cx - lw / 2), int(cy - lh / 2), int(lw), int(lh))
        self._boite_micro = boite
        rayon = int(min(lh / 2, 9 * s))
        pygame.draw.rect(surf, self.fond, boite, border_radius=rayon)
        self._fond_lisible(boite)
        pygame.draw.rect(surf, teinte(0.85), boite, max(1, int(1.5 * s)), border_radius=rayon)
        y = boite.top + 3 * s
        for image in lignes:
            surf.blit(image, image.get_rect(midtop=(boite.centerx, int(y))))
            y += image.get_height() + 2 * s

    def _bandeau_rappel(self, surf, teinte, blanc, cx, cy, largeur_max, bas_max=None):
        """Pendant qu'un rappel sonne : une pastille avec son texte, posée sur le bas du réacteur."""
        texte = (getattr(self.src, "texte_actuel", "") or "").strip()
        if not texte:
            return
        police = self.police_titre
        while len(texte) > 4 and police.size(texte)[0] > largeur_max - 20 * self.s:
            texte = texte[:-2].rstrip() + "…" if not texte.endswith("…") else texte[:-3].rstrip() + "…"
        image = self._texte(police, texte, blanc)
        lw, lh = image.get_width() + 18 * self.s, image.get_height() + 6 * self.s
        if bas_max is not None:                              # micro coupé : le rappel laisse voir le symbole
            cy = min(cy, bas_max - lh / 2)
        boite = self._boite_rappel = pygame.Rect(int(cx - lw / 2), int(cy - lh / 2), int(lw), int(lh))
        clignote = 0.6 + 0.4 * math.sin(time.time() * 5)
        pygame.draw.rect(surf, self.fond, boite, border_radius=int(lh / 2))
        self._fond_lisible(boite)
        pygame.draw.rect(surf, teinte(clignote), boite, max(1, int(1.5 * self.s)), border_radius=int(lh / 2))
        surf.blit(image, image.get_rect(center=boite.center))

    @staticmethod
    def _symbole_meteo(surf, phenomene, cx, cy, r, couleur, s):
        """Un symbole simple dessiné en traits : éclair, gouttes, flocon, soleil, thermomètre, vent ou vagues."""
        epais = max(2, int(3 * s))
        if phenomene == "orages":
            pts = [(0.15, -1), (-0.45, 0.1), (0.0, 0.1), (-0.2, 1), (0.5, -0.2), (0.05, -0.2), (0.35, -1)]
            pygame.draw.polygon(surf, couleur, [(cx + x * r, cy + y * r) for x, y in pts])
        elif phenomene in ("pluie-inondation", "crues"):
            for dx, dy, k in ((-0.45, -0.15, 0.55), (0.45, -0.15, 0.55), (0.0, 0.25, 0.7)):
                x, y, t = cx + dx * r, cy + dy * r, k * r
                pygame.draw.circle(surf, couleur, (int(x), int(y + 0.35 * t)), max(2, int(0.42 * t)))
                pygame.draw.polygon(surf, couleur, [(x, y - 0.75 * t), (x - 0.41 * t, y + 0.3 * t),
                                                    (x + 0.41 * t, y + 0.3 * t)])
            if phenomene == "crues":
                pygame.draw.line(surf, couleur, (cx - r, cy + 0.95 * r), (cx + r, cy + 0.95 * r), epais)
        elif phenomene in ("neige-verglas", "grand froid", "avalanches"):
            for k in range(6):
                a = k * math.pi / 3
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                pygame.draw.line(surf, couleur, (cx, cy), (x, y), epais)
                for c in (-1, 1):                          # les petites branches du flocon
                    mx, my = cx + 0.6 * r * math.cos(a), cy + 0.6 * r * math.sin(a)
                    b = a + c * 0.7
                    pygame.draw.line(surf, couleur, (mx, my), (mx + 0.3 * r * math.cos(b),
                                                           my + 0.3 * r * math.sin(b)), max(1, epais - 1))
        elif phenomene == "canicule":
            pygame.draw.circle(surf, couleur, (int(cx), int(cy)), max(3, int(0.45 * r)))
            for k in range(8):
                a = k * math.pi / 4
                pygame.draw.line(surf, couleur, (cx + 0.62 * r * math.cos(a), cy + 0.62 * r * math.sin(a)),
                                 (cx + r * math.cos(a), cy + r * math.sin(a)), epais)
        else:                                              # vent violent, vagues-submersion : trois ondulations
            for j, dy in enumerate((-0.5, 0.0, 0.5)):
                pts = [(cx + (i / 10 * 2 - 1) * r * (1 - 0.15 * j),
                        cy + dy * r + 0.18 * r * math.sin(i / 10 * 2 * math.pi)) for i in range(11)]
                pygame.draw.lines(surf, couleur, False, pts, epais)

    def _veille_profonde(self, maintenant):
        """2.20 : vrai quand ralentir encore le dessin ne se voit pas : veille, réacteur rétréci, rien depuis deux
        minutes, aucun son du PC, et le cœur ne suit pas la souris. Au moindre doute : faux, l'allure habituelle."""
        regard, avant = self._regard, getattr(self, "_regard_avant", None)
        self._regard_avant = regard
        immobile = avant is not None and math.hypot(regard[0] - avant[0], regard[1] - avant[1]) < 0.2
        return (self.src.etat_actuel in ("veille", "pause") and self._forme <= 0.02 and immobile
                and self._musique <= 0.02 and jarvis_claude.niveau_musique <= 0.01
                and maintenant - max(self._dernier_actif, getattr(self, "_dernier_eveil", 0.0), self.t0) > DELAI_PROFOND)

    def _attendre_profond(self, debut, duree):
        """Attend l'image suivante par petits pas et rend la main dès qu'il se passe quelque chose : le réveil du
        réacteur est aussi rapide qu'avant, même au ralenti. Vrai si l'attente a été écourtée."""
        texte = self.src.texte_depuis
        while True:
            reste = duree - (time.perf_counter() - debut)
            if reste <= 0:
                return False
            time.sleep(min(0.04, reste))
            if (self.src.etat_actuel not in ("veille", "pause") or self.src.texte_depuis != texte
                    or jarvis_claude.niveau_musique > 0.01 or pygame.event.peek()):
                return True

    def _suivre_regard(self, cx, cy, R, dt):
        """Décalage du cœur vers la souris quand elle s'approche du réacteur (sinon il revient au centre)."""
        cible = (0.0, 0.0)
        if REGARD_SOURIS and self._k > 0.3:
            try:
                x, y = self._curseur()
                fx, fy = self._position()
                dx, dy = x - (fx + cx), y - (fy + cy)
                distance = math.hypot(dx, dy)
                if 1 < distance < R * 5:
                    force = FORCE_REGARD * R * min(1.0, distance / (1.2 * R)) * min(1.0, (R * 5 - distance) / (R * 1.5))
                    cible = (dx / distance * force, dy / distance * force)
            except Exception:
                pass
        f = 1 - math.exp(-dt * 6)
        self._regard = (self._regard[0] + (cible[0] - self._regard[0]) * f,
                        self._regard[1] + (cible[1] - self._regard[1]) * f)
        return self._regard

    def _est_nuit(self, maintenant):
        """Vrai entre le coucher et le lever du soleil chez l'utilisateur (calcul local, revu toutes les 5 min)."""
        if maintenant - self._nuit_calcul < 300:
            return self._nuit
        self._nuit_calcul = maintenant
        heure = time.localtime()
        minutes = heure.tm_hour * 60 + heure.tm_min
        try:
            _, lat, lon = jarvis_claude.jarvis_commandes.VILLE_DEFAUT
            lever, coucher = _soleil(float(lat), float(lon), heure.tm_yday, heure.tm_gmtoff / 60)
        except Exception:
            lever, coucher = 7 * 60, 19 * 60
        self._nuit = minutes < lever or minutes > coucher
        return self._nuit

    def _detecter_fete(self, maintenant):
        """Minuit passé, ou anniversaire annoncé par Jarvis : lance l'animation (et un petit message)."""
        jour = time.strftime("%Y-%m-%d")
        if jour != self._jour:
            self._jour = jour
            if time.localtime().tm_hour == 0:
                self._fete = (maintenant, "minuit")
                self._message("Minuit : une nouvelle journée commence !")
        demande = getattr(jarvis_claude, "fete_demandee", None)
        if demande and demande[0] != self._fete_vue:
            self._fete_vue = demande[0]
            self._fete = (maintenant, demande[1])
            if demande[1] == "anniversaire":
                self._message("Joyeux anniversaire !")

    def _message(self, texte):
        try:
            self.src.changer_texte(texte)
        except Exception:
            pass

    def _prochain_rappel(self):
        """Le prochain minuteur ou rappel, relu une fois par seconde."""
        import jarvis_extras, jarvis_profils
        ident = jarvis_profils.actif()
        cle = (jarvis_extras.invite(), ident, jarvis_profils.auteur_memoire(ident))
        maintenant = time.monotonic()
        if cle != getattr(self, "_rappel_profil", None) or maintenant - self._rappel_lu > 1:
            self._rappel_profil = cle
            self._rappel_lu = maintenant
            try:
                self._rappel = jarvis_claude.jarvis_commandes.prochain_rappel()
            except Exception:
                self._rappel = None
        return self._rappel

    def _couronne(self, surf, teinte, blanc, eclat, e, t, dt, cx, cy, Rext):
        """Couronne de graduations autour du réacteur : elle dessine le spectre du son en direct."""
        s, n = self.s * (0.55 + 0.45 * min(1.0, self._k)), NB_GRADUATIONS
        if e == "reponse":
            spectre, gain = jarvis_voix.spectre, 1.0
        elif e == "ecoute":
            spectre, gain = jarvis_claude.spectre_micro, 1.0
        else:
            spectre, gain = None, 0.0
        if spectre is not None and len(spectre):
            bandes = np.asarray(spectre, dtype=float)
            cible = np.interp(self._grad_bande * (len(bandes) - 1), np.arange(len(bandes)), bandes[::-1]) * gain
        elif e == "traitement":            # une comète fait le tour pendant que Jarvis réfléchit
            cible = np.maximum(0, np.cos((np.arange(n) * (2 * math.pi / n) - t * 5) / 2)) ** 24 * 0.9
        elif e == "erreur":
            cible = np.full(n, 0.35 + 0.35 * math.sin(t * 6))
        elif e == "rappel":                # deux éclats tournent autour de la couronne, qui bat en rythme
            angle = np.arange(n) * (2 * math.pi / n) - t * 4
            cible = np.maximum(0, np.cos(angle)) ** 10 * 0.9 + 0.30 + 0.20 * math.sin(t * 8)
            if jarvis_voix.spectre is not None:
                bandes = np.asarray(jarvis_voix.spectre, dtype=float)
                cible = np.maximum(cible, np.interp(self._grad_bande * (len(bandes) - 1),
                                                    np.arange(len(bandes)), bandes[::-1]))
        else:                              # veille : une lente respiration parcourt la couronne
            cible = 0.12 + 0.10 * np.sin(t * 1.1 + np.arange(n) * (4 * math.pi / n))
            if self._musique > 0.02:       # musique : des vagues font le tour de la couronne, au rythme du son
                vagues = 0.5 + 0.5 * np.sin(np.arange(n) * (6 * math.pi / n) - t * 3.2)
                cible = np.maximum(cible, self._musique * (0.25 + 0.75 * vagues ** 2))
            # Un minuteur ou un rappel en attente : la couronne est pleine au départ et se vide
            # dans le sens des aiguilles d'une montre, à partir du haut
            rappel = self._prochain_rappel()
            if rappel:
                quand, debut, _ = rappel
                reste = max(0.0, min(1.0, (quand - time.time()) / max(1.0, quand - debut)))
                depuis_haut = (np.arange(n) + n // 4) % n          # 0 = graduation du haut
                cible = np.where(depuis_haut >= (1 - reste) * n, 0.75, 0.04)
        monte = cible > self._niveaux
        self._niveaux += (cible - self._niveaux) * np.where(monte, 1 - math.exp(-dt * 30), 1 - math.exp(-dt * 9))
        niveaux = np.clip(self._niveaux, 0, 1)

        r0 = Rext * 0.915
        longueurs = Rext * (0.018 + 0.067 * niveaux)
        longueurs[::6] += Rext * 0.012                 # une graduation sur six est plus longue
        rot = 0.0 if (spectre is None and e not in ("traitement", "erreur") and self._prochain_rappel()) else t * 0.05
        cr, sr = math.cos(rot), math.sin(rot)
        gc = self._grad_cos * cr - self._grad_sin * sr
        gs = self._grad_sin * cr + self._grad_cos * sr
        x0, y0 = cx + r0 * gc, cy + r0 * gs
        x1, y1 = cx + (r0 + longueurs) * gc, cy + (r0 + longueurs) * gs
        epais = max(1, int(1.6 * s))
        forces = np.minimum(1.0, 0.50 + 0.60 * niveaux) * (0.75 + 0.25 * eclat)
        trait = pygame.draw.line
        visibles = n if self._naissance >= 1 else int(n * getattr(self, "_naissance_couronne", self._naissance))   # au lancement, elles apparaissent une à une
        palette = getattr(self.src, "COULEURS_VEILLE", None) if e == "veille" else None
        if palette:                                    # veille : dégradé des couleurs tout autour de la couronne
            couleurs = [_rgb(c) for c in palette]
            decalage = t / max(1.0, getattr(self.src, "CYCLE_VEILLE", 12))
        for i in range(visibles):
            f = forces[i]
            if palette:
                vers = _degrade(couleurs, decalage + i * len(couleurs) / n)
                trait(surf, teinte(f, vers), (x0[i], y0[i]), (x1[i], y1[i]), epais)
                continue
            trait(surf, teinte(f, blanc if f > 0.8 else None), (x0[i], y0[i]), (x1[i], y1[i]), epais)

        # Deux arcs lumineux tournent en sens inverse juste à l'intérieur des graduations
        ra = Rext * 0.895
        for sens, depart, etendue in ((1, 0.0, 1.0), (-1, 2.4, 0.6)):
            a0 = sens * t * (0.5 if e in ("veille", "pause", "demarrage") else 1.6) + depart
            angles = a0 + np.linspace(0, etendue, 14)
            pts = np.column_stack((cx + ra * np.cos(angles), cy + ra * np.sin(angles)))
            pygame.draw.aalines(surf, teinte(0.75 * eclat), False, pts)

    def _suivre_meteo(self):
        """La température et le ciel de la ville réglée, relus tous les quarts d'heure (Open-Meteo, sans clé)."""
        time.sleep(4)                                # (30/11/2026 : 4 s au lieu de 20, la météo s'affiche vite)
        while True:
            try:
                import jarvis_commandes as c
                _, lat, lon = c.VILLE_DEFAUT
                d = c._json(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                            "&current=temperature_2m,weather_code&timezone=auto")["current"]
                self.meteo = (round(d["temperature_2m"]), int(d["weather_code"]))
            except Exception:
                time.sleep(60)                       # pas de connexion (PC qui démarre…) : on réessaie dans 1 minute
                continue
            time.sleep(900)

    @staticmethod
    def _icone_ciel(surf, code, x, y, r, couleur, blanc):
        """Un petit pictogramme : soleil (ciel clair), nuage, nuage et pluie, ou nuage et neige."""
        if code <= 1:
            pygame.draw.circle(surf, couleur, (x, y), r * 0.5)
            for i in range(8):
                a = i * math.pi / 4
                pygame.draw.line(surf, couleur, (x + r * 0.72 * math.cos(a), y + r * 0.72 * math.sin(a)),
                                 (x + r * math.cos(a), y + r * math.sin(a)), max(1, int(r * 0.14)))
            return
        for dx, dy, rr in ((-0.42, 0.12, 0.38), (0.0, -0.12, 0.5), (0.45, 0.12, 0.36)):
            pygame.draw.circle(surf, blanc, (x + dx * r, y + dy * r), rr * r)
        pygame.draw.rect(surf, blanc, (x - 0.8 * r, y + 0.05 * r, 1.6 * r, 0.45 * r))
        if code >= 51:                                  # pluie, averses, neige, orages : quelques traits dessous
            for dx in (-0.45, 0.0, 0.45):
                pygame.draw.line(surf, couleur, (x + dx * r, y + 0.7 * r), (x + (dx - 0.15) * r, y + 1.1 * r), max(1, int(r * 0.14)))

    def _relief_panneau(self, surf, blanc, x0, y0, x1, y1, k, eclat=1.0, degrade=True):
        """Donne du volume à un panneau : un dégradé doux, un bord clair en haut et à gauche,
        un bord sombre en bas et à droite (le contour a deux angles coupés : haut-gauche et bas-droite)."""
        if not RELIEF:
            return
        s = self.s
        fond = self.fond
        if self._holo_actif():
            # Verre bleu nuit biseauté et rainure lumineuse, sans surfaces supplémentaires.
            d=max(1,int(s))
            for i in range(8):
                haut=y0+(y1-y0)*i/8
                bas=y0+(y1-y0)*(i+1)/8
                couleur=_melange_ent((4,12,25),self.couleur,(.13-.012*i)*eclat)
                pygame.draw.polygon(surf,couleur,[(x0+max(0,k-haut+y0),haut),
                    (x1-max(0,k+haut-y1),haut),(x1-max(0,k+bas-y1),bas),(x0+max(0,k-bas+y0),bas)])
            # Capsules latérales, sous le premier plan de lecture.
            for xx,dx in ((x0,1),(x1,-1)):
                ym=(y1+y0)/2
                points=[(xx+u*s*dx,ym+v*s) for u,v in ((1,-16),(7,-11),(7,11),(1,16))]
                pygame.draw.polygon(surf,_melange_ent(fond,self.couleur,.5*eclat),points)
                pygame.draw.aalines(surf,blanc,False,points)
                for k0 in (-1,0,1):
                    pygame.draw.line(surf,self.fond,(xx+dx*2*s,ym+k0*5*s),(xx+dx*5*s,ym+k0*5*s),max(1,int(s*2)))
            # Tresses d'alimentation sur la lèvre du verre.
            for j in range(13):
                x=(x0+x1)/2+(j-6)*6*s
                pygame.draw.line(surf,_melange_ent(fond,blanc,.64*eclat),(x,y0+2*s),(x+2*s,y0+4*s),max(1,int(2*s)))
            # Des chanfreins à trois tons matérialisent l'épaisseur des plaques.
            face=_melange_ent(fond,self.couleur,.46*eclat)
            edge=_melange_ent(fond,blanc,.86*eclat)
            for x,y,dx,dy in ((x0,y0,1,1),(x1,y1,-1,-1)):
                def coin(u,v):
                    return (x+dx*u*s,y+dy*v*s)
                pygame.draw.polygon(surf,face,[coin(0,10),coin(10,0),coin(78,0),coin(71,4),coin(13,4),coin(4,13),coin(4,32),coin(0,37)])
                pygame.draw.aalines(surf,edge,False,[coin(2,31),coin(2,11),coin(11,2),coin(67,2)])
                for i in range(3):
                    a=81+i*7
                    pygame.draw.aaline(surf,edge,coin(a,1),coin(a-4,4))
            for xa,ya,xb,yb in ((x0+k,y0+2*d,x1-2*d,y0+2*d),(x0+2*d,y0+k,x0+2*d,y1-2*d)):
                pygame.draw.aaline(surf,_melange_ent(fond,blanc,.27*eclat),(xa,ya),(xb,yb))
            pygame.draw.line(surf,(2,7,16),(x0+d,y1-2*d),(x1-k,y1-2*d),d)
            return
        if degrade:
            haut = y1 - y0
            bande = max(2.0, 7 * s)
            for yy in range(int(y0) + 1, int(y1), 2):
                p = (yy - y0) / haut
                xg = x0 + max(0.0, k - (yy - y0)) + 1
                xd = x1 - max(0.0, (yy - y0) - (haut - k)) - 1
                if p < 0.5:
                    couleur = _melange_ent(fond, blanc, 0.20 * (1 - 2 * p) * eclat)
                else:
                    couleur = None
                if yy > y1 - bande:                                   # le bas s'assombrit : le panneau a une épaisseur
                    couleur = _melange_ent(fond, (0, 0, 0), 0.6 * (1 - (y1 - yy) / bande))
                if couleur:
                    pygame.draw.line(surf, couleur, (xg, yy), (xd, yy), 2)
        d, ep = 2.5 * s, max(2, int(2.2 * s))
        clair = _melange_ent(fond, blanc, 0.70 * eclat)
        mi = _melange_ent(fond, blanc, 0.40 * eclat)
        sombre = _melange_ent(fond, (0, 0, 0), 0.9)
        pygame.draw.line(surf, clair, (x0 + k + d, y0 + d), (x1 - d, y0 + d), ep)             # bord haut
        pygame.draw.line(surf, mi, (x0 + d, y0 + k + d), (x0 + d, y1 - d), ep)                # bord gauche
        pygame.draw.aaline(surf, clair, (x0 + d, y0 + k + d), (x0 + k + d, y0 + d))         # angle coupé haut-gauche
        pygame.draw.line(surf, sombre, (x0 + d, y1 - d), (x1 - k - d, y1 - d), ep)            # bord bas
        pygame.draw.line(surf, sombre, (x1 - d, y0 + d), (x1 - d, y1 - k - d), ep)            # bord droit
        pygame.draw.aaline(surf, sombre, (x1 - d, y1 - k - d), (x1 - k - d, y1 - d))        # angle coupé bas-droit

    def _biseau_disque(self, surf, contour, cx, cy, R, fond, blanc, eclat, c_fond, s):
        """Le bord du disque : clair en haut à gauche, sombre en bas à droite, en traits lissés.
        Tracé après le halo, pour rester net (le halo, lui, floute ce qui est dessous)."""
        pts = np.asarray(contour, dtype=float)
        n_c = len(pts)
        sui = np.roll(pts, -1, axis=0)
        mil = (pts + sui) / 2 - (cx, cy)
        norme = np.hypot(mil[:, 0], mil[:, 1])
        norme[norme == 0] = 1.0
        traces = []
        for ret, poids in ((0.986, 1.0), (0.964, 0.55)):
            serie = ((pts - (cx, cy)) * ret + (cx, cy)).tolist()
            serie.append(serie[0])
            traces.append((serie, poids))
        for sens, (dx, dy) in ((1, (-0.707, -0.707)), (-1, (0.707, 0.707))):
            inte = np.clip(((mil[:, 0] * dx + mil[:, 1] * dy) / norme - 0.2) / 0.7, 0.0, 1.0)
            niveau = np.ceil(inte * 3).astype(int)               # 0 : rien, 1 à 3 : de plus en plus fort
            for lv in (1, 2, 3):
                actif = niveau == lv
                if not actif.any():
                    continue
                force = lv / 3.0
                # Frontières des segments consécutifs, communes aux deux traits.
                bornes = np.flatnonzero(np.diff(actif, prepend=False, append=False)).tolist()
                for serie, poids in traces:
                    if sens == 1:
                        couleur = _melange_ent(fond, blanc, 0.85 * force * poids * c_fond * eclat)
                    else:
                        couleur = _melange_ent(fond, (0, 0, 0), 1.0 * force * poids * c_fond)
                    for a, b in zip(bornes[::2], bornes[1::2]):
                        pygame.draw.aalines(surf, couleur, False, serie[a:b+1])
        rg = R * 0.86                                  # reflet de verre : un croissant lumineux en haut
        for i in range(2):
            r2 = rg - i * 1.5 * s
            pygame.draw.arc(surf, _melange_ent(fond, blanc, (0.17 - 0.08 * i) * eclat * c_fond),
                            (cx - r2, cy - r2, 2 * r2, 2 * r2), math.radians(55), math.radians(125), max(2, int(2.0 * s)))

    def _tablettes_vues(self):
        """Les tablettes en ligne, rafraîchies toutes les 2 secondes seulement (ça lit des fichiers)."""
        maintenant = time.time()
        if maintenant - getattr(self, "_tablettes_t", 0) > 2.0:
            self._tablettes_t = maintenant
            try:
                import jarvis_tablette
                self._tablettes_liste = jarvis_tablette.tablettes_en_ligne()
            except Exception:
                self._tablettes_liste = getattr(self, "_tablettes_liste", [])
        return self._tablettes_liste

    def _sans_reseau(self, t):
        """Vrai si Windows n'a aucune connexion réseau (question posée à Windows toutes les 15 s, rien n'est envoyé)."""
        if t - getattr(self, "_reseau_vu", -99.0) > 15:
            self._reseau_vu = t
            try:
                import ctypes
                drapeaux = ctypes.c_ulong(0)
                self._hors_reseau = not ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(drapeaux), 0)
            except Exception:
                self._hors_reseau = False                  # dans le doute, on n'affiche rien
        return getattr(self, "_hors_reseau", False)

    def _panneau(self, surf, teinte, blanc, eclat, titre, cx, dt=0.05):
        src, s = self.src, self.s
        yb = self.yp
        x0, x1 = 5 * s, self.w - 5 * s
        y0, y1 = yb + 4 * s, self.h - 3 * s
        k = 9 * s
        contour = [(x0 + k, y0), (x1, y0), (x1, y1 - k), (x1 - k, y1), (x0, y1), (x0, y0 + k)]
        pygame.draw.polygon(surf, self.fond, contour)
        self._relief_panneau(surf, blanc, x0, y0, x1, y1, k, eclat)
        pygame.draw.aalines(surf, teinte(0.28 * eclat), True, contour)
        # Équerres lumineuses dans les deux angles droits
        e, ep = 14 * s, max(2, int(2 * s))
        if getattr(self, "_en_alerte", False):       # pendant un rappel, les équerres s'agrandissent et clignotent
            e *= 1.6 + 0.6 * math.sin(time.time() * 8)
            ep += 1
        pygame.draw.lines(surf, teinte(1.0), False, [(x1 - e, y0), (x1, y0), (x1, y0 + e)], ep)
        pygame.draw.lines(surf, teinte(1.0), False, [(x0, y1 - e), (x0, y1), (x0 + e, y1)], ep)
        self._reflet(surf, teinte, blanc, contour, time.time())

        yt = yb + 17 * s
        decal = 6 * s                                   # le titre se décale un peu : un point lumineux le précède
        if getattr(self, "_micro_coupe", False):
            # Micro coupé : le titre scintille doucement (même effet que les jauges à 90 % et plus)
            niveau = self._niveau_scintillement()
            image = self._poser_texte(surf, self.police_titre, titre.upper(),
                                      _melange_ent(teinte(1.0), (255, 255, 255), 0.80 * niveau),
                                      _melange_ent(self.fond, teinte(1.0), 0.20 + 0.55 * niveau),
                                      center=(cx + decal, yt))
        else:
            image = self._texte(self.police_titre, titre.upper(), teinte(1.0))
            surf.blit(image, image.get_rect(center=(cx + decal, yt)))
        # Le point d'état : il clignote quand Jarvis écoute ou réfléchit
        battement = 1.0
        if self.src.etat_actuel in ("ecoute", "traitement"):
            battement = 0.35 + 0.65 * abs(math.sin(time.time() * (4 if self.src.etat_actuel == "ecoute" else 6)))
        xp = cx + decal - image.get_width() / 2 - 9 * s
        pygame.draw.circle(surf, teinte(0.35 * battement), (xp, yt), 5.5 * s)
        pygame.draw.circle(surf, teinte(battement, blanc), (xp, yt), 3 * s)
        demi = image.get_width() / 2 + 10 * s
        gauche_titre = xp - 9 * s
        # À droite : la météo, puis l'heure, quand il reste de la place
        heure = self._texte(self.police_jauge, time.strftime("%H:%M"), teinte(0.6))
        fin_ligne = x1 - 12 * s
        if not self._holo_actif() and cx + decal + demi + heure.get_width() + 22 * s < x1:
            surf.blit(heure, heure.get_rect(midright=(x1 - 10 * s, yt)))
            fin_ligne = x1 - 16 * s - heure.get_width()
            if self.meteo is not None:
                temp = self._texte(self.police_jauge, f"{self.meteo[0]}°", teinte(0.75, blanc))
                if cx + decal + demi + heure.get_width() + temp.get_width() + 46 * s < x1:
                    surf.blit(temp, temp.get_rect(midright=(fin_ligne - 2 * s, yt)))
                    self._icone_ciel(surf, self.meteo[1], fin_ligne - temp.get_width() - 12 * s, yt - 1 * s, 5.5 * s,
                                     teinte(0.9), teinte(0.7, blanc))
                    fin_ligne -= temp.get_width() + 26 * s
        # À gauche : un voyant par tablette (allumé si elle est en ligne), avec l'initiale et la batterie
        debut_ligne = x0 + k + 4 * s
        try:
            import jarvis_tablette
            tablettes = self._tablettes_vues()
        except Exception:
            tablettes = []
        for prenom, en_ligne, pile in tablettes[:3]:
            etiquette = prenom[:1].upper() + (f" {pile}%" if en_ligne and pile is not None else "")
            img = self._texte(self.police_compacte, etiquette, teinte(0.75 if en_ligne else 0.35, blanc))
            if debut_ligne + 12 * s + img.get_width() > gauche_titre - 6 * s:
                break
            couleur = (61, 220, 132) if en_ligne else teinte(0.3)
            if en_ligne and pile is not None and pile <= 15:
                couleur = (255, 140, 66)
            pygame.draw.circle(surf, couleur, (debut_ligne + 3 * s, yt), 3 * s)
            surf.blit(img, img.get_rect(midleft=(debut_ligne + 9 * s, yt)))
            debut_ligne += 15 * s + img.get_width()
        if gauche_titre > debut_ligne + 6 * s:
            pygame.draw.line(surf, teinte(0.45), (debut_ligne, yt), (gauche_titre, yt))
        if fin_ligne > cx + decal + demi:
            pygame.draw.line(surf, teinte(0.45), (cx + decal + demi, yt), (fin_ligne, yt))

        if src.AFFICHER_SYSTEME:
            jauges = self._mesures()
            colonne = (x1 - x0 - 14 * s) / len(jauges)
            eteint = teinte(0.14)
            couleurs_veille = self._couleurs_jauges(len(jauges))
            maintenant = time.time()
            garder = maintenant - self._histo_quand >= 3          # un point de courbe toutes les 3 secondes
            if garder:
                self._histo_quand = maintenant
            for i, (nom, valeur, unite) in enumerate(jauges):
                xc = x0 + 7 * s + colonne * (i + 0.5)
                couleur = ((255, 77, 77) if valeur >= 90 else (255, 165, 58) if valeur >= 75
                           else couleurs_veille[i] if couleurs_veille else teinte(0.95))
                police = self.police_jauge if len(jauges) <= 4 else self.police_jauge_petite
                self._etiquette(surf, police, nom, valeur, unite, couleur, xc, yb + 36 * s)
                # Une barre fine et arrondie, qui glisse vers la nouvelle valeur au lieu de sauter
                lisse = self._jauges.get(nom, valeur)
                lisse += (valeur - lisse) * (1 - math.exp(-dt * 6))
                self._jauges[nom] = lisse
                large = colonne * 0.82
                xa, ya, haut = xc - large / 2, yb + 44 * s, max(3, int(4 * s * (1.4 if self._holo_actif() else 1)))
                rayon = haut // 2
                pygame.draw.rect(surf, eteint, (xa, ya, large, haut), border_radius=rayon)
                for depart, sens, plein in self._parts_jauge(nom, lisse, xa, large, dt):
                    if plein < 2:
                        continue
                    pygame.draw.rect(surf, couleur, (depart if sens > 0 else depart - plein, ya, plein, haut), border_radius=rayon)
                    pygame.draw.circle(surf, _melange_ent(couleur, (255, 255, 255), 0.6), (depart + sens * (plein - rayon), ya + haut / 2), rayon)
                if self._holo_actif():
                    for j in range(1,10):
                        x=xa+large*j/10
                        pygame.draw.line(surf,(8,20,33),(x,ya),(x,ya+haut-1))
                    if i:
                        x=xc-colonne/2
                        pygame.draw.line(surf,teinte(.23),(x,yb+30*s),(x,yb+56*s))
                # ... et dessous, la courbe des dernières minutes
                histo = self._historique.setdefault(nom, [])
                if garder:
                    histo.append(min(100.0, max(0.0, float(valeur))))
                    del histo[:-40]
                if len(histo) >= 2:
                    y_bas, h_courbe = yb + 59 * s, 9 * s
                    pas = large / 39
                    depart = xa + large - pas * (len(histo) - 1)
                    pts = [(depart + j * pas, y_bas - v / 100 * h_courbe) for j, v in enumerate(histo)]
                    pygame.draw.polygon(surf, _melange_ent(self.fond, couleur, 0.16), pts + [(pts[-1][0], y_bas), (pts[0][0], y_bas)])
                    pygame.draw.aalines(surf, _melange_ent(self.fond, couleur, 0.85), False, pts)

    # ---------- Fenêtre de discussion (au-dessus du réacteur) ----------

    def _mettre_en_lignes(self, texte, largeur):
        """Découpe le texte en lignes qui tiennent dans la largeur (gardé en mémoire tant qu'il ne change pas)."""
        cle = (texte, int(largeur), id(self.police_discussion))
        if self._lignes[0] == cle:
            return self._lignes[1]
        mesure = self.police_discussion.size
        lignes, ligne = [], ""
        for mot in texte.split(" "):
            essai = (ligne + " " + mot) if ligne else mot
            if mesure(essai)[0] <= largeur:
                ligne = essai
                continue
            if ligne:
                lignes.append(ligne)
            while mesure(mot)[0] > largeur and len(mot) > 1:     # un mot plus long que la ligne : on le coupe
                n = len(mot) - 1
                while n > 1 and mesure(mot[:n])[0] > largeur:
                    n -= 1
                lignes.append(mot[:n])
                mot = mot[n:]
            ligne = mot
        if ligne:
            lignes.append(ligne)
        self._lignes = (cle, lignes)
        return lignes

    def _invite(self):
        """Fenêtre de discussion vide : « Clique ici pour écrire à Jarvis », puis des idées de demandes, tour à tour."""
        maintenant = time.time()
        if maintenant < getattr(self, "_rapport_jusqua", 0):
            return ENCOURAGER_RAPPORT
        if (self._forme > 0.95 and maintenant - getattr(self, "_rapport_dernier", 0) >= DELAI_ENTRE_RAPPELS_RAPPORT
                and self._encourager_rapport()):
            self._rapport_dernier = maintenant
            self._rapport_jusqua = maintenant + DUREE_RAPPEL_RAPPORT
            return ENCOURAGER_RAPPORT
        # Un cycle de 6 phrases : 5 phrases de 6 secondes (invitation, idée, idée, invitation, idée), puis la chaîne
        # YouTube, qui reste affichée plus longtemps
        cycle = 5 * DUREE_IDEE + DUREE_CHAINE_YOUTUBE
        numero = int(maintenant / cycle)
        place = maintenant - numero * cycle
        if place >= 5 * DUREE_IDEE:
            # 2.14 : une fois sur 5, ce passage présente le soutien volontaire (4 YouTube pour 1 soutien) ; jamais pour un
            # enfant ni quand les suggestions sont coupées (vérifié au plus toutes les 5 s, rien au repos)
            if numero % 5 == 4:
                try:
                    import jarvis_soutien
                    if jarvis_soutien.bandeau_autorise():
                        return jarvis_soutien.phrase_bandeau(numero)
                except Exception as erreur:
                    print("Bandeau de soutien :", erreur)
            return CHAINE_YOUTUBE
        case = int(place / DUREE_IDEE)
        if case == 2 and numero % 5 == 2:
            import jarvis_soutien
            if jarvis_soutien.bandeau_autorise():
                return __import__("jarvis_discord").BANDEAU
        if case % 3 == 0:
            return INVITE_SAISIE
        return "Essaie : « " + random.Random(numero * 5 + case).choice(IDEES) + " »"

    def _encourager_rapport(self):
        """Faut-il glisser l'invitation au rapport Complet ? (relu toutes les 5 secondes seulement)"""
        maintenant = time.time()
        memo = getattr(self, "_memo_rapport", None)
        if memo is None or maintenant - memo[0] > 5:
            try:
                import jarvis_rapports
                memo = (maintenant, jarvis_rapports.a_encourager_complet())
            except Exception:
                memo = (maintenant, False)
            self._memo_rapport = memo
        return memo[1]

    def _texte_rappel(self):
        """« dans 3:20 · minuteur » : le prochain minuteur ou rappel, ou « » s'il n'y en a pas."""
        rappel = self._prochain_rappel()
        if not rappel:
            return ""
        quand, _, message = rappel
        reste = quand - time.time()
        if reste < 3600:
            moment = "dans %d:%02d" % (max(0, reste) // 60, max(0, reste) % 60)
        else:
            moment = "à " + time.strftime("%H:%M", time.localtime(quand))
        message = re.sub(r"^Rappel : |\.$", "", message)
        if message.startswith("Le minuteur") or message.startswith("Il est"):
            message = "minuteur" if message.startswith("Le minuteur") else "rappel"
        return f"{moment} · {message}"

    def _discussion(self, surf, teinte, blanc, eclat, cx, maintenant):
        """La fenêtre de discussion : ce que tu dis ou écris, puis la réponse de Jarvis, qui le remplace.
        Un clic dedans, et tu écris ta demande ; Entrée l'envoie."""
        src, s = self.src, self.s
        x0, x1 = 5 * s, self.w - 5 * s
        y0, y1 = 3 * s, self.haut - 2 * s
        k = 9 * s
        contour = [(x0 + k, y0), (x1, y0), (x1, y1 - k), (x1 - k, y1), (x0, y1), (x0, y0 + k)]
        pygame.draw.polygon(surf, self.fond, contour)
        # Un léger dégradé, plus clair en haut, aux couleurs du moment (une ligne sur deux suffit, l'œil lisse le reste)
        haut_fenetre = y1 - y0
        for yy in (() if self._holo_actif() and RELIEF else range(int(y0) + 1, int(y1), 2)):
            p = (yy - y0) / haut_fenetre
            xg = x0 + max(0.0, k - (yy - y0)) + 1
            xd = x1 - max(0.0, (yy - y0) - (haut_fenetre - k)) - 1
            pygame.draw.line(surf, teinte(0.09 * (1 - p) * eclat), (xg, yy), (xd, yy), 2)
        ecrit = self._saisie is not None
        self._relief_panneau(surf, blanc, x0, y0, x1, y1, k, eclat, degrade=False)
        pygame.draw.aalines(surf, teinte((0.6 if ecrit else 0.28) * eclat), True, contour)
        e, ep = 14 * s, max(2, int(2 * s))
        pygame.draw.lines(surf, teinte(1.0), False, [(x1 - e, y0), (x1, y0), (x1, y0 + e)], ep)
        pygame.draw.lines(surf, teinte(1.0), False, [(x0, y1 - e), (x0, y1), (x0 + e, y1)], ep)
        self._reflet(surf, teinte, blanc, contour, time.time(), decalage=1.7)
        self._zone_discussion = pygame.Rect(int(x0), int(y0), int(x1 - x0), int(y1 - y0))
        self._zone_discord = None
        self._zone_soutien = None                  # 2.14 : la pastille « Soutenir Jarvis » (seulement quand elle est vue)

        largeur = x1 - x0 - 22 * s
        curseur = int(maintenant * 2.5) % 2 == 0
        nb = LIGNES_DISCUSSION
        scintille = False          # vrai seulement quand la phrase de la chaîne YouTube est affichée
        # Après un clic pour écrire, la zone montre le curseur tout de suite : sans cela, une réponse restée à l'écran
        # (ou « Aucun micro détecté ») donnait l'impression que la fenêtre ne réagissait plus. La demande envoyée,
        # puis la réponse, remplacent ensuite le curseur (leur texte est plus récent que le clic).
        attend_frappe = ecrit and not self._saisie and getattr(self, "_clic_saisie", 0.0) > src.texte_depuis
        if ecrit and (self._saisie or not src.texte_actuel or attend_frappe):
            # On écrit : la demande en cours, avec un curseur qui clignote (les dernières lignes si elle est longue)
            lignes = list(self._mettre_en_lignes(self._saisie, largeur - 8 * s))[-nb:] or [""]
            lignes[-1] += "|" if curseur else " "
            couleur = teinte(0.95, blanc)
        elif src.texte_actuel:
            lignes = self._mettre_en_lignes(src.texte_actuel, largeur)
            if getattr(src, "texte_en_direct", False) and src.etat_actuel == "ecoute":
                # pendant l'écoute : les mots au fil de l'eau, avec un curseur qui clignote
                lignes = list(lignes[-nb:])
                lignes[-1] += " |" if curseur else "  "
                couleur = teinte(0.85, blanc)
            else:
                if len(lignes) > nb:                       # un long texte défile, à la vitesse où on le lit
                    par_ligne = max(1.2, len(src.texte_actuel) / len(lignes) / 14.0)
                    debut = int((maintenant - src.texte_depuis) / par_ligne - 1.5)
                    debut = max(0, min(len(lignes) - nb, debut))
                    lignes = lignes[debut:debut + nb]
                fondu = max(0.0, min(1.0, self._reste_texte / 2))
                # la réponse de Jarvis est plus lumineuse que la demande
                force = 0.95 if getattr(src, "texte_reponse", False) else 0.7
                couleur = teinte(force * fondu, blanc)
        else:
            rappel = self._texte_rappel()
            texte_invite = rappel or self._invite()
            import jarvis_discord
            if not rappel and texte_invite == jarvis_discord.BANDEAU:
                jarvis_discord.dessiner(pygame, self, surf, cx, (y0 + y1) / 2, x1 - x0, y1 - y0)
                return
            if not rappel and texte_invite in _PHRASES_SOUTIEN():
                self._bandeau_soutien(surf, teinte, blanc, x0, y0, x1, y1, cx, maintenant, texte_invite)
                return
            lignes = self._mettre_en_lignes(texte_invite, largeur)[:nb]
            couleur = teinte(0.7, blanc) if rappel else teinte(0.68)
            scintille = (not rappel) and texte_invite == CHAINE_YOUTUBE
        pas = self.police_discussion.get_linesize()
        y = (y0 + y1) / 2 - pas * (len(lignes) - 1) / 2
        haut_texte = y - pas / 2
        plus_large = 0
        for ligne in lignes:
            if scintille:
                # Seulement pour la chaîne YouTube : le texte scintille (de la couleur du moment au blanc lumineux),
                # avec un léger halo de lumière autour des lettres. Niveaux arrondis : peu d'images mises en mémoire.
                onde = 0.5 + 0.5 * math.sin(maintenant * 8.0)
                niveau = round(onde * 8) / 8
                halo = self._texte(self.police_discussion, ligne, teinte(0.18 + 0.50 * niveau))
                zone_halo = halo.get_rect(center=(cx, y))
                ecart = max(2, int(3 * s))
                for dx, dy in ((-ecart, 0), (ecart, 0), (0, -ecart), (0, ecart),
                               (-ecart, -ecart), (ecart, -ecart), (-ecart, ecart), (ecart, ecart)):
                    surf.blit(halo, zone_halo.move(dx, dy))
                couleur = teinte(0.55 + 0.45 * niveau, blanc)
            if self._holo_actif() and not scintille and (src.texte_actuel or ecrit):
                couleur = _melange_ent(couleur, (233,249,255), .67)
            image = self._texte(self.police_discussion, ligne, couleur)
            surf.blit(image, image.get_rect(center=(cx, y)))
            plus_large = max(plus_large, image.get_width())
            y += pas
        # La réponse de Jarvis : un trait de couleur devant le texte, pour la distinguer de ta demande
        if src.texte_actuel and not ecrit and getattr(src, "texte_reponse", False) and plus_large:
            xb = max(x0 + 8 * s, cx - plus_large / 2 - 9 * s)
            pygame.draw.line(surf, teinte(0.95 * max(0.0, min(1.0, self._reste_texte / 2))), (xb, haut_texte + 2 * s),
                             (xb, y - pas / 2 - 2 * s), max(2, int(2.5 * s)))

    def _bandeau_soutien(self, surf, teinte, blanc, x0, y0, x1, y1, cx, maintenant, phrase):
        """2.14 : le message de soutien (à la place de la chaîne YouTube, une fois sur 5) : un vrai cœur rouge, la phrase
        (2 lignes au plus, jamais coupée), et une petite pastille « Soutenir Jarvis » en bas à droite, seule zone qui
        ouvre la page de soutien (un clic ailleurs ouvre la saisie, comme avant). Lumière douce, plus lente que YouTube."""
        import jarvis_soutien
        s = self.s
        police = self.police_discussion
        cle_p = ("pastille", round(s, 3), id(police))
        if getattr(self, "_police_pastille", (None,))[0] != cle_p:
            self._police_pastille = (cle_p, pygame.font.SysFont("segoeui", max(9, int(9.5 * s)), bold=True))
        petite = self._police_pastille[1]
        coeur = max(8, int(13 * s))
        ecart = int(6 * s)
        largeur = (x1 - x0) - 22 * s - coeur - ecart
        lignes = self._mettre_en_lignes(phrase, largeur)
        if len(lignes) > 2:                       # trop long pour la place : une version courte, puis une autre phrase
            essais = [jarvis_soutien.PHRASES_COURTES.get(phrase)] + list(jarvis_soutien.PHRASES_COURTES.values()) + sorted(
                jarvis_soutien.PHRASES_BANDEAU, key=len)
            for autre in essais:
                if autre and len(self._mettre_en_lignes(autre, largeur)) <= 2:
                    lignes = self._mettre_en_lignes(autre, largeur)
                    break
        lignes = lignes[:LIGNES_DISCUSSION]
        onde = 0.5 + 0.5 * math.sin(maintenant * 2.0)
        niveau = round(onde * 6) / 6
        # la pastille, en bas à droite
        libelle = self._texte(petite, jarvis_soutien.LIBELLE_PASTILLE, (255, 255, 255))
        ico = max(6, int(9 * s))
        ph = libelle.get_height() + int(4 * s)
        pw = libelle.get_width() + ico + int(18 * s)
        px1, py1 = int(x1 - pw - 7 * s), int(y1 - ph - 5 * s)
        fond_p = _melange_ent(self.fond, (255, 59, 92), 0.55 + 0.25 * niveau)
        surf.blit(self._pastille_soutien(pw, ph, fond_p), (px1, py1))
        surf.blit(self._coeur_soutien(ico, (255, 255, 255)), (px1 + int(7 * s), py1 + (ph - ico) // 2))
        surf.blit(libelle, (px1 + int(7 * s) + ico + int(4 * s), py1 + (ph - libelle.get_height()) // 2))
        self._zone_soutien = pygame.Rect(px1, py1, pw, ph)
        # la phrase et son cœur, centrés au-dessus de la pastille
        pas = police.get_linesize()
        haut_zone = py1 - y0 - 2 * s
        y = y0 + max(pas / 2, (haut_zone - pas * len(lignes)) / 2 + pas / 2)
        couleur = teinte(0.72 + 0.23 * niveau, blanc)
        images = [self._texte(police, ligne, couleur) for ligne in lignes]
        plus_large = max((im.get_width() for im in images), default=0)
        gauche = cx - (plus_large + coeur + ecart) / 2
        image_coeur = self._coeur_soutien(coeur, (255, 59, 92))
        surf.blit(image_coeur, (int(gauche), int(y - pas / 2 + (pas * len(lignes) - coeur) / 2)))
        for im in images:
            surf.blit(im, im.get_rect(center=(gauche + coeur + ecart + plus_large / 2, y)))
            y += pas

    def _coeur_soutien(self, taille, couleur):
        """Un vrai cœur lissé (courbe du cœur), gardé en mémoire."""
        cache = self.__dict__.setdefault("_coeurs", {})
        cle = (taille, couleur)
        if cle not in cache:
            t = taille * 4
            grand = pygame.Surface((t, t), pygame.SRCALPHA)
            pts = []
            for i in range(120):
                a = 2 * math.pi * i / 120
                x = 16 * math.sin(a) ** 3
                y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
                pts.append((t / 2 + x * t / 34, t / 2 - (y + 2.5) * t / 34))
            pygame.draw.polygon(grand, tuple(couleur) + (255,), pts)
            cache[cle] = pygame.transform.smoothscale(grand, (taille, taille))
        return cache[cle]

    def _pastille_soutien(self, w, h, couleur):
        cache = self.__dict__.setdefault("_pastilles", {})
        cle = (w, h, couleur)
        if cle not in cache:
            if len(cache) > 30:
                cache.clear()
            grand = pygame.Surface((w * 3, h * 3), pygame.SRCALPHA)
            pygame.draw.rect(grand, tuple(couleur) + (255,), (0, 0, w * 3, h * 3), border_radius=h * 3 // 2)
            cache[cle] = pygame.transform.smoothscale(grand, (w, h))
        return cache[cle]

    def _couleurs_jauges(self, nombre):
        """En veille avec les couleurs Vice City : une teinte du dégradé par jauge (sinon None)."""
        palette = getattr(self.src, "COULEURS_VEILLE", None)
        if not palette or self.src.etat_actuel != "veille":
            return None
        couleurs = [_rgb(c) for c in palette]
        decalage = time.time() / max(1.0, getattr(self.src, "CYCLE_VEILLE", 12))
        return [tuple(int(c) for c in _degrade(couleurs, decalage + i * len(couleurs) / nombre))
                for i in range(nombre)]

    def _reflet(self, surf, teinte, blanc, points, t, decalage=0.0, tour_fixe=None):
        """Un reflet de lumière fait tout le tour d'un contour (panneau ou cercle du réacteur), puis une
        courte pause avant le tour suivant. points : les sommets du contour, dans l'ordre."""
        S = self.s
        # Le contour fermé et la distance parcourue jusqu'à chaque sommet : tous les points du reflet sont
        # ensuite placés d'un seul calcul (avant, chaque petit trait reparcourait le contour : 40 % du temps
        # de dessin d'une image)
        pts = np.asarray(points, dtype=float)
        pts = np.vstack((pts, pts[:1]))
        cumul = np.concatenate(([0.0], np.cumsum(np.hypot(np.diff(pts[:, 0]), np.diff(pts[:, 1])))))
        total = float(cumul[-1])
        if total < 1:
            return
        longueur = min(LONGUEUR_REFLET * S, 0.7 * total / max(1, NB_REFLETS))   # jamais deux reflets qui se touchent
        tour = total / (VITESSE_REFLET * S) + PAUSE_REFLET           # secondes pour un tour, pause comprise
        avance = ((t + decalage) % tour) * VITESSE_REFLET * S
        if tour_fixe:
            # Le cercle du réacteur change sans cesse de taille (il respire, grandit, rétrécit) : son reflet
            # tourne donc à vitesse régulière, un tour en « tour_fixe » secondes, quelle que soit sa taille.
            avance = ((t + decalage) % tour_fixe) / tour_fixe * total + total
            longueur = min(longueur, 0.22 * total)
        elif PAUSE_REFLET <= 0:
            avance += total                    # sans pause : la traîne continue sur le tour précédent
        elif avance > total + longueur:
            return

        morceaux = 24
        pas = longueur / morceaux
        epais = max(1, int(1.7 * S))
        # plusieurs reflets, répartis à égale distance sur le contour (deux : l'un à l'opposé de l'autre)
        nombre = NB_REFLETS if PAUSE_REFLET <= 0 else 1
        debuts, fins, forces = [], [], []             # chaque morceau du reflet : d'où à où, et sa force
        for r in range(max(1, nombre)):
            tete = avance + r * total / max(1, nombre)
            for k in range(morceaux):
                d1, d2 = tete - k * pas, tete - (k + 1) * pas
                if d1 <= 0:
                    break
                if d1 > total and PAUSE_REFLET > 0:     # la tête a fini le tour : seule la traîne finit de passer
                    continue
                debuts.append(max(0.0, d2))
                fins.append(d1)
                forces.append(0.95 * (1 - k / morceaux) ** 1.4)
        if not forces:
            return
        # on suit le contour même dans les angles : chaque morceau est fait de plusieurs petits traits
        n = max(1, int(pas / (3 * S)))
        debuts, fins = np.array(debuts)[:, None], np.array(fins)[:, None]
        d = (debuts + (fins - debuts) * np.linspace(0.0, 1.0, n + 1)[None, :]) % total
        xy = np.stack((np.interp(d, cumul, pts[:, 0]), np.interp(d, cumul, pts[:, 1])), axis=2)
        for force, morceau in zip(forces, xy):
            # un morceau à cheval sur la fin du tour : le contour est fermé, ses points se suivent quand même
            pygame.draw.lines(surf, teinte(force, blanc), False, morceau, epais)

    @staticmethod
    def _niveau_scintillement():
        """Le va-et-vient de lumière des alertes (jauges à 90 % et plus, micro coupé) : de 0 à 1, par 9 niveaux
        (peu d'images de texte mises en mémoire)."""
        return round((0.5 + 0.5 * math.sin(time.time() * 6.0)) * 8) / 8

    def _poser_texte(self, surf, police, texte, couleur, halo, **place):
        """Écrit un texte ; avec un halo (une couleur), de la lumière autour des lettres."""
        image = self._texte(police, texte, couleur)
        rect = image.get_rect(**place)
        if halo is not None:
            lueur = self._texte(police, texte, halo)
            e = max(2, int(1.5 * self.s))
            for dx, dy in ((-e, 0), (e, 0), (0, -e), (0, e), (-e, -e), (e, -e), (-e, e), (e, e)):
                surf.blit(lueur, rect.move(dx, dy))
        surf.blit(image, rect)
        return image

    def _etiquette(self, surf, police, nom, valeur, unite, couleur, xc, yc):
        """« CPU [icône] 12% », centré sur (xc, yc). L'icône a la hauteur des lettres.
        CPU, RAM, GPU, TMP à 90 ou plus : l'étiquette scintille doucement (une lueur qui va et vient)."""
        halo = None
        if nom in ("CPU", "RAM", "GPU", "TMP") and valeur >= 90:
            niveau = self._niveau_scintillement()
            halo = _melange_ent(self.fond, couleur, 0.20 + 0.55 * niveau)
            couleur = _melange_ent(couleur, (255, 255, 255), 0.80 * niveau)
        if not ICONES_JAUGES:
            self._poser_texte(surf, police, f"{nom} {valeur:.0f}{unite}", couleur, halo, center=(xc, yc))
            return
        couleur_nom = couleur
        if self._holo_actif():                      # Mode Holo : nom presque blanc, valeur vive et éclaircie
            couleur_nom = (215, 225, 240)
            couleur = _melange_ent(couleur, (255, 255, 255), 0.25)
        gauche = self._texte(police, nom, couleur_nom)
        droite = self._texte(police, f"{valeur:.0f}{unite}", couleur)
        taille = police.get_ascent() * 1.0                  # hauteur des lettres, environ
        ecart = 3 * self.s
        largeur = gauche.get_width() + droite.get_width() + taille + 2 * ecart
        x = xc - largeur / 2
        self._poser_texte(surf, police, nom, couleur_nom, halo, midleft=(x, yc))
        x += gauche.get_width() + ecart
        self._icone(surf, nom, x, yc, taille, couleur)
        x += taille + ecart
        self._poser_texte(surf, police, f"{valeur:.0f}{unite}", couleur, halo, midleft=(x, yc))

    def _icone(self, surf, nom, x, yc, h, couleur):
        """Petites icônes dessinées dans le style du réacteur (les émojis en couleur ne s'affichent pas ici).
        x : bord gauche, yc : milieu, h : taille (carré h × h)."""
        ep = max(1, int(round(h / 9)))
        y = yc - h / 2
        trait = pygame.draw.line
        if nom == "CPU":                                    # une puce : un carré, des pattes, un cœur plein
            m = h * 0.2
            pygame.draw.rect(surf, couleur, (x + m, y + m, h - 2 * m, h - 2 * m), ep)
            pygame.draw.rect(surf, couleur, (x + h * 0.38, y + h * 0.38, h * 0.24, h * 0.24))
            for f in (0.38, 0.62):
                for a, b in (((x + h * f, y), (x + h * f, y + m)), ((x + h * f, y + h - m), (x + h * f, y + h)),
                             ((x, y + h * f), (x + m, y + h * f)), ((x + h - m, y + h * f), (x + h, y + h * f))):
                    trait(surf, couleur, a, b, ep)
        elif nom == "RAM":                                  # une barrette : puces dessus, contacts dessous
            pygame.draw.rect(surf, couleur, (x, y + h * 0.22, h, h * 0.5), ep)
            for f in (0.14, 0.42, 0.70):
                pygame.draw.rect(surf, couleur, (x + h * f, y + h * 0.34, h * 0.16, h * 0.26))
            for f in (0.15, 0.35, 0.55, 0.75, 0.9):
                trait(surf, couleur, (x + h * f, y + h * 0.72), (x + h * f, y + h * 0.9), ep)
        elif nom == "GPU":                                  # une carte graphique et son ventilateur
            pygame.draw.rect(surf, couleur, (x, y + h * 0.18, h, h * 0.6), ep)
            pygame.draw.circle(surf, couleur, (x + h * 0.38, y + h * 0.48), h * 0.17, ep)
            pygame.draw.rect(surf, couleur, (x + h * 0.66, y + h * 0.32, h * 0.2, h * 0.32))
            trait(surf, couleur, (x + h * 0.12, y + h * 0.78), (x + h * 0.12, y + h * 0.95), ep)
        elif nom == "NET":                                  # le Wi-Fi : trois arcs et un point
            cx, cy = x + h / 2, y + h * 0.9
            for r in (0.85, 0.58, 0.31):
                pygame.draw.arc(surf, couleur, (cx - h * r, cy - h * r, 2 * h * r, 2 * h * r),
                                math.radians(45), math.radians(135), ep)
            pygame.draw.circle(surf, couleur, (cx, cy - h * 0.04), max(1.0, h * 0.09))
        elif nom == "TMP":                                  # un thermomètre
            cx = x + h / 2
            cx = x + h * 0.4
            pygame.draw.circle(surf, couleur, (cx, y + h * 0.76), h * 0.22)
            pygame.draw.rect(surf, couleur, (cx - h * 0.12, y + h * 0.02, h * 0.24, h * 0.68), ep,
                             border_radius=int(h * 0.12))
            trait(surf, couleur, (cx, y + h * 0.3), (cx, y + h * 0.7), max(2, ep + 1))
            for f in (0.18, 0.34, 0.5):
                trait(surf, couleur, (cx + h * 0.2, y + h * f), (cx + h * 0.4, y + h * f), max(1, ep - 1))

    @staticmethod
    def _mesures():
        """Les jauges à afficher : (nom, valeur, unité)."""
        m = jarvis_systeme.mesures
        jauges = [("CPU", m["cpu"], "%"), ("RAM", m["ram"], "%")]
        if m.get("gpu") is not None:
            jauges.append(("GPU", m["gpu"], "%"))
        jauges.append(("NET", m.get("reseau", 0.0), "%"))
        if m.get("temp") is not None:
            jauges.append(("TMP", m["temp"], "°"))
        choisies = [j for j in jauges if j[0] in JAUGES]
        return choisies or jauges[:1]

    def _parts_jauge(self, nom, lisse, xa, large, dt):
        """Les morceaux allumés d'une barre : (bord de départ, sens, longueur). Une seule partie, de la gauche vers la droite,
        sauf NET (2.22, demande de TonyNio) : ce qui est envoyé part de la gauche, ce qui est reçu part de la droite."""
        if nom != "NET":
            return [(xa, 1, large * max(0.0, min(1.0, lisse / 100)))]
        parts = []
        for cle, depart, sens in (("reseau_envoye", xa, 1), ("reseau_recu", xa + large, -1)):
            valeur = float(jarvis_systeme.mesures.get(cle) or 0.0)
            doux = self._jauges.get(cle, valeur)
            doux += (valeur - doux) * (1 - math.exp(-dt * 6))
            self._jauges[cle] = doux
            parts.append((depart, sens, large * max(0.0, min(1.0, doux / 100))))
        trop = (parts[0][2] + parts[1][2]) / large if large > 0 else 0
        if trop > 1:                                         # les deux sens à fond : ils se rejoignent, sans se recouvrir
            parts = [(d, s, l / trop) for d, s, l in parts]
        return parts

    def _panneau_compact(self, surf, teinte, blanc, e, t, cx, y0, dt=0.05):
        """Mode discret : un panneau fin sous le réacteur, avec seulement les jauges, toujours lisibles.
        Chaque jauge : son nom et sa valeur, puis une barre lumineuse qui glisse vers la nouvelle valeur."""
        S = self.s
        jauges = self._mesures()
        colonne = (55 if ICONES_JAUGES else 47) * S
        largeur = colonne * len(jauges) + 10 * S
        hauteur = 29 * S
        x0, x1 = cx - largeur / 2, cx + largeur / 2
        y1 = y0 + hauteur
        if y1 > self.h - 1:                                  # ne sort jamais de la fenêtre
            y0, y1 = self.h - 1 - hauteur, self.h - 1
        k = 6 * S
        contour = [(x0 + k, y0), (x1, y0), (x1, y1 - k), (x1 - k, y1), (x0, y1), (x0, y0 + k)]
        pygame.draw.polygon(surf, self.fond, contour)
        self._relief_panneau(surf, blanc, x0, y0, x1, y1, k)
        pygame.draw.aalines(surf, teinte(0.35), True, contour)
        # deux petites équerres lumineuses, comme sur le grand panneau
        q, ep = 8 * S, max(1, int(1.5 * S))
        pygame.draw.lines(surf, teinte(1.0), False, [(x1 - q, y0), (x1, y0), (x1, y0 + q)], ep)
        pygame.draw.lines(surf, teinte(1.0), False, [(x0, y1 - q), (x0, y1), (x0 + q, y1)], ep)
        self._reflet(surf, teinte, blanc, contour, time.time())
        couleurs_veille = self._couleurs_jauges(len(jauges)) if e == "veille" else None
        for i, (nom, valeur, unite) in enumerate(jauges):
            xc = x0 + 5 * S + colonne * (i + 0.5)
            if valeur >= 90:
                vive = (255, 77, 77)
            elif valeur >= 75:
                vive = (255, 165, 58)
            elif couleurs_veille:                            # veille : chaque jauge prend une teinte du dégradé
                vive = couleurs_veille[i]
            else:
                vive = teinte(1.0)
            vive = tuple(int(c) for c in _melange(vive, (255, 255, 255), 0.12))   # un peu plus clair : lisible
            self._etiquette(surf, self.police_compacte, nom, valeur, unite, vive, xc, y0 + 10.5 * S)
            lisse = self._jauges.get(nom, valeur)
            lisse += (valeur - lisse) * (1 - math.exp(-dt * 6))
            self._jauges[nom] = lisse
            # barre : fond sombre, partie remplie lumineuse, et une pointe blanche au bout
            large, epais = colonne * 0.78, max(2, int(3 * S))
            xa, yb = xc - large / 2, y0 + 20.5 * S
            pygame.draw.line(surf, teinte(0.14), (xa, yb), (xa + large, yb), epais)
            for depart, sens, rempli in self._parts_jauge(nom, lisse, xa, large, dt):
                if rempli < 1:
                    continue
                bout = depart + sens * rempli
                sombre = tuple(int(c) for c in _melange(self.fond, vive, 0.55))
                pygame.draw.line(surf, sombre, (depart, yb), (bout, yb), epais)
                pygame.draw.line(surf, vive, (depart + sens * rempli * 0.35, yb), (bout, yb), epais)
                pygame.draw.circle(surf, tuple(int(c) for c in _melange(vive, (255, 255, 255), 0.6)),
                                   (bout, yb), epais * 0.75)
        self._zone_compacte = pygame.Rect(int(x0), int(y0), int(largeur) + 1, int(hauteur) + 1)

    # ---------- Boucle ----------

    def _personne_ne_voit(self):
        """2.24 : le réacteur est-il caché (« cache-toi »), ou entièrement derrière un jeu ou une vidéo en plein écran ?"""
        if not ECONOMIE_INVISIBLE or self._fermeture is not None:
            return False
        try:
            if getattr(self, "_cachee", False):
                return not _ecrans.IsWindowVisible(self.hwnd)
            if (not getattr(self, "_derriere", False) or self.glisse is not None or self._saisie is not None
                    or getattr(self, "_menu_ouvert", None) is not None or getattr(self, "_montre_jusqua", 0) > time.time()):
                return False
            return recouvert(self.hwnd)
        except Exception:
            return False

    def _envoi_inutile(self):
        """Vrai si cette image, déjà calculée, n'a pas besoin de partir. Regardé à chaque image : le retour est immédiat."""
        self._invisible = self._personne_ne_voit()
        if not self._invisible:
            return False
        maintenant = time.monotonic()
        if maintenant - getattr(self, "_dernier_envoi", 0.0) >= ENVOI_INVISIBLE_S:
            self._dernier_envoi = maintenant
            return False
        self._fonds_lisibles = []                 # normalement vidés par _montrer : ne pas les accumuler
        self._compo.halo_surface = None           # au retour, le halo est refait avec la nouvelle image
        return True

    def _images_tenables(self, images, cout):
        """2.22 : si ce PC met en moyenne plus de 17,5 ms à dessiner une image, il ne tiendra jamais 60 images par seconde :
        il y passerait un coeur entier, avec une cadence irrégulière, pendant que Jarvis doit comprendre la demande. On passe
        alors à 30, régulières. Retour à 60 sous 12 ms (l'écart évite les allers-retours). Un PC assez rapide ne change pas."""
        if images <= 30:
            return images
        moyen = self.__dict__.get("_cout_moyen", 0.0)
        self._cout_moyen = moyen = moyen + (min(cout, 0.1) - moyen) * 0.05
        if moyen > 0.0175:
            self._cadence_sobre = True
        elif moyen < 0.012:
            self._cadence_sobre = False
        return 30 if self.__dict__.get("_cadence_sobre") else images

    def lancer(self):
        src = self.src
        from jarvis_leger import ChargeDurable, actif as est_leger, allure_legere
        charge = ChargeDurable("affichage")
        fichier_leger = jarvis_claude.MODE_LEGER_FICHIER
        horloge = pygame.time.Clock()
        while True:
            debut_image = time.perf_counter()
            src.battre()                           # le gardien voit que l'affichage vit toujours
            self._evenements()
            self.image()
            if not self._envoi_inutile():
                self._montrer()
            cout_image = time.perf_counter() - debut_image
            maintenant = time.time()
            if (self._fermeture is not None and self._quitter
                    and maintenant - self._fermeture > DUREE_FERMETURE + 0.1):
                __import__("jarvis_incidents").sortir(self._sortie)
            if maintenant - self._dernier_premier_plan > 1:
                self._dernier_premier_plan = maintenant
                user32.PostMessageW(ctypes.c_void_p(self.hwnd), 0, 0, 0)      # 2.23 : un message vide par seconde, Windows voit que la fenêtre vit
                self._premier_plan()
            actif = (src.etat_actuel in ("ecoute", "traitement", "reponse", "erreur", "arret", "rappel")
                     or maintenant - self._alerte < DUREE_ALERTE
                     or self.glisse is not None or maintenant - src.texte_depuis < 1
                     or self._saisie is not None           # on écrit : les lettres suivent la frappe
                     or getattr(self, "_menu_ouvert", None) is not None   # le menu suit la souris
                     or maintenant - self.t0 < DUREE_NAISSANCE + 0.5 or self._fermeture is not None
                     or 0.02 < self._forme < 0.98)          # pendant qu'il change de taille
            if actif:
                self._dernier_actif = maintenant
                images = (src.IMAGES_MAIN if self.glisse is not None or getattr(self, "_menu_ouvert", None) is not None
                          else src.IMAGES_ACTIF)
            elif maintenant - self._dernier_actif < 30:
                images = src.IMAGES_VEILLE
            else:
                images = src.IMAGES_VEILLE_LONGUE
            # Mode léger (PC lent, décidé par Jarvis) : animation plus sobre, pour laisser la carte graphique
            # intégrée et le processeur à Whisper (vu sur un petit portable : carte graphique à 100 %)
            # (le fichier est regardé toutes les 2 secondes, et relu dès qu'il change : un choix fait dans les
            # réglages change le réacteur presque tout de suite ; relu aussi toutes les 30 s par sécurité)
            leger_relire = False
            if maintenant - getattr(self, "_leger_regarde", 0) > 2:
                self._leger_regarde = maintenant
                try:
                    date_leger = os.path.getmtime(fichier_leger)
                except OSError:
                    date_leger = None
                if date_leger != getattr(self, "_leger_date", None):
                    self._leger_date = date_leger
                    leger_relire = True
            if leger_relire or maintenant - getattr(self, "_leger_vu", 0) > 30:
                self._leger_vu = maintenant
                try:
                    with open(fichier_leger, encoding="utf-8") as f:
                        etat_leger = json.load(f)
                    # « Toujours » : ancien réacteur tout de suite ; « Jamais » : réacteur holographique tout de suite ;
                    # « Automatique » : ce que Jarvis a décidé d'après la puissance du PC
                except FileNotFoundError:
                    etat_leger = {}
                except (OSError, ValueError):
                    etat_leger = None  # Conserver le dernier choix valide pendant un remplacement du fichier.
                if isinstance(etat_leger, dict):
                    self._leger_fichier = allure_legere(etat_leger)
                    self._soulage = est_leger(etat_leger)      # 2.22 : même réacteur, moins d'images
            if (maintenant - self.t0 > DUREE_NAISSANCE + 1 and self._fermeture is None and not _mode_jeu_actif()
                    and not self._invisible):          # 2.24 : une image non envoyée ne dit rien de la vitesse du PC
                # Ne pas compter le sommeil de la boucle, ni exiger 60 i/s au repos.
                # 2.22 : le PC est jugé comme avant (sur 60 images). Sur 30, un PC deux fois trop lent aurait gardé le réacteur lourd.
                budget = 1.0 / (60 if actif else max(images, 1))
                changement = charge.observer(fichier_leger, debut_image, cout_image > 1.35 * budget,
                                              cout_image < 0.8 * budget)
                if changement is not None:
                    self._leger_fichier = changement and charge.durable
                    self._soulage = changement
            # 2.04 : le mode jeu prend la même allure sobre, sans toucher à mode_leger.json
            self._leger = bool(getattr(self, "_leger_fichier", False)) or _mode_jeu_actif()
            if self._leger or getattr(self, "_soulage", False):
                images = min(images, 20 if actif else 10)
            if self._veille_profonde(maintenant) and not actif:
                if self._attendre_profond(debut_image, 1.0 / src.IMAGES_VEILLE_PROFONDE):
                    images = src.IMAGES_ACTIF          # il se passe quelque chose : image suivante tout de suite
            horloge.tick(self._images_tenables(images, cout_image))
