"""
JARVIS - la fenêtre de réglages, aux couleurs de Jarvis.

Ouverture : clic droit sur le réacteur, puis « Réglages… », ou à la voix : « Jarvis, ouvre les réglages ».
Chaque réglage s'applique tout de suite, sans redémarrer (sauf la taille du réacteur, au prochain démarrage),
et il est gardé dans preferences.json (fichier qui reste sur ce PC).

Onglets, rangés par famille : Apparence, Réacteur, Son | Profils (avec le mode enfant), Comptes (agenda, boîte mail, navigateur), Claude,
Alertes | Rapports, Historique | Système (démarrage avec Windows, sauvegarde et restauration, paramètres par défaut), Santé |
Aide, À propos. Un petit réacteur en direct montre l'effet des réglages.

« Paramètres par défaut » remet tous les réglages comme à l'installation, après confirmation. Il ne touche
jamais aux profils, aux mémoires, aux voix enregistrées, aux rappels, aux notes ni aux listes.
"""

import jarvis_tk_sur  # noqa: F401  (images et variables Tk : jamais liberees depuis un autre fil)
import datetime
import json
import math
import os
import re
import sys
import threading
import time
import zipfile

import jarvis_config
import jarvis_donnees

FICHIER = jarvis_config.chemin("preferences.json")
DOSSIER_SAUVEGARDES = os.path.join(os.path.expanduser("~"), "Documents", "Jarvis - sauvegardes")
# Fichiers personnels mis dans une sauvegarde (jamais publiés)
import jarvis_personnels                     # LA liste unique des fichiers personnels
FICHIERS_SAUVEGARDE = jarvis_personnels.SAUVEGARDE
DOSSIERS_SAUVEGARDE = jarvis_personnels.DOSSIERS_SAUVEGARDE

# Jarvis 2 : les couleurs viennent de jarvis_theme (une seule source pour toutes les fenêtres) ; palette violette
# d'origine au départ, remplacée par celle du thème du réacteur à l'ouverture (_poser_theme)
import jarvis_theme  # noqa: E402
NOMS_COULEURS = jarvis_theme.NOMS
TEINTES = jarvis_theme.TEINTES
GRAPHITE = jarvis_theme.GRAPHITE
FOND, PANNEAU, PANNEAU2, BORD, SURVOL, ASCENS, OFF, CREUX, ENCRE, ACCENT, TEXTE, DISCRET = (
    jarvis_theme.DEFAUT[n] for n in NOMS_COULEURS)


_CACHE_IMG = {}


def effacer_enregistrements_voix():
    """15/12/2026 : « Effacer mes enregistrements » efface TOUS les sons de voix gardés sur ce PC : les demandes
    (enregistrements/*.wav et index.txt, ce qui a été compris), la dernière demande (derniere_demande.wav) et les sons
    du réglage du micro de la tablette (tests/sortie/veille). Renvoie le nombre de fichiers qui n'ont pas pu être
    effacés (un son en cours d'écriture : il suffit de réessayer)."""
    import shutil
    restants = 0
    for dossier in (jarvis_config.chemin("enregistrements"), jarvis_config.chemin("tests", "sortie", "veille")):
        shutil.rmtree(dossier, ignore_errors=True)
        if os.path.isdir(dossier):
            for racine_, _, fichiers in os.walk(dossier):
                restants += len(fichiers)
    try:
        os.remove(jarvis_config.chemin("derniere_demande.wav"))
    except FileNotFoundError:
        pass
    except OSError:
        restants += 1
    try:                                       # 2.20 : les extraits audio en attente d'envoi sont effacés aussi
        __import__("jarvis_extraits").effacer()
    except Exception:
        restants += 1
    return restants


def _plier(etiquette, largeur):
    """Règle le retour à la ligne d'un texte, seulement si la valeur change (sinon Tk refait toute la mise en page
    pour rien, à chaque événement « taille changée » : c'est ce qui ralentissait le passage d'une page à l'autre)."""
    try:
        largeur = int(largeur)
        if abs(int(float(etiquette.cget("wraplength") or 0)) - largeur) > 2:
            etiquette.configure(wraplength=largeur)
    except Exception:
        pass

def _image_aa(w, h, fond, dessin, cle=None, ss=3):
    """Une image lissée pour Tk : on dessine en grand avec pygame, puis on réduit (bords nets, sans escaliers)."""
    import pygame
    import tkinter as tk
    if cle is not None and cle in _CACHE_IMG:
        deja = _CACHE_IMG[cle]
        try:                                   # 2.16 : jamais une image d'une fenêtre Tk déjà fermée (pyimageN)
            import jarvis_soutien_ui
            if jarvis_soutien_ui.image_vivante(deja):
                return deja
        except Exception:
            pass
        del _CACHE_IMG[cle]
    w, h = max(1, int(w)), max(1, int(h))
    surface = pygame.Surface((w * ss, h * ss))
    surface.fill(_rgb(fond))
    dessin(surface, ss)
    petit = pygame.transform.smoothscale(surface, (w, h))
    # la réduction décale parfois le fond de 1 ou 2 niveaux : on le recale, sinon un rectangle apparaît
    ref, voulu = petit.get_at((0, 0)), _rgb(fond)
    plus = tuple(max(0, voulu[i] - ref[i]) for i in range(3))
    moins = tuple(max(0, ref[i] - voulu[i]) for i in range(3))
    if any(plus):
        petit.fill(plus, special_flags=pygame.BLEND_RGB_ADD)
    if any(moins):
        petit.fill(moins, special_flags=pygame.BLEND_RGB_SUB)
    image = tk.PhotoImage(data=b"P6 %d %d 255\n" % (w, h) + pygame.image.tobytes(petit, "RGB"))
    if cle is not None:
        if len(_CACHE_IMG) > 300:
            _CACHE_IMG.clear()
        _CACHE_IMG[cle] = image
    return image


def _rect_rond(toile, x1, y1, x2, y2, r, **options):
    """Rectangle aux coins arrondis sur un Canvas."""
    r = max(1, min(r, (x2 - x1) // 2, (y2 - y1) // 2))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y1 + r, x1, y1]
    return toile.create_polygon(pts, smooth=True, **options)


def _nom_theme():
    """Le thème choisi pour le réacteur (lu dans apparence.json, « vice city » par défaut)."""
    return jarvis_theme.nom_theme()


def _couleurs_ui():
    return {n: globals()[n] for n in NOMS_COULEURS}


def _poser_theme(nom):
    """Pose les couleurs de la fenêtre, calculées par jarvis_theme (Jarvis 2 : une seule source pour toutes les fenêtres)."""
    globals().update(jarvis_theme.couleurs(nom))
POLICE = ("Segoe UI", 10)
POLICE_TITRE = ("Segoe UI Semibold", 11)


# ---------- Où se trouvent les réglages ----------

def _module(nom):
    if nom == "reacteur":
        for cle in ("__main__", "jarvis_reacteur"):
            m = sys.modules.get(cle)
            if m is not None and hasattr(m, "COULEURS_VEILLE"):
                return m
        return None
    try:
        return __import__(nom)
    except Exception:
        return None


# Préréglages : un seul choix règle plusieurs valeurs
SENSIBILITE_MICRO = {
    "calme": {"SEUIL_SON_MIN": 0.005, "SEUIL_SON_MAX": 0.008},
    "normale": {"SEUIL_SON_MIN": 0.008, "SEUIL_SON_MAX": 0.012},
    "bruyante": {"SEUIL_SON_MIN": 0.015, "SEUIL_SON_MAX": 0.022},
}
SENSIBILITE_REVEIL = {
    "sensible": {"PAUSE_AVANT_JARVIS": 0.2, "PAUSE_LONGUE_AVANT_JARVIS": 0.6},
    "normale": {"PAUSE_AVANT_JARVIS": 0.3, "PAUSE_LONGUE_AVANT_JARVIS": 0.8},
    "prudente": {"PAUSE_AVANT_JARVIS": 0.5, "PAUSE_LONGUE_AVANT_JARVIS": 1.1},
}
NUIT_AUTO = {"non": None, "22 h à 7 h": (22, 7), "21 h à 7 h": (21, 7), "23 h à 7 h": (23, 7), "22 h à 8 h": (22, 8)}
COINS = ("en bas à droite", "en bas à gauche", "en haut à droite", "en haut à gauche")

# (clé, onglet, libellé, type, module, attribut, options)
#   type : "bool", "nombre" (min, max, pas, unité), "choix" (liste)
REGLAGES = [
    ("cycle", "Apparence", "Vitesse du défilement des couleurs", "nombre", "reacteur", "CYCLE_VEILLE", (4, 30, 1, "s")),
    ("vitesse_reflet", "Apparence", "Vitesse des reflets de la fenêtre", "nombre", "jarvis_affichage", "VITESSE_REFLET", (40, 400, 2, "")),
    ("longueur_reflet", "Apparence", "Longueur des reflets", "nombre", "jarvis_affichage", "LONGUEUR_REFLET", (20, 320, 5, "")),
    ("nb_reflets", "Apparence", "Nombre de reflets", "nombre", "jarvis_affichage", "NB_REFLETS", (1, 4, 1, "")),
    ("tour_reacteur", "Apparence", "Tour du reflet autour du cercle", "nombre", "jarvis_affichage", "TOUR_REFLET_REACTEUR", (2, 20, 0.5, "s")),
    ("reflet_reacteur", "Apparence", "Reflet autour du cercle du réacteur", "bool", "jarvis_affichage", "REFLET_REACTEUR", None),
    ("devant", "Réacteur", "Réacteur toujours au premier plan (sinon il reste sur le Bureau)", "bool", "jarvis_affichage", "TOUJOURS_DEVANT", None),
    ("regard", "Réacteur", "Le cœur suit la souris", "bool", "jarvis_affichage", "REGARD_SOURIS", None),
    ("force_regard", "Réacteur", "Intensité du suivi de la souris", "nombre", "jarvis_affichage", "FORCE_REGARD", (0.05, 0.35, 0.005, "")),
    ("danse", "Réacteur", "Le réacteur danse avec la musique", "bool", "jarvis_affichage", "DANSE_MUSIQUE", None),
    ("force_danse", "Réacteur", "Intensité de la danse", "nombre", "jarvis_affichage", "FORCE_DANSE", (0.05, 0.5, 0.01, "")),
    ("doux_nuit", "Apparence", "Plus doux la nuit", "bool", "jarvis_affichage", "DOUX_LA_NUIT", None),
    ("douceur_nuit", "Apparence", "Luminosité la nuit", "nombre", "jarvis_affichage", "DOUCEUR_NUIT", (0.3, 1.0, 0.02, "")),
    ("discret", "Réacteur", "Mode discret en veille", "bool", "jarvis_affichage", "MODE_DISCRET", None),
    ("delai_discret", "Réacteur", "Se réduit après", "duree", "jarvis_affichage", "DELAI_DISCRET", (5, 300, 5)),
    ("taille_discrete", "Réacteur", "Taille en mode discret", "nombre", "jarvis_affichage", "TAILLE_DISCRETE", (0.25, 0.8, 0.01, "")),
    ("panneau_compact", "Réacteur", "Jauges visibles en mode discret", "bool", "jarvis_affichage", "PANNEAU_COMPACT", None),
    ("icones", "Réacteur", "Icônes des jauges", "bool", "jarvis_affichage", "ICONES_JAUGES", None),
    ("halo", "Réacteur", "Halo lumineux", "bool", "jarvis_affichage", "HALO", None),
    ("astra", "Réacteur", "Utiliser Astra à la place d’Horizon", "bool", "jarvis_affichage", "ASTRA", None),
    ("relief", "Réacteur", "Effet de relief (disque et panneaux)", "bool", "jarvis_affichage", "RELIEF", None),
    ("fetes", "Réacteur", "Animations de minuit et d'anniversaire", "bool", "jarvis_affichage", "FETES", None),
    ("taille", "Réacteur", "Taille du réacteur (au prochain démarrage)", "nombre", "reacteur", "TAILLE", (180, 400, 10, "")),
    ("volume_bip", "Son", "Volume du bip de réveil", "nombre", "jarvis_voix", "VOLUME_BIP", (0.05, 1.0, 0.05, "")),
    ("volume_fin", "Son", "Son de fin d'écoute (part du bip)", "nombre", "jarvis_voix", "VOLUME_FIN_ECOUTE", (0.0, 1.5, 0.05, "")),
    ("delai_suite", "Son", "Enchaîner sans redire « Jarvis » pendant", "nombre", "jarvis_claude", "DELAI_SUITE", (3, 20, 1, "s")),
    ("conversation", "Conversation vocale", "Mode conversation vocale", "bool", "jarvis_conversation", "ACTIF", None),
    ("conv_hesitation", "Conversation vocale", "Conversation : petits mots d'attente (« Alors… »)", "bool", "jarvis_conversation", "HESITATION", None),
    ("conv_casque", "Conversation vocale", "Conversation : j'écoute avec", "choix", "jarvis_conversation", "CASQUE", [("des haut-parleurs", False), ("un casque", True)]),
    ("conv_session", "Conversation vocale", "Conversation : rester à l'écoute pendant", "nombre", "jarvis_conversation", "SESSION", (10, 120, 5, "s")),
    ("conv_sans_nom", "Conversation vocale", "Conversation : répondre même sans « Jarvis »", "bool", "jarvis_conversation", "SANS_NOM", None),
    ("deux_voix", "Profils", "Histoires à deux voix", "bool", "jarvis_enfant", "DEUX_VOIX", None),
    ("variation", "Son", "Voix légèrement variée d'une phrase à l'autre", "bool", "jarvis_voix", "VARIATION_VOIX", None),
    ("francais", "Profils", "Vidéos des enfants : en français seulement", "bool", "jarvis_enfant", "FRANCAIS_SEULEMENT", None),
    ("alertes", "Alertes", "Annoncer les alertes météo", "bool", "jarvis_vigilance", "ACTIVE", None),
    ("niveau_alertes", "Alertes", "À partir de la vigilance", "choix", "jarvis_vigilance", "NIVEAU_MIN", [("jaune", 2), ("orange", 3), ("rouge", 4)]),
    ("alertes_materiel", "Alertes", "Me prévenir à la voix quand le PC est trop sollicité", "bool", "jarvis_alertes", "MATERIEL_AFFICHE", None),
    ("routines_prog", "Alertes", "Lancer mes routines toutes seules (heure, démarrage, retour après un silence)", "bool",
     "jarvis_routines_prog", "ACTIF_AFFICHE", None),
    ("veille", "Alertes", "Surveiller pour moi des sujets d'actualité (5 au plus)", "bool", "jarvis_veille", "ACTIF_AFFICHE", None),
    ("mode_jeu_auto", "Alertes", "Mode jeu automatique : me faire discret quand un jeu est lancé", "bool", "jarvis_mode_jeu", "AUTO", None),
    ("boutons_windows", "Système", "Lire et cliquer les boutons des fenêtres Windows (avec votre accord à chaque clic)", "bool",
     "jarvis_boutons", "ACTIF", None),
    # 2.14 : le soutien volontaire (bandeau au-dessus du réacteur et propositions à la voix)
    ("soutien_suggestions", "Soutenir Jarvis", "Afficher de temps en temps les suggestions de soutien (bandeau et voix)",
     "bool", "jarvis_soutien", "SUGGESTIONS", None),
]
# Réglages gardés PAR PROFIL dans leur propre fichier (jamais dans preferences.json) : clé -> module qui a regler_actif/actif
PAR_PROFIL = {"routines_prog": "jarvis_routines_prog", "veille": "jarvis_veille"}
JAUGES_POSSIBLES = (("CPU", "Processeur"), ("RAM", "Mémoire"), ("GPU", "Carte graphique"), ("NET", "Réseau"), ("TMP", "Température"))

# Une courte phrase grise sous les réglages qui ne s'expliquent pas tout seuls
AIDES = {
    "conversation": "Jarvis dit sa réponse pendant que Claude l'écrit, et vous pouvez lui couper la parole "
                    "en parlant, sans dire « stop » ni « Jarvis ». Éteint, Jarvis fonctionne comme avant.",
    "conv_casque": "Avec des haut-parleurs, Jarvis ne prend jamais sa propre voix pour la vôtre (la coupure est un peu "
                   "moins immédiate). Avec un casque, votre voix seule suffit.",
    "conv_session": "Après chaque réponse, la conversation reste ouverte ce temps-là : vous continuez sans redire « Jarvis ».",
    "conv_sans_nom": "Jarvis répond aussi aux phrases dites sans « Jarvis » (pas quand le PC joue du son). "
                     "À éviter s'il y a du bruit de fond ou de la télé.",
    "cycle": "Plus le nombre est petit, plus les couleurs défilent vite.",
    "discret": "Quand Jarvis est au repos, le réacteur se réduit pour moins gêner sur le Bureau.",
    "delai_discret": "Temps de repos avant que le réacteur se réduise. À droite du curseur : il ne se réduit jamais.",
    "delai_suite": "Après une réponse, Jarvis écoute encore ce temps-là : vous pouvez enchaîner sans redire « Jarvis ». Plus c'est "
                   "long, plus la conversation est naturelle, mais Jarvis risque de prendre pour lui une phrase dite à quelqu'un "
                   "d'autre. Il n'écoute jamais de suite quand le PC joue du son.",
    "volume_fin": "Réglé en part du bip de réveil : tout à gauche, ce son est muet.",
    "routines_prog": "Une routine peut partir à une heure précise, au démarrage de Jarvis ou à votre retour. Jarvis annonce toujours ce "
                     "qu'il lance, même pendant les heures calmes. Propre à chaque profil, jamais en mode enfant ni invité. Éteint tant que vous ne l'avez pas activé. "
                     "Programmez à la voix : « programme la routine du matin à 7 h 30 tous les jours ».",
    "boutons_windows": "« Quels sont les boutons ? » : Jarvis lit ceux de la fenêtre au premier plan. « Clique sur Suivant » : il vous "
                       "demande « oui » avant CHAQUE clic. Jamais Supprimer, Envoyer, Payer ni Installer, même si vous l'acceptez. "
                       "Rien en mode enfant ou invité. Activé par défaut.",
    "veille": "Jarvis regarde de temps en temps les actualités d'Internet sur vos sujets (« surveille les prix des PS5 pour moi ») et vous dit "
              "le nouveau à votre prochaine demande : le titre et le journal, rien d'autre. Propre à chaque profil, jamais en mode enfant "
              "ni invité, jamais pendant les heures calmes. Éteinte tant que vous ne l'avez pas activée.",
    "niveau_alertes": "« jaune » annonce tout, « rouge » seulement les alertes les plus graves.",
    "mode_jeu_auto": "Quand un jeu reste au premier plan une trentaine de secondes, Jarvis passe en mode jeu : il ne dit plus rien "
                     "de lui-même (sauf vos rappels, minuteurs, alarmes et alertes météo), n'écoute que son nom et son réacteur se "
                     "fait sobre. Il reprend une minute après la fermeture du jeu et vous dit alors ce qu'il a gardé. Il ne touche ni "
                     "au jeu ni à Windows. À la voix, à tout moment : « active le mode jeu », « fin du mode jeu ». "
                     "Coupé tant que vous ne l'avez pas activé.",
    "soutien_suggestions": "Une fois de temps en temps, le message au-dessus du réacteur présente le soutien à la place de "
                           "la chaîne YouTube, et Jarvis peut le proposer une seule fois par profil. Jamais pour un enfant. "
                           "Une demande directe (« je veux soutenir Jarvis ») ouvre toujours cette page.",
    "alertes_materiel": "Jarvis vous dit quel programme ralentit le PC (processeur à fond depuis 5 minutes, mémoire presque pleine). "
                        "Au plus deux fois par jour, jamais la nuit. Coupé tant que vous ne l'avez pas activé.",
}
# Comment afficher la valeur d'un curseur : "pour_cent" (0,72 -> 72 %), "plage" (sa place entre le mini et le maxi), "px"
FORMATS = {
    "vitesse_reflet": "plage", "longueur_reflet": "plage", "force_regard": "plage", "force_danse": "plage",
    "douceur_nuit": "pour_cent", "taille_discrete": "pour_cent", "volume_bip": "pour_cent", "volume_fin": "pour_cent",
    "taille": "px",
}

DEFAUTS = {}
_charge = False


def _lire():
    d = jarvis_donnees.lire_json(FICHIER, signaler=False)
    return d if isinstance(d, dict) else {}


def _ecrire(donnees):
    jarvis_donnees.ecrire_json_ou_erreur(FICHIER, donnees)


def valeur(cle):
    for c, _, _, _, mod, attr, _ in REGLAGES:
        if c == cle:
            m = _module(mod)
            return getattr(m, attr, None) if m else None
    return None


def _appliquer(cle, val):
    """Applique un réglage tout de suite (sans l'enregistrer)."""
    if cle in PAR_PROFIL:                               # 1.85 : l'état est gardé par profil (routines_prog.json, veille.json)
        m = _module(PAR_PROFIL[cle])
        if m is not None:
            m.regler_actif(bool(val))
        return
    if cle == "alertes_materiel":                       # 1.85 : l'état est gardé par jarvis_alertes (coupé par défaut)
        m = _module("jarvis_alertes")
        if m is not None:
            m.regler(actif_=bool(val), genre="materiel")
            m.MATERIEL_AFFICHE = bool(val)
        return
    for c, _, _, genre, mod, attr, options in REGLAGES:
        if c == cle:
            m = _module(mod)
            if m is None:
                return
            if genre == "nombre":
                val = type(getattr(m, attr, val))(val) if isinstance(getattr(m, attr, None), int) and float(val).is_integer() else float(val)
            setattr(m, attr, val)
            return
    if cle == "micro" and val in SENSIBILITE_MICRO:
        m = _module("jarvis_claude")
        for attr, v in SENSIBILITE_MICRO[val].items():
            setattr(m, attr, v)
    elif cle == "reveil" and val in SENSIBILITE_REVEIL:
        m = _module("jarvis_claude")
        for attr, v in SENSIBILITE_REVEIL[val].items():
            setattr(m, attr, v)
    elif cle == "micro_coupe":
        m = _module("jarvis_claude")
        if m is not None:
            if hasattr(m, "appliquer_micro"):
                m.appliquer_micro(val)
            else:
                m.micro_coupe = bool(val)
            if val:
                print("(Micro coupé : réglage retrouvé au démarrage.)")
    elif cle == "micro_total":                          # 2.20 : coupure entière (micro de Windows fermé)
        m = _module("jarvis_claude")
        if m is not None:
            m.micro_total = bool(val)
    elif cle == "nuit_auto" and val in NUIT_AUTO:
        jarvis_config.HEURES_NUIT = NUIT_AUTO[val]
    elif cle == "jauges":
        m = _module("jarvis_affichage")
        if m and isinstance(val, (list, tuple)) and val:
            m.JAUGES = tuple(val)


def regler(cle, val, annulable=False):
    """Applique et enregistre un réglage. annulable=True : quand c'est Jarvis qui change le réglage (à la voix),
    « annule ta dernière action » le remet comme avant (1.85)."""
    avant = choix_actuel(cle) if annulable else None
    _appliquer(cle, val)
    if annulable and avant is not None and avant != val:
        try:
            import jarvis_permissions
            jarvis_permissions.enregistrer_annulation(f"le réglage « {cle} » est revenu comme avant",
                                                      lambda: regler(cle, avant))
        except Exception as erreur:
            print("Retour en arrière (réglage) :", erreur)
    if cle == "nuit_auto" and _profil_secondaire():
        _ecrire_nuit_profil(val)
        return
    if cle in PAR_PROFIL:                         # gardé par profil dans son propre fichier, jamais dans le fichier commun
        return
    donnees = _lire()
    donnees[cle] = val
    _ecrire(donnees)


def _profil_secondaire():
    """Identifiant du profil en cours s'il n'est pas le principal, sinon None."""
    try:
        import jarvis_profils
        return jarvis_profils.actif()
    except Exception:
        return None


def _ecrire_nuit_profil(val):
    """Heures calmes d'un profil secondaire : rangees dans son entree de profils.json (jamais publie)."""
    import jarvis_profils
    profils = jarvis_profils._lire()
    ident = jarvis_profils.actif()
    if ident in profils:
        profils[ident]["nuit_auto"] = val
        jarvis_profils._ecrire(profils)


def appliquer_nuit_profil():
    """Au changement de profil : applique les heures calmes de CE profil (desactivees tant qu'il n'a rien choisi)."""
    ident = _profil_secondaire()
    if ident is None:
        val = _lire().get("nuit_auto", DEFAUTS.get("nuit_auto", "non"))
    else:
        import jarvis_profils
        val = jarvis_profils._lire().get(ident, {}).get("nuit_auto", "non")
    jarvis_config.HEURES_NUIT = NUIT_AUTO.get(val)


def charger():
    """Au démarrage : retient les valeurs d'origine (pour « par défaut »), puis applique preferences.json."""
    global _charge
    if not _charge:
        for c, _, _, _, mod, attr, _ in REGLAGES:
            m = _module(mod)
            if m is not None and hasattr(m, attr):
                DEFAUTS[c] = getattr(m, attr)
        DEFAUTS.update(micro="normale", reveil="normale", nuit_auto="non", micro_coupe=False, micro_total=False)
        m = _module("jarvis_affichage")
        if m is not None:
            DEFAUTS["jauges"] = list(m.JAUGES)
        _charge = True
    for cle, val in _lire().items():
        if cle == "mode_avance" or cle in PAR_PROFIL:   # (routines_prog, veille : par profil, pas ici)
            continue
        try:
            _appliquer(cle, val)
        except Exception as erreur:
            print("Réglage ignoré :", cle, erreur)
    for nom_module in PAR_PROFIL.values():        # le réglage montré est celui du profil en cours
        try:
            _module(nom_module).actualiser_affichage()
        except Exception:
            pass


def par_defaut():
    """Remet tous les réglages comme à l'origine. Ne touche ni aux profils, ni aux mémoires, ni aux voix."""
    for cle, val in DEFAUTS.items():
        try:
            _appliquer(cle, val)
        except Exception:
            pass
    for fichier in (FICHIER, jarvis_config.chemin("apparence.json")):
        try:
            os.remove(fichier)
        except OSError:
            pass
    try:
        import jarvis_extras
        jarvis_extras.appliquer_couleur("vice city")
        import jarvis_voix
        jarvis_voix.regler_voix("henri", jarvis_voix.VITESSE_NORMALE)
    except Exception as erreur:
        print("Par défaut :", erreur)
    demarrage_windows(True)


def choix_actuel(cle):
    if cle == "nuit_auto" and _profil_secondaire():
        import jarvis_profils
        return jarvis_profils._lire().get(_profil_secondaire(), {}).get("nuit_auto", "non")
    if cle in PAR_PROFIL:
        try:
            return bool(_module(PAR_PROFIL[cle]).actif())
        except Exception:
            return False
    val = _lire().get(cle)
    return val if val is not None else DEFAUTS.get(cle)


# ---------- Démarrage avec Windows ----------

def _raccourci_demarrage():
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup", "Jarvis.lnk")


def _raccourci_range():
    return jarvis_config.chemin("Jarvis-demarrage-desactive.lnk")


def demarrage_actif():
    return os.path.exists(_raccourci_demarrage())


def demarrage_windows(actif):
    """Active ou non le lancement avec Windows : le raccourci est rangé dans le dossier de Jarvis, jamais effacé."""
    import shutil
    lien, range_ = _raccourci_demarrage(), _raccourci_range()
    try:
        if actif and not os.path.exists(lien):
            source = range_ if os.path.exists(range_) else jarvis_config.chemin("Jarvis.lnk")
            if os.path.exists(source):
                (shutil.move if source == range_ else shutil.copy)(source, lien)
        elif not actif and os.path.exists(lien):
            shutil.move(lien, range_)
    except OSError as erreur:
        print("Démarrage avec Windows :", erreur)
    return demarrage_actif()


# ---------- Sauvegarde ----------

def sauvegarder():
    os.makedirs(DOSSIER_SAUVEGARDES, exist_ok=True)
    chemin = os.path.join(DOSSIER_SAUVEGARDES, "Jarvis-sauvegarde-" + time.strftime("%Y-%m-%d_%Hh%M") + ".zip")
    debut, numero = chemin[:-4], 2
    while os.path.exists(chemin):                     # 2.23 (n° 127) : jamais par-dessus une sauvegarde de la même minute
        chemin, numero = f"{debut}-{numero}.zip", numero + 1
    with zipfile.ZipFile(chemin, "x", zipfile.ZIP_DEFLATED) as z:
        for nom in FICHIERS_SAUVEGARDE:
            if os.path.isfile(jarvis_config.chemin(nom)):
                z.write(jarvis_config.chemin(nom), nom)
        for dossier in DOSSIERS_SAUVEGARDE:
            racine = jarvis_config.chemin(dossier)
            for base, _, fichiers in os.walk(racine):
                for f in fichiers:
                    complet = os.path.join(base, f)
                    z.write(complet, os.path.relpath(complet, os.path.dirname(racine)))
    return chemin


def restaurer(chemin):
    """Remet les fichiers d'une sauvegarde (seulement des fichiers personnels connus, jamais de programme)."""
    import zlib
    autorises = set(FICHIERS_SAUVEGARDE)
    contenus = {}
    try:                                               # 2.23 (n° 128) : tout est lu et vérifié avant de toucher à un seul fichier
        with zipfile.ZipFile(chemin) as z:
            for nom in z.namelist():
                propre = nom.replace("\\", "/")
                if ".." in propre or propre.startswith("/") or propre.endswith("/"):
                    continue
                if propre in autorises or (propre.split("/")[0] in DOSSIERS_SAUVEGARDE and not propre.endswith(".py")):
                    donnees = z.read(nom)              # vérifie aussi que le fichier n'est pas abîmé
                    if propre.endswith(".json") and donnees.strip():
                        json.loads(donnees.decode("utf-8-sig"))
                    contenus[propre] = donnees
    except (zipfile.BadZipFile, ValueError, EOFError, zlib.error, NotImplementedError, RuntimeError) as erreur:
        raise ValueError("cette sauvegarde est abîmée. Rien n'a été changé.") from erreur
    if not contenus:
        raise ValueError("ce fichier n'est pas une sauvegarde de Jarvis. Rien n'a été changé.")
    avant, faits = {}, []
    try:
        for propre, donnees in contenus.items():
            cible = jarvis_config.chemin(*propre.split("/"))
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            if os.path.isfile(cible):
                with open(cible, "rb") as f:
                    avant[cible] = f.read()
            faits.append(cible)
            with open(cible, "wb") as sortie:
                sortie.write(donnees)
    except OSError:
        for cible in faits:                            # un fichier n'a pas pu être écrit : tout redevient comme avant
            try:
                if cible in avant:
                    with open(cible, "wb") as f:
                        f.write(avant[cible])
                elif os.path.exists(cible):
                    os.remove(cible)
            except OSError as erreur:
                print("Restauration (retour) :", type(erreur).__name__)
        raise
    return len(contenus)


# ---------- Aide ----------

AIDE = [
    ("À découvrir", "« appelle-toi Max »", "Un autre nom pour me réveiller, en plus de « Jarvis ». Jarvis apprend comment "
     "vous le dites, puis le teste. Aussi dans Réglages, rubrique Voix et son, partie Mot d'appel."),
    ("À découvrir", "« quel est le prix de la PS5 ? », « compare la PS5 et la Xbox Series X »",
     "Une fourchette de prix et les différences, avec les sources. Le tableau s'affiche et reste dans le dossier des rapports."),
    ("À découvrir", "« les actualités sur la PS5 »", "Les dernières nouvelles d'un sujet, avec leur date."),
    ("À découvrir", "« surveille les prix de la PS5 pour moi »",
     "Jarvis regarde de temps en temps et vous dit ce qui est nouveau (à allumer d'abord dans les Réglages)."),
    ("À découvrir", "« programme la routine du matin à 7 h 30 tous les jours »",
     "Une routine part toute seule à l'heure dite (à allumer d'abord dans les Réglages)."),
    ("À découvrir", "« quels sont les boutons ? », « clique sur Suivant »",
     "Jarvis lit les boutons de la fenêtre devant toi et clique après ton « oui »."),
    ("À découvrir", "« note dans mes notes : … »", "Dans Obsidian, si les notes sont reliées (rubrique Accueil, page Mémoire)."),
    ("À découvrir", "Raccourcis du clavier : Ctrl + Alt + J", "Écrire à Jarvis depuis n'importe quelle fenêtre. Dans les Réglages, la "
     "touche / va à la recherche."),
    ("À découvrir", "« change de micro », « état de la batterie », « tutoie-moi », « arrête de m'appeler Monsieur »", ""),
    ("À découvrir", "« active le mode léger », « désactive le mode léger »",
     "Le mode léger garde l'ancien réacteur et répond plus vite aux commandes simples sur les PC peu puissants."),
    ("Bases", "« Jarvis », puis votre demande", "Un bip : Jarvis écoute. Un son léger : il a entendu."),
    ("Bases", "« Jarvis, stop » / « tais-toi »", "Il se tait. Dire « Jarvis » pendant qu'il parle lui coupe la parole."),
    ("Bases", "« Jarvis, répète »", "Redit la dernière réponse."),
    ("Bases", "« nouvelle conversation »", "Repart de zéro."),
    ("Bases", "Ctrl + Alt + J", "Ouvre la fenêtre pour écrire à Jarvis, depuis n'importe quelle fenêtre."),
    ("Bases", "« règle ton micro »", "Jarvis mesure le bruit de la pièce et choisit sa sensibilité tout seul."),
    ("Bases", "« qu'est-ce que tu sais faire ? »", "Le résumé des commandes."),
    ("Bases", "« quand tu entends mes mots, c'est mets-moi »", "Jarvis retient la correction pour la suite. « oublie la correction mes mots »."),
    ("Bases", "« oui » / « non » après « Tu voulais dire… ? »",
     "Quand une phrase ressemble de très près à une commande connue, Jarvis la propose au lieu de se tromper."),
    ("Bases", "« premiers pas »", "Rouvre la fenêtre de bienvenue : comment me parler et quoi essayer."),
    ("Bases", "« fais un diagnostic »", "Vérifie le micro, le son, Whisper, Claude et la connexion (Réglages, rubrique Mon PC, partie Santé)."),
    ("Bases", "« envoie ton rapport »", "Envoie tout de suite le rapport, si les rapports sont allumés (Réglages, rubrique Vie privée)."),
    ("Bases", "« envoie un message à ton créateur »",
     "Jarvis répond « Oui, je t'écoute » : votre phrase suivante part au créateur de Jarvis. Sa réponse arrive dans Réglages, "
     "rubrique Aide (où vous pouvez aussi lui écrire), et Jarvis vous la lit. « non, laisse tomber » annule."),
    ("Bases", "« réessaie les assistants »", "Remet en service les assistants mis en pause après une limite, ou dit pourquoi ils ne répondent pas."),
    ("Bases", "Suivre les nouveautés de Jarvis",
     "Sur la page GitHub du projet, cliquez sur « Watch », puis « Custom », puis cochez « Releases » : GitHub vous prévient à chaque nouvelle "
     "version. Vous pouvez aussi suivre le flux https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/releases.atom dans un lecteur RSS."),
    ("Windows", "« fais les mises à jour de Windows »", "Ouvre Windows Update (la mise à jour de Jarvis, c'est « mets-toi à jour »)."),
    ("Windows", "« ouvre le menu Démarrer », « prends une photo »", "Le menu Démarrer ; l'application Caméra de Windows."),
    ("Windows", "« ouvre le fichier lettre de motivation », « ouvre le PDF facture »",
     "Cherche dans le Bureau, les Documents, les Téléchargements et OneDrive, et ouvre le plus récent."),
    ("Heure et météo", "« quelle heure est-il ? », « quel jour sommes-nous ? »", ""),
    ("Heure et météo", "« quelle heure est-il à Tokyo ? »", "L'heure dans une autre ville."),
    ("Heure et météo", "« quel temps fait-il demain ? »", "La météo de votre ville (« ma ville est … » pour la changer)."),
    ("Heure et météo", "« y a-t-il une alerte météo ? »", "La vigilance de Météo-France pour votre département."),
    ("Rappels", "« minuteur pâtes 10 minutes »", "« combien de temps pour les pâtes ? », « annule le minuteur du four »."),
    ("Rappels", "« rappelle-moi à 18 h d'appeler le garage »", "« quels sont mes rappels ? », « annule mes rappels »."),
    ("Rappels", "« réveille-moi demain à 7 h »", ""),
    ("Rappels", "« lance un chrono », « arrête le chrono »", ""),
    ("Famille", "« crée un profil pour Marie », « Jarvis, c'est Marie »", "Chaque profil a sa mémoire et ses notes."),
    ("Famille", "« apprends ma voix », « oublie ma voix »", "Jarvis reconnaît qui parle et change de profil tout seul."),
    ("Famille", "« Léo a piscine mercredi à 14 h »", "Calendrier : rappel la veille et une heure avant. « qu'est-ce qu'on a demain ? »"),
    ("Famille", "« dis à Marie que je rentre tard »", "Le message est dit dès que Marie parle à Jarvis."),
    ("Famille", "« on fait un quiz en famille »", "Chacun son tour, les points de chacun. « on arrête le quiz »."),
    ("Famille", "« qu'est-ce qu'on a fait aujourd'hui ? »", "Le résumé de la journée."),
    ("Famille", "« ma musique du matin, c'est … »", "« Jarvis, bonjour » la lance ensuite."),
    ("Enfants", "« active le mode enfant »", "YouTube Kids, recherches filtrées, quiz, devinettes, histoires."),
    ("Enfants", "« mets une vidéo de dinosaures »", "Cherche sur YouTube Kids et lance la première vidéo en français."),
    ("Enfants", "« raconte-moi une histoire », « raconte la suite »", "Histoires lues à deux voix."),
    ("Enfants", "« on fait les devoirs », « on arrête les devoirs »", "Au niveau de sa classe (« Léo est en CE1 »)."),
    ("Enfants", "« donne-moi mon défi », « combien j'ai d'étoiles ? »", "Une étoile par défi réussi, bilan le dimanche."),
    ("Enfants", "« c'est l'heure du dodo »", "Histoire calme, puis Jarvis s'endort jusqu'au matin."),
    ("Musique et vidéo", "« mets Get Lucky de Daft Punk », « mets de la musique »", ""),
    ("Musique et vidéo", "« pause », « suivant », « monte le son », « baisse le son du navigateur »", ""),
    ("Musique et vidéo", "« qu'est-ce qui joue ? », « c'est quoi cette musique ? »",
     "Spotify, Deezer, YouTube, VLC… : le titre que l'application donne à Windows."),
    ("Musique et vidéo", "« avance de 30 secondes », « recule de 10 secondes »", ""),
    ("Musique et vidéo", "« résume cette vidéo »", "Sur YouTube, avec la transcription de la vidéo."),
    ("Navigateur", "« cherche des recettes de crêpes sur YouTube »", "Aussi Google, Amazon, Wikipédia, Leboncoin..."),
    ("Navigateur", "« clique sur Connexion », « la deuxième vidéo »", "« fais défiler », « reviens en arrière »."),
    ("Navigateur", "« lis-moi cette page », « résume cette page »", ""),
    ("Navigateur", "« où j'en étais ? »", "Rouvre vos onglets (Chrome, Edge, Firefox, Brave...)."),
    ("PC", "« ouvre le navigateur », « ouvre Chrome », « ferme Firefox », « ferme tout »",
     "Le navigateur est celui choisi dans Windows. « ferme tout » demande confirmation."),
    ("PC", "« mets Chrome à gauche », « affiche le bureau »", ""),
    ("PC", "« fais une capture d'écran », « qu'est-ce qu'il y a à l'écran ? »", ""),
    ("PC", "« ouvre le dernier téléchargement »", ""),
    ("PC", "« cherche le fichier facture »", ""),
    ("PC", "« état du PC », « pourquoi ça rame ? »", ""),
    ("PC", "« plus fort », « moins fort », « mets le son à fond »", ""),
    ("PC", "« zoom avant », « zoom arrière », « zoom normal »", "Dans le navigateur et la plupart des applications."),
    ("PC", "« active le Wi-Fi », « coupe le Wi-Fi », « le Wi-Fi est activé ? »", "Le Wi-Fi de ce PC."),
    ("PC", "« passe en performances élevées », « quel est le mode d'alimentation ? »", "Le mode d'alimentation de Windows."),
    ("PC", "« duplique l'écran », « étends l'écran », « éteins les écrans »", "Avec deux écrans branchés."),
    ("PC", "« ouvre les réglages d'affichage », « ouvre les paramètres du Bluetooth »",
     "La bonne page des paramètres de Windows : affichage, son, Wi-Fi, Bluetooth, alimentation."),
    ("PC", "« ouvre les options de connexion », « ouvre les applications installées »",
     "Pages sensibles : seulement après « oui », jamais pour un enfant ou un invité. Jarvis ne touche jamais à "
     "l'antivirus, au registre ni à vos fichiers."),
    ("PC", "« vide la corbeille »", "Jarvis dit ce qu'elle contient, puis la vide seulement après « oui »."),
    ("PC", "« ouvre le panneau de configuration », « va sur Ameli », « ouvre Leboncoin »",
     "Sites courants : Amazon, Gmail, CAF, Ameli, impôts, La Poste, Doctolib…"),
    ("PC", "« ne me préviens plus pour le disque », « préviens-moi pour le disque »",
     "Jarvis prévient une fois quand le disque est presque plein."),
    ("PC", "« installe une IA gratuite sur mon PC »",
     "Jarvis vérifie d'abord si le PC le permet, puis guide l'installation pas à pas. Rien ne sort du PC."),
    ("PC", "« déconnecte-toi de Claude », « change de compte Claude »", "Ouvre les Réglages, onglet Assistants."),
    ("PC", "« éteins l'ordinateur », « mets l'ordinateur en veille »", "Toujours avec confirmation."),
    ("Textes", "« dicte : je serai là dans dix minutes »", "Tape le texte dans la fenêtre active."),
    ("Textes", "« lis ça », « lis ce que j'ai copié », « traduis le texte copié en anglais »", ""),
    ("Textes", "« note que… », « lis mes notes »", ""),
    ("Textes", "« ajoute du pain à la liste », « lis-moi la liste »", ""),
    ("Cuisine", "« donne-moi la recette des crêpes étape par étape »", "Puis « étape suivante », « répète l'étape »."),
    ("Mémoire", "« retiens que… », « qu'est-ce que tu as retenu ? », « oublie que… »", ""),
    ("Mémoire", "« qu'est-ce que tu as retenu sur ma voiture ? », « rappelle-moi ce qu'on avait décidé pour la terrasse »",
     "Jarvis cherche dans ce qu'il a retenu. Tout se voit et se corrige dans Réglages, rubrique Accueil, page Mémoire."),
    ("Modes", "« active le mode nuit »", "Réponses écrites, sans voix ni bip (les rappels sonnent)."),
    ("Modes", "« active le mode cinéma », « active le mode invité »", ""),
    ("Modes", "« mets le réacteur en bleu »", "Thèmes : Vice City, Iron Man, Océan, Forêt, Aurore, Galaxie, bleu, vert, rouge, violet, orange."),
    ("Voix", "« prends une voix de femme », « parle plus vite »", ""),
    ("Agenda", "« relie mon agenda »", "Google Agenda, Outlook, iCloud ou un autre : une fenêtre vous guide."),
    ("Agenda", "« qu'est-ce que j'ai demain ? », « c'est quand le dentiste ? »", "Rappel la veille à 19 h."),
    ("Mails", "« relie mes mails »", "Gmail, Orange, Free, La Poste, Yahoo, iCloud ou une autre : une fenêtre vous guide."),
    ("Mails", "« est-ce que j'ai des nouveaux mails ? », « lis-moi mes mails »", "Chaque profil a sa boîte mail."),
    ("Mails", "« envoie un mail à Marie pour lui dire que… », « envoie-moi un mail pour me rappeler de… »",
     "Lu et affiché, puis envoyé seulement après « oui ». Destinataire : quelqu'un à qui vous avez déjà écrit "
     "(ou un contact iCloud)."),
    ("Maison", "« allume la télé », « mets France 2 », « monte le son de la télé », « lance Netflix sur la télé »",
     "Par le Freebox Player POP. Une fois au début : « associe la télé »."),
    ("Maison", "« allume l'Apple TV », « mets l'Apple TV en pause », « qu'est-ce qui passe sur l'Apple TV ? », "
     "« lance Netflix sur l'Apple TV »", "Une fois au début : « associe l'Apple TV »."),
    ("Maison", "« mets France 2 sur la télé de la chambre », « éteins la télé du salon »",
     "Plusieurs télés : décrites dans le fichier tele/teles.json, puis « associe la télé de la chambre »."),
    ("Maison", "« est-ce que la PS5 est allumée ? », « allume la PS5 », « mets la PS5 en veille »",
     "Une fois au début : « relie la PS5 » (compte PlayStation, puis code affiché par la console)."),
    ("Maison", "« il reste combien d'encre ? », « l'imprimante est allumée ? »", "Lecture seule, rien n'est imprimé."),
    ("Jarvis", "« crée une routine mode travail », « lance la routine mode travail » (ou juste « mode travail »), "
     "« quelles sont mes routines ? », « supprime la routine mode travail »",
     "Une routine, c'est une liste de demandes que Jarvis sait déjà faire : tu les dictes, il les relit, et elle n'est gardée "
     "qu'après ton « oui ». Rien qui éteint, supprime ou envoie. Chaque profil a les siennes."),
    ("Jarvis", "« qu'est-ce que j'ai manqué ? », « mes notifications », « efface les notifications »",
     "Lit les nouveautés de Jarvis pas encore lues, trois à la fois. Elles restent dans l'onglet Notifications."),
    ("Jarvis", "« est-ce que j'ai un rappel pour le garage ? », « mes rappels de demain », « mes rappels de la semaine prochaine », « ma dernière mission »",
     "Jarvis cherche dans vos rappels (par mot ou par jour) et dans votre dernière mission, sur votre PC, sans passer par Claude."),
    ("Jarvis", "Écrire au lieu de parler : cliquez dans la fenêtre au-dessus du réacteur, écrivez, puis Entrée",
     "Jarvis répond au même endroit, et à voix haute (sauf en mode nuit). Échap annule, Ctrl+V colle."),
    ("Jarvis", "« active la tablette », « montre le QR code de la tablette », « désactive la tablette »",
     "Jarvis sur une tablette de la maison : on vise le QR code, puis on ajoute la page à l'écran d'accueil. "
     "Il y parle comme en mode enfant et n'y fait aucune action sur le PC."),
    ("Jarvis", "« ouvre les réglages »", "Cette fenêtre."),
    ("Jarvis", "« cherche les mises à jour », « mets-toi à jour », « quelle est ta version ? »", ""),
    ("Jarvis", "« redémarre-toi »", ""),
    ("Jarvis", "Désinstaller Jarvis : Réglages, rubrique Aide, « À propos », bouton « Désinstaller Jarvis »",
     "Retirez tout ce qui a été installé pour lui, après une dernière confirmation. Vous pouvez garder vos fichiers personnels."),
]


# ---------- Historique ----------

_ATTENTES = set()


def _phrases_d_attente():
    """Les phrases d'attente de Jarvis (« Une petite seconde. », « Ça prend un peu plus de temps que d'habitude. »...),
    lues dans jarvis_claude.py sans le charger : elles ne sont pas la réponse et ne vont pas dans l'historique."""
    if not _ATTENTES:
        try:
            import ast
            with open(jarvis_config.chemin("jarvis_claude.py"), encoding="utf-8") as f:
                arbre = ast.parse(f.read())
            for n in arbre.body:
                if isinstance(n, ast.Assign) and any(getattr(c, "id", "") in ("PATIENCE", "PATIENCE_SUITE",
                                                                                "PATIENCE_PAR_SUJET") for c in n.targets):
                    for s in ast.walk(n.value):
                        if isinstance(s, ast.Constant) and isinstance(s.value, str) and not s.value.startswith("\\b"):
                            _ATTENTES.add(s.value)
        except Exception:
            pass
        _ATTENTES.update(("Je m'en occupe.", "C'est parti.", "Je regarde ça.", "Une petite seconde.", "Laisse-moi voir.",
                          "Ça prend un peu plus de temps que d'habitude.", "Je suis toujours dessus, merci de patienter.",
                          "Encore un petit instant, j'y suis presque."))
    return _ATTENTES


def historique(nombre=60):
    """[(demande, réponse)] : les dernières demandes, d'après le journal de Jarvis (les phrases d'attente sont sautées)."""
    import jarvis_permissions as permissions
    session = permissions.session_historique()
    if not session or nombre <= 0:
        return []
    from collections import deque
    try:
        with open(jarvis_config.chemin("jarvis.log"), encoding="utf-8", errors="replace") as f:
            lignes = deque((l.lstrip("\u2063") for l in f), maxlen=4000)      # (2.23 : la marque des lignes jamais jointes à un rapport)
    except OSError:
        return []
    attentes = _phrases_d_attente()
    resultat = []
    numero = demande = reponse = None
    for ligne in lignes:
        ligne = ligne.rstrip("\n")
        if ligne.startswith("[historique-début] "):
            numero = ligne.split(" ", 1)[1]
            demande = reponse = None
        elif ligne.startswith("[historique-fin] "):
            if (numero and demande and reponse and ligne.split(" ", 1)[1]
                    == permissions.repere_echange(session, numero)):
                resultat.append((demande, reponse))
            numero = demande = reponse = None
        elif numero and ligne.startswith("Demande :"):
            if demande is not None:
                numero = None
                continue
            texte = ligne[len("Demande :"):].strip()
            m = re.match(r"«\s*(.*?)\s*»", texte)
            demande = m.group(1) if m else texte
        elif demande and reponse is None and ligne.startswith("JARVIS :"):
            texte = ligne[len("JARVIS :"):].strip()
            if texte not in attentes:
                reponse = texte
    if session != permissions.session_historique():
        return []
    return resultat[-nombre:][::-1]


# ---------- La fenêtre ----------

_fenetre = {"ouverte": False, "devant": False}



def _texte_souple(etiquette):
    """Texte d'une ligne de réglage : il prend la place laissée par l'élément de droite et passe à la ligne selon
    la largeur réelle (petits écrans, échelles Windows), au lieu d'être coupé."""
    etiquette.pack(side="left", fill="x", expand=True, padx=12, pady=9)
    etiquette.bind("<Configure>", lambda e: _plier(etiquette, max(60, e.width - 4)), add="+")
    return etiquette

def ouvrir():
    """Ouvre la fenêtre de réglages (ou la ramène devant si elle est déjà ouverte)."""
    if _fenetre["ouverte"]:
        fil = _fenetre.get("fil")
        bloquee = (fil is not None and not fil.is_alive()) or time.time() - _fenetre.get("pouls", 0) > 8
        if not bloquee:
            _fenetre["devant"] = True
            return
        # la fenêtre ne donne plus signe de vie (fil mort ou figé) : on repart sur une neuve
        print("(Réglages : l'ancienne fenêtre ne répondait plus, j'en ouvre une neuve.)")
    jeton = object()
    _fenetre["jeton"] = jeton
    _fenetre["ouverte"] = True
    _fenetre["pouls"] = time.time()
    fil = threading.Thread(target=_fenetre_principale, args=(jeton,), daemon=True)
    _fenetre["fil"] = fil
    fil.start()


def attendre_page(categorie, depuis, delai=8.0):
    """2.16 (sujet 2) : la rubrique demandée s'est-elle VRAIMENT affichée depuis l'instant « depuis » ?
    True : affichée ; False : la fenêtre a échoué (ou s'est refermée) ; None : pas encore au bout du délai (PC lent).
    Sert à n'annoncer « je t'ouvre la page » qu'après l'affichage réel, jamais après un échec."""
    fin = time.time() + delai
    while True:
        m = _fenetre.get("montree")
        if m and m[0] >= depuis and m[1] == categorie:
            return True
        e = _fenetre.get("echec")
        if e and e[0] >= depuis:
            return False
        if not _fenetre.get("ouverte") and time.time() > depuis + 1.0:
            return False
        if time.time() >= fin:
            return None
        time.sleep(0.1)


def fermer():
    """Ferme la fenêtre de réglages de Jarvis si elle est ouverte (« ferme tes réglages »). Vrai si elle l'était."""
    if not _fenetre.get("ouverte"):
        return False
    _fenetre["a_fermer"] = True
    return True


def _couleurs_theme(palettes=None, nom=None):
    m = _module("reacteur")
    palette = getattr(m, "COULEURS_VEILLE", None) if m else None
    if palette:
        return list(palette)
    if palettes is None:
        import jarvis_extras
        return list(jarvis_extras.palette(nom or _nom_theme()) or jarvis_extras.PALETTES["vice city"])
    disponibles = palettes()
    return list(disponibles.get(nom) or disponibles["vice city"])


from functools import lru_cache


@lru_cache(maxsize=256)
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(x))) for x in c)


def _melange(a, b, f):
    return tuple(a[i] + (b[i] - a[i]) * f for i in range(3))


def _melange_ent(a, b, f):
    """Le même mélange, en nombres entiers (ce que pygame attend)."""
    return tuple(max(0, min(255, int(v))) for v in _melange(a, b, f))


def _degrade(palette, t):
    n = len(palette)
    i = int(t) % n
    f = t - int(t)
    f = f * f * (3 - 2 * f)
    return _melange(_rgb(palette[i]), _rgb(palette[(i + 1) % n]), f)


def _claude_relie():
    """Claude relié à un compte (réponse gardée en mémoire, jamais d'attente : voir jarvis_claude_reglages)."""
    try:
        import jarvis_claude_reglages
        return jarvis_claude_reglages.relie_en_cache()
    except Exception:
        return False


# ---------- 2.20 : recherche des réglages (la loupe en haut à gauche) ----------
# Constat de TonyNio (22/12/2026) : « Discord » ne ramenait rien ; les réglages ajoutés après coup manquaient.
# Trois sources : la liste REGLAGES, les titres de sections lus automatiquement dans le code des pages
# (sections_des_pages), et ces mots-clés écrits à la main (ce que les gens tapent vraiment).
# L'essai essai_recherche_reglages_220 vérifie qu'aucune section n'est oubliée.
EXTRAS_RECHERCHE = (("Horizon ou Astra, modèle du réacteur", "Apparence"),
          ("Mode léger, performances et vitesse", "Système"),
          ("Changer de voix, Henri ou Denise", "Son"),
          ("Gemini, Claude et IA locale", "Assistants"),
          ("Démarrage avec Windows : lancer Jarvis quand le PC démarre", "Système"),
          ("Sauvegarde et restauration de mes données", "Système"),
          ("Paramètres par défaut : tout remettre comme à l'installation, réinitialiser", "Système"),
          ("Vitesse et performance de Jarvis", "Système"),
          ("Mises à jour de Jarvis, version, nouveautés, annonce vocale, à voix haute, uniquement par écrit", "À propos"),
          ("Désinstaller Jarvis", "À propos"),
          ("Rapports envoyés au créateur, confidentialité, conditions d'utilisation, accord", "Rapports"),
          ("Effacer mes données envoyées", "Rapports"),
          ("Mes enregistrements de voix", "Rapports"),
          ("Ce que Jarvis a retenu : mémoire, oublier, retenir", "Mémoire"),
          ("Mémoire de Jarvis dans Obsidian : cerveau, notes, vue graphique", "Mémoire"),
          ("Dernières demandes", "Historique"),
          ("Profils de la famille, mode enfant, invité", "Profils"),
          ("Agenda, boîte mail, navigateur : relier mes comptes", "Comptes"),
          ("Notes Obsidian : Jarvis écrit et cherche dans mes notes", "Mémoire"),
          ("Claude : abonnement Pro, connecter mon compte, installer Claude", "Assistants"),
          ("Gemini : l'assistant gratuit mais limité, clé, guide pas à pas", "Assistants"),
          ("Groq, Mistral et autres assistants IA, clé", "Assistants"),
          ("Thème et couleurs du réacteur, jour et nuit, mode nuit", "Apparence"),
          ("Santé du PC, diagnostic, pourquoi ça rame", "Santé"),
          ("Écrire au créateur de Jarvis, assistance, notifications, annonces", "Assistance"),
          ("Toutes les commandes vocales", "Aide"),
          ("Micro, volume, voix de Jarvis, vitesse de parole", "Son"),
          ("Conversation vocale : parler à Jarvis comme à une personne", "Conversation vocale"),
          ("Soutenir Jarvis : faire un don, PayPal, QR code, aider le créateur", "Soutenir Jarvis"),
          ("Relier mon Discord : relier mon PC à mon compte Discord, relier mon compte, délier, code à 6 chiffres, serveur", "Assistance"),
          ("Discord, messages du créateur, annonces, notifications", "Assistance"),
          ("Téléphone, Telegram : parler à Jarvis depuis mon téléphone, smartphone, portable, à distance", "Comptes"),
          ("Home Assistant, domotique, maison connectée, lumières, prises, appareils connectés", "Comptes"),
          ("Télé, téléviseur : relier ma télé Samsung, LG, Android TV, Google TV, Freebox Player ou Apple TV", "Comptes"),
          ("Navigateur, Chrome, Edge, Firefox, onglets", "Comptes"),
          ("Agenda, calendrier, Google Agenda, Outlook, iCloud, rendez-vous", "Comptes"),
          ("Boîte mail, e-mail, courriel, Gmail, Outlook, messagerie", "Comptes"),
          ("IA locale, Ollama, IA sur mon PC, sans Internet, hors ligne", "Assistants"),
          ("ChatGPT, OpenAI, DeepSeek, clé API, ordre des assistants", "Assistants"),
          ("Mot d'appel : changer le nom Jarvis, mot de réveil, comment m'appeler", "Son"),
          ("Couper le micro, micro coupé, rallumer le micro, écoutez", "Son"),
          ("Haut-parleurs, casque, enceinte, sortie audio, choix du micro, périphérique", "Son"),
          ("Bips, sons de Jarvis, bruitages", "Son"),
          ("Alertes météo, vigilance, batterie, automatismes, routines", "Alertes"),
          ("Mode enfant, contrôle parental, profil enfant, mode invité", "Profils"),
          ("Mode jeu, performances en jeu, mode léger, PC lent, ça rame", "Système"),
          ("Contrôle du PC, éteindre, redémarrer, veille, confirmations", "Système"),
          ("Historique des demandes, conversations, ce que j'ai dit", "Historique"),
          ("Vie privée, données personnelles, RGPD, ce qui est envoyé, niveau de rapport, complet, technique, aucun", "Rapports"),
          ("Questionnaire, donner mon avis, signaler un bug, proposer une idée", "Assistance"),
          ("Langue, tutoiement, vouvoiement, caractère de Jarvis, prénom", "Profils"),
          ("Taille de l'affichage, zoom, petit écran, position du réacteur, écran", "Apparence"),
          # 2.24 : « micro » mène à TOUS ses réglages, même ceux dont le nom ne contient pas le mot
          ("Micro : tester le micro, voir son niveau", "Son"),
          ("Micro : changer de micro dans Windows", "Son"),
          ("Micro : sensibilité au mot de réveil « Jarvis »", "Son"),
          ("Micro : rester à l'écoute après une réponse, sans redire « Jarvis »", "Son"),
          ("Micro : casque ou haut-parleurs pendant une conversation", "Conversation vocale"))

# 2.24 : où descend un résultat écrit à la main : texte -> (section, libellé). Sans libellé : le titre de la section.
_A_LA_VOIX = ("", "Aussi à la voix")
CIBLES_RECHERCHE = {
    "Horizon ou Astra, modèle du réacteur": ("Modèle du réacteur", None),
    "Mode léger, performances et vitesse": ("Vitesse", None),
    "Changer de voix, Henri ou Denise": ("Voix", "Voix de Jarvis"),
    "Ajouter un assistant": ("Autres assistants IA", None),        # cette section n'est à l'écran que pendant l'ajout
    "Gemini, Claude et IA locale": ("Gemini : l'assistant gratuit pour commencer", None),
    "Démarrage avec Windows : lancer Jarvis quand le PC démarre": ("Démarrage", None),
    "Sauvegarde et restauration de mes données": ("Sauvegarde", None),
    "Paramètres par défaut : tout remettre comme à l'installation, réinitialiser": ("Paramètres par défaut", None),
    "Vitesse et performance de Jarvis": ("Vitesse", None),
    "Mises à jour de Jarvis, version, nouveautés, annonce vocale, à voix haute, uniquement par écrit": ("Mises à jour", None),
    "Désinstaller Jarvis": ("Désinstallation", None),
    "Rapports envoyés au créateur, confidentialité, conditions d'utilisation, accord": ("Ce que j'accepte d'envoyer", None),
    "Effacer mes données envoyées": ("Mes données", None),
    "Mes enregistrements de voix": ("Mes données", None),
    "Ce que Jarvis a retenu : mémoire, oublier, retenir": ("Ce que Jarvis a retenu", None),
    "Mémoire de Jarvis dans Obsidian : cerveau, notes, vue graphique": ("", "Obsidian : le cerveau de Jarvis"),
    "Dernières demandes": ("Dernières demandes", None),
    "Agenda, boîte mail, navigateur : relier mes comptes": ("Agenda", None),
    "Notes Obsidian : Jarvis écrit et cherche dans mes notes": ("Réglages d'Obsidian", "Notes Obsidian : Jarvis écrit et cherche dans mes notes"),
    "Claude : abonnement Pro, connecter mon compte, installer Claude": ("Claude, l'assistant principal", None),
    "Gemini : l'assistant gratuit mais limité, clé, guide pas à pas": ("Gemini : l'assistant gratuit pour commencer", None),
    "Groq, Mistral et autres assistants IA, clé": ("Autres assistants IA", None),
    "Thème et couleurs du réacteur, jour et nuit, mode nuit": ("Thèmes", None),
    "Santé du PC, diagnostic, pourquoi ça rame": ("Diagnostic", None),
    "Écrire au créateur de Jarvis, assistance, notifications, annonces": ("Écrire au créateur de Jarvis", None),
    "Micro, volume, voix de Jarvis, vitesse de parole": ("Voix", None),
    "Conversation vocale : parler à Jarvis comme à une personne": ("Mode conversation", None),
    "Relier mon Discord : relier mon PC à mon compte Discord, relier mon compte, délier, code à 6 chiffres, serveur": ("", "Relier mon Discord"),
    "Discord, messages du créateur, annonces, notifications": ("Notifications", None),
    "Téléphone, Telegram : parler à Jarvis depuis mon téléphone, smartphone, portable, à distance": ("Téléphone (Telegram)", None),
    "Home Assistant, domotique, maison connectée, lumières, prises, appareils connectés": ("Home Assistant", None),
    "Télé, téléviseur : relier ma télé Samsung, LG, Android TV, Google TV, Freebox Player ou Apple TV": ("Télé", None),
    "Navigateur, Chrome, Edge, Firefox, onglets": ("Navigateur", None),
    "Agenda, calendrier, Google Agenda, Outlook, iCloud, rendez-vous": ("Agenda", None),
    "Boîte mail, e-mail, courriel, Gmail, Outlook, messagerie": ("Boîte mail", None),
    "IA locale, Ollama, IA sur mon PC, sans Internet, hors ligne": ("IA locale : une IA sur votre PC", None),
    "ChatGPT, OpenAI, DeepSeek, clé API, ordre des assistants": ("Autres assistants IA", None),
    "Mot d'appel : changer le nom Jarvis, mot de réveil, comment m'appeler": ("Mot d'appel", None),
    "Couper le micro, micro coupé, rallumer le micro, écoutez": ("Micro", None),
    "Haut-parleurs, casque, enceinte, sortie audio, choix du micro, périphérique": ("Choix des appareils", None),
    "Bips, sons de Jarvis, bruitages": ("Bips", None),
    "Alertes météo, vigilance, batterie, automatismes, routines": ("Alertes", None),
    "Mode enfant, contrôle parental, profil enfant, mode invité": ("Mode enfant", None),
    "Mode jeu, performances en jeu, mode léger, PC lent, ça rame": ("Vitesse", None),
    "Contrôle du PC, éteindre, redémarrer, veille, confirmations": ("Contrôle du PC", None),
    "Historique des demandes, conversations, ce que j'ai dit": ("Dernières demandes", None),
    "Vie privée, données personnelles, RGPD, ce qui est envoyé, niveau de rapport, complet, technique, aucun": ("Ce que j'accepte d'envoyer", None),
    "Questionnaire, donner mon avis, signaler un bug, proposer une idée": ("Écrire au créateur de Jarvis", None),
    "Langue, tutoiement, vouvoiement, caractère de Jarvis, prénom": _A_LA_VOIX,
    "Taille de l'affichage, zoom, petit écran, position du réacteur, écran": ("Taille et place", None),
    "Micro : tester le micro, voir son niveau": ("Choix des appareils", "Micro"),
    "Micro : changer de micro dans Windows": ("Micro", None),
    "Micro : sensibilité au mot de réveil « Jarvis »": ("Écoute", "Mot de réveil « Jarvis »"),
    "Micro : rester à l'écoute après une réponse, sans redire « Jarvis »": ("Écoute", "Enchaîner sans redire « Jarvis » pendant"),
    "Micro : casque ou haut-parleurs pendant une conversation": ("Mode conversation", "Conversation : j'écoute avec"),
    # les mots de débutant (jarvis_recherche_reglages._SOUCIS)
    "Caractère et longueur des réponses": _A_LA_VOIX, "Tutoiement ou vouvoiement": _A_LA_VOIX, "Ma ville": _A_LA_VOIX,
    "Voix : vitesse": ("Voix", "Vitesse de la voix"),
    "Volume et haut-parleur": ("Choix des appareils", "Volume de ce haut-parleur"),
    "Raccourcis du clavier": ("", "Raccourcis du clavier : Ctrl + Alt + J"),
    "Démarrage avec Windows": ("Démarrage", None),
    "Taille du réacteur": ("Taille et place", "Taille du réacteur (au prochain démarrage)"),
    "Réacteur au premier plan": ("Taille et place", "Réacteur toujours au premier plan (sinon il reste sur le Bureau)"),
}

# 2.24 : pages qui ne s'ouvrent pas en mode enfant ou invité. La recherche ne les propose pas ; les pages gardent leur propre refus.
PAGES_ADULTES = ("Assistants", "Comptes", "Rapports", "Système", "Historique")
# sections montrées seulement dans la vue « Autres assistants IA »
SECTIONS_AUTRES = ("Autres assistants", "Gratuits", "Payants (crédit ou abonnement nécessaire)", "Autre service")

# la fonction du code qui dessine chaque page (pour ranger automatiquement les titres de sections)
FONCTION_PAGE = {
    "page_assistants": "Assistants", "liste_autres": "Assistants", "bloc_claude": "Assistants", "page_claude": "Assistants",
    "carte_ia_locale": "Assistants", "page_son": "Son", "page_conversation": "Conversation vocale", "bloc_chat": "Assistance",
    "page_assistance": "Assistance", "page_rapports": "Rapports", "page_historique": "Historique", "bloc_obsidian": "Mémoire",
    "bloc_retenu": "Mémoire", "page_memoire": "Mémoire", "page_accueil": "Accueil", "page_comptes": "Comptes",
    "page_a_propos": "À propos", "page_apparence": "Apparence", "page_reacteur": "Apparence", "page_alertes": "Alertes",
    "page_profils": "Profils", "page_sante": "Santé", "page_systeme": "Système", "page_aide": "Aide", "page_soutien": "Soutenir Jarvis",
    # 2.24 : les morceaux de pages dessinés par une fonction à part
    "carte_mode_leger": "Système", "remplir_nuit": "Apparence", "remplir_jauges": "Apparence", "remplir_taille": "Apparence",
    "modeles_prisme": "Apparence", "formulaire_theme": "Apparence", "_option_annonces_maj": "À propos",
}
_DEPARTS = {"carte_mode_leger": "Vitesse", "remplir_nuit": "La nuit", "remplir_jauges": "Jauges", "remplir_taille": "Taille et place",
            "modeles_prisme": "Modèle du réacteur", "formulaire_theme": "Thèmes", "_option_annonces_maj": "Mises à jour"}
_sections_lues = []


def sections_du_code():
    """[(titre de section, fonctions qui la contiennent)] lus dans le code des pages de réglages (jarvis_reglages_pages
    et ce fichier). Sert à la recherche et à l'essai qui vérifie qu'aucune section n'est oubliée."""
    import ast
    trouvees = []

    def visiter(noeud, pile):
        for enfant in ast.iter_child_nodes(noeud):
            if isinstance(enfant, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visiter(enfant, pile + [enfant.name])
                continue
            if isinstance(enfant, ast.Call):
                f = enfant.func
                nom = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
                if (nom == "section" and enfant.args and isinstance(enfant.args[0], ast.Constant)
                        and isinstance(enfant.args[0].value, str) and enfant.args[0].value.strip()):
                    trouvees.append((enfant.args[0].value.strip(), tuple(pile)))
            visiter(enfant, pile)

    ici = os.path.dirname(os.path.abspath(__file__))
    for nom in ("jarvis_reglages_pages.py", os.path.basename(__file__)):
        try:
            with open(os.path.join(ici, nom), encoding="utf-8") as fichier:
                visiter(ast.parse(fichier.read()), [])
        except (OSError, SyntaxError, ValueError):
            continue
    return trouvees


def sections_des_pages():
    """[(titre de section, page)] : chaque section des réglages avec la page qui la contient (lu une seule fois)."""
    if not _sections_lues:
        for titre_section, pile in sections_du_code():
            page_trouvee = next((FONCTION_PAGE[f] for f in reversed(pile) if f in FONCTION_PAGE), None)
            if page_trouvee and (titre_section, page_trouvee) not in _sections_lues:
                _sections_lues.append((titre_section, page_trouvee))
        if not _sections_lues:
            _sections_lues.append(("", ""))          # rien de lisible : on ne relit pas à chaque frappe
    return [x for x in _sections_lues if x[0]]


_fiches_lues = {}


def fiches_des_pages():
    """2.24 : tous les textes des pages (jarvis_recherche_reglages.Fiche) et l'endroit de chaque réglage. Lu une seule fois."""
    if not _fiches_lues:
        import jarvis_recherche_reglages as jr
        ici = os.path.dirname(os.path.abspath(__file__))
        connus = {n: globals()[n] for n in ("SENSIBILITE_MICRO", "SENSIBILITE_REVEIL", "NUIT_AUTO", "COINS", "JAUGES_POSSIBLES")}
        r_ui = _module("jarvis_rapports_ui")        # les conditions et le détail des rapports, montrés dans Vie privée
        connus.update({n: getattr(r_ui, n, "") for n in ("DETAIL", "LIEN_CONDITIONS", "NOUVEAU_CONDITIONS")})
        fiches, ou = jr.lire_pages([os.path.join(ici, n) for n in ("jarvis_reglages_pages.py", os.path.basename(__file__), "jarvis_soutien_ui.py")],
                                   FONCTION_PAGE, {e[0] for e in REGLAGES}, connus, _DEPARTS, {"Ajouter un assistant": "Autres assistants IA"})
        for cle, onglet, libelle, genre, _m, _a, options in REGLAGES:
            choix_ = " ".join(str(n) for n, _v in options) if genre == "choix" else ""
            fiches.append(jr.Fiche(libelle, onglet, ou.get(cle, ("", ""))[1], libelle, " ".join((libelle, AIDES.get(cle, ""), choix_))))
        fiches += [jr.Fiche("Aide › " + g, "Aide", "", g, "aide commandes " + g) for g in dict.fromkeys(a[0] for a in AIDE)]
        for texte, page_, section_, mots_ in (
                # La même carte est accessible depuis deux rubriques. Chaque résultat
                # doit rester accessible indépendamment des droits sur l’autre page.
                *(("Mode léger (pour les PC peu puissants)", destination, section_legere,
                   "mode léger pc peu puissants ancien réacteur économe holographique 3d automatique "
                   "toujours jamais commandes simples son fenêtres musique partent tout de suite jarvis "
                   "choisit selon puissance activé désactivé en ce moment depuis quelques secondes")
                  for destination, section_legere in (("Système", "Vitesse"), ("Apparence", "Performances et mode léger"))),
                ("Mes données › Sons de vos dernières demandes gardés sur ce PC", "Rapports", "Mes données", "sons enregistrements dernières demandes gardés ce pc "
                 "anciens s'effacent choix actuel extrait"),
                ("Voix du profil : reconnue ou pas encore apprise", "Profils", "", "voix reconnue pas encore apprise en ce moment profil principal"),
                ("Claude : ce que Jarvis fait sans lui", "Assistants", "Claude, l'assistant principal", "claude abonnement pro ou supérieur sans lui commandes "
                 "immédiates heure météo minuteurs applications fenêtres musique peu écrit résume page conversations préfères autre assistant")):
            fiches.append(jr.Fiche(texte, page_, section_, texte.split(" › ")[-1], mots_))
        try:                                        # les vérifications de la page Santé : leurs noms seulement, jamais les résultats
            import jarvis_sante
            fiches += [jr.Fiche("Santé › " + nom, "Santé", "Diagnostic", nom, "santé vérification " + nom) for nom, _f in jarvis_sante.VERIFICATIONS]
        except Exception:
            pass
        fiches.append(jr.Fiche("Assistance › Rejoignez-moi sur Discord", "Assistance", "", "Rejoignez-moi sur Discord", "rejoignez moi sur discord"))
        fiches.append(jr.Fiche("Taille et place › Rétablir cette section", "Apparence", "Taille et place", "Rétablir cette section", "taille place rétablir cette section"))
        fiches.append(jr.Fiche("Taille et place › Choisir un coin de l'écran", "Apparence", "Taille et place", "choisir…", "taille place réacteur choisir un coin de l'écran " + " ".join(COINS)))
        try:
            import jarvis_assistants
            for f in jarvis_assistants.FOURNISSEURS:
                if f["id"] not in ("gemini", "ollama"):
                    s = SECTIONS_AUTRES[{"gratuit": 1, "payant": 2}.get(f.get("groupe"), 3)]
                    fiches.append(jr.Fiche("Autres assistants IA › " + f["nom"], "Assistants", s, f["nom"], "assistant IA " + f["nom"]))
        except Exception as erreur:
            print("Recherche des réglages (assistants) :", type(erreur).__name__)
        _fiches_lues.update(fiches=fiches, ou=ou)
    return _fiches_lues["fiches"], _fiches_lues["ou"]


def destination(texte, page):
    """2.24 : (section, libellé) où mène un résultat de la recherche. (None, None) : le haut de la page."""
    if texte in CIBLES_RECHERCHE:
        return CIBLES_RECHERCHE[texte]
    if page == "Aide":
        for _groupe, commande, detail in AIDE:
            if texte == (commande + " " + detail).strip():
                return "", commande
    fiche = next((f for f in fiches_des_pages()[0] if f.texte == texte and f.page == page), None)
    if fiche is not None:
        return fiche.section, fiche.cible
    if (texte, page) in sections_des_pages():
        return texte, None
    return None, None


def _mots_recherche(texte):
    import unicodedata
    simple = "".join(c for c in unicodedata.normalize("NFD", str(texte).lower().replace("’", "'"))
                     if unicodedata.category(c) != "Mn")
    return [m for m in re.split(r"[^a-z0-9]+", simple) if m]


_MOTS_VIDES = {"le", "la", "les", "un", "une", "des", "de", "du", "d", "l", "mon", "ma", "mes", "ton", "ta", "tes", "a", "au",
               "aux", "et", "ou", "en", "pour", "sur", "dans", "avec", "je", "j", "tu", "comment", "ou", "est", "c", "ce"}


def correspond(requete, texte):
    """Vrai si chaque mot utile de la requête se retrouve dans le texte : tel quel (début ou morceau de mot), au
    singulier ou au pluriel, ou à une faute de frappe près (« discrod », « telegramme », « mirco »)."""
    import difflib
    mots_texte = _mots_recherche(texte)
    colle = " ".join(mots_texte)
    voulus = [m for m in _mots_recherche(requete) if m not in _MOTS_VIDES] or _mots_recherche(requete)
    if not voulus:
        return False
    for mot in voulus:
        if mot in colle:
            continue
        racine_mot = mot[:-1] if len(mot) > 3 and mot[-1] in "sx" else mot
        if racine_mot in colle:
            continue
        if len(mot) >= 4 and any(abs(len(mot) - len(x)) <= 2 and difflib.SequenceMatcher(None, mot, x).ratio() >= 0.8
                                 for x in mots_texte):
            continue
        return False
    return True


def chercher_reglages(requete, index, fiches=()):
    """[(texte, page)] de l'index qui répondent à la requête, sans doublon, le plus proche d'abord (2.23, n° 20 et 76).
    fiches (2.24) : tous les autres textes des pages."""
    index = list(index)
    try:
        import jarvis_recherche_reglages
        classes = jarvis_recherche_reglages.chercher(requete, index, fiches=fiches)
        if classes:
            return classes
    except Exception as erreur:
        print("Recherche des réglages :", type(erreur).__name__, erreur)
    vus, trouves = set(), []
    for texte, sous in index:
        if texte in vus:
            continue
        if correspond(requete, texte):
            vus.add(texte)
            trouves.append((texte, sous))
    return trouves


def index_des_reglages(groupes):
    """Tout ce que la loupe sait trouver : pages, réglages, sections, mots-clés, commandes de l'aide."""
    for cat, subs in groupes:
        for sous in subs:
            yield (sous if cat == sous else cat + " · " + sous), sous
    for e in REGLAGES:
        yield e[2], e[1]
    for titre_section, sous in sections_des_pages():
        yield titre_section, sous
    for texte, sous in EXTRAS_RECHERCHE:
        yield texte, sous
    for _groupe, commande, detail in AIDE:
        yield (commande + " " + detail).strip(), "Aide"


def _fenetre_principale(jeton=None):
    try:
        _construire()
    except Exception as erreur:
        _fenetre["echec"] = (time.time(), str(erreur)[:200])
        print("Fenêtre de réglages :", erreur)
    finally:
        # Tk n'aime pas qu'un autre fil libère ses objets (interpréteur « abandonné », images qui ne
        # se suppriment pas) : on vide tout ici, dans le fil de la fenêtre, avant qu'il se termine.
        try:
            _CACHE_IMG.clear()
            try:
                import jarvis_soutien_ui
                jarvis_soutien_ui.vider_images()       # 2.16 : les images du soutien suivent la fenêtre (pyimageN)
            except Exception:
                pass
            import gc
            gc.collect()
        except Exception:
            pass
        if jeton is None or _fenetre.get("jeton") is jeton:
            _fenetre["ouverte"] = False


def _veiller_ecran(racine):
    """2.24 : des Réglages restés sur un écran débranché, ou réduits par Windows en le retirant (-32000), reviennent sur un
    écran branché, sans prendre le focus. Logique commune : jarvis_placement.veiller (au plus un contrôle par seconde ;
    la poignée n'est lue qu'à ce moment). Une réduction volontaire est respectée. Rien pendant un plein écran."""
    try:
        import jarvis_placement
        aff = getattr(sys.modules.get("jarvis_affichage"), "actuel", None)
        jarvis_placement.veiller("reglages", lambda: int(racine.wm_frame(), 16),
                                 plein_ecran=bool(getattr(aff, "_derriere", False)))
    except Exception:
        pass


def _construire():
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import jarvis_theme_fenetre
    messagebox = jarvis_theme_fenetre.dialogue(messagebox)

    import jarvis_reglages_pages
    import jarvis_extras
    import jarvis_profils

    if not _charge:
        charger()
    _CACHE_IMG.clear()
    try:
        import jarvis_soutien_ui
        jarvis_soutien_ui.vider_images()               # 2.16 : jamais d'image d'une fenêtre fermée (pyimageN)
    except Exception:
        pass
    theme_pose = {"nom": _nom_theme()}
    _poser_theme(theme_pose["nom"])
    racine = tk.Tk()
    racine.title("Jarvis - Réglages")
    jarvis_theme_fenetre.habiller(racine)
    racine.configure(bg=FOND)
    # Jarvis connaît la vraie résolution de l'écran : tout est agrandi comme les polices (125 %, 150 %...)
    sc = max(1.0, racine.winfo_fpixels("1i") / 96.0)

    def px(v):
        return int(round(v * sc))
    largeur = min(px(1000), int(racine.winfo_screenwidth() * 0.9))
    hauteur = min(px(680), int(racine.winfo_screenheight() * 0.82))
    racine.geometry(f"{largeur}x{hauteur}")
    racine.minsize(min(px(880), largeur), min(px(480), hauteur))
    try:
        racine.iconbitmap(jarvis_config.chemin("installateur", "jarvis.ico"))
    except Exception:
        pass
    try:                                          # barre de titre sombre (Windows 10/11)
        import ctypes
        racine.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(racine.winfo_id())
        sombre = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(sombre), 4)
    except Exception:
        pass

    accent = {"c": ACCENT}
    try:                                           # 1.84 : la police des cadrans du réacteur (Bahnschrift), si Windows l'a
        import tkinter.font as _tkf
        _familles = set(_tkf.families(racine))
    except Exception:
        _familles = set()
    HUD = "Bahnschrift SemiBold" if "Bahnschrift SemiBold" in _familles else (
        "Bahnschrift" if "Bahnschrift" in _familles else "Segoe UI Semibold")
    plies = {"ouverts": {"Couleurs et reflets": True}, "edition": None, "cache": (0.0, {})}   # 1.78 : sections ouvertes d'Apparence, thème en cours d'édition

    def toutes_palettes():
        """Tous les thèmes (Jarvis + la personne), relus au plus une fois par seconde (l'aperçu les demande à chaque image)."""
        t, d = plies["cache"]
        if time.time() - t > 1.0:
            d = {**jarvis_extras.PALETTES, **jarvis_extras.themes_perso()}
            plies["cache"] = (time.time(), d)
        return d

    survol = {"p": None, "nom": ""}       # thème survolé : l'aperçu le montre avant qu'on clique

    # --- En-tête : titre et ligne lumineuse animée ---
    entete = tk.Canvas(racine, height=px(74), bg=FOND, highlightthickness=0)
    entete.pack(fill="x")
    import jarvis_claude

    def logo_holo(couleur):
        """Le petit réacteur de l'en-tête : globe de verre, anneau en orbite et cœur lumineux (comme le vrai)."""
        L_ = px(44)

        def dessin(sf, k):
            pg = __import__("pygame")
            c_ = L_ * k // 2
            fond_ = _rgb(FOND)
            for i_ in range(10, 0, -1):                       # lueur douce autour du globe
                pg.draw.circle(sf, _melange_ent(fond_, couleur, 0.05 * (11 - i_) / 10), (c_, c_), int((0.30 + 0.02 * i_) * L_ * k))
            pg.draw.circle(sf, _melange_ent(fond_, couleur, 0.16), (c_, c_), int(0.33 * L_ * k))
            pg.draw.circle(sf, _melange_ent(fond_, couleur, 0.85), (c_, c_), int(0.33 * L_ * k), max(1, int(1.3 * k)))
            pg.draw.circle(sf, _melange_ent(fond_, couleur, 0.45), (c_, c_), int(0.22 * L_ * k), max(1, k))
            r_ = pg.Rect(0, 0, int(0.94 * L_ * k), int(0.30 * L_ * k))
            r_.center = (c_, c_)
            pg.draw.ellipse(sf, _melange_ent(couleur, (255, 255, 255), 0.25), r_, max(1, int(1.2 * k)))
            for i_ in range(6, 0, -1):
                pg.draw.circle(sf, _melange_ent(couleur, (255, 255, 255), 0.15 * (7 - i_)), (c_, c_), int(0.025 * i_ * L_ * k))
        return _image_aa(L_, L_, FOND, dessin, ("logo_holo", tuple(couleur), FOND))

    def entete_fixe(couleur):
        entete.delete("fixe")
        entete.create_image(px(22), px(37), image=logo_holo(couleur), anchor="w", tags="fixe")
        rubrique = courant["nom"] or "Accueil"
        chemin = "   ›   ".join(["Réglages"] + ([A_PART[rubrique]] if rubrique in A_PART else []) + [LIBELLES.get(rubrique, rubrique)])
        fil = entete.create_text(px(74), px(27), text=chemin, anchor="w", fill=TEXTE, font=(HUD, 15), tags="fixe")
        if bloc_mode.winfo_x() > 1 and entete.bbox(fil)[2] + px(12) > bloc_mode.winfo_x():
            entete.itemconfigure(fil, text="Réglages")
        entete.create_text(px(75), px(51), text="J A R V I S    ·    VERSION " + jarvis_claude.VERSION, anchor="w",
                           fill=DISCRET, font=(HUD, 9), tags="fixe")

    corps = tk.Frame(racine, bg=FOND)
    corps.pack(fill="both", expand=True, padx=16, pady=(4, 14))
    menu_cadre = tk.Frame(corps, bg=FOND)
    menu_cadre.pack(side="left", fill="y", padx=(0, 12))
    # Sur un petit écran ou dans une fenêtre réduite, tous les onglets ne tiennent pas : la colonne défile
    # (molette sur la colonne, ou clic sur un onglet qui se remet de lui-même en vue), avec une fine barre.
    menu_barre = tk.Canvas(menu_cadre, width=px(6), bg=FOND, highlightthickness=0)
    menu_toile = tk.Canvas(menu_cadre, width=px(176), bg=FOND, highlightthickness=0)
    menu_barre.pack(side="right", fill="y", pady=4)
    menu_toile.pack(side="left", fill="y")
    menu = tk.Frame(menu_toile, bg=FOND)
    menu_fenetre = menu_toile.create_window((0, 0), window=menu, anchor="nw")

    def position_barre_menu(debut, fin):
        menu_barre.delete("all")
        debut, fin = float(debut), float(fin)
        if fin - debut < 0.999:
            h = menu_barre.winfo_height()
            menu_barre.create_line(px(3), debut * h + px(3), px(3), max(debut * h + px(8), fin * h - px(3)), width=px(4),
                                   capstyle="round", fill=ASCENS)
    menu_toile.configure(yscrollcommand=position_barre_menu)
    menu.bind("<Configure>", lambda e: menu_toile.configure(scrollregion=(0, 0, e.width, e.height)))
    menu_toile.bind("<Configure>", lambda e: menu_toile.itemconfigure(menu_fenetre, width=e.width))
    contenu_cadre = tk.Frame(corps, bg=PANNEAU, highlightthickness=1, highlightbackground=BORD)
    contenu_cadre.pack(side="left", fill="both", expand=True)
    apercu = tk.Canvas(corps, width=px(230), bg=FOND, highlightthickness=0)
    apercu.pack(side="left", fill="y", padx=(12, 0))
    largeur_fenetre = {"l": None}

    def placer_apercu():
        """L'aperçu du réacteur n'est utile que dans l'onglet Apparence (et si la fenêtre est assez large)."""
        try:
            large = largeur_fenetre["l"] is None or largeur_fenetre["l"] >= px(940)
            voulu = large and courant.get("nom") == "Apparence"
            if voulu and not apercu.winfo_ismapped():
                apercu.pack(side="left", fill="y", padx=(12, 0))
            elif not voulu and apercu.winfo_ismapped():
                apercu.pack_forget()
        except (NameError, tk.TclError):
            pass

    # Zone de contenu défilante
    toile = tk.Canvas(contenu_cadre, bg=PANNEAU, highlightthickness=0)
    # pas de barre de défilement Windows (claire) : la molette fait défiler, et une fine barre est dessinée
    barre = tk.Canvas(contenu_cadre, width=px(6), bg=PANNEAU, highlightthickness=0)

    def position_barre(debut, fin):
        barre.delete("all")
        debut, fin = float(debut), float(fin)
        if fin - debut < 0.999:
            h = barre.winfo_height()
            barre.create_line(px(3), debut * h + px(3), px(3), max(debut * h + px(8), fin * h - px(3)), width=px(4),
                              capstyle="round", fill=ASCENS)
    toile.configure(yscrollcommand=position_barre)
    barre.pack(side="right", fill="y", pady=4)
    toile.pack(side="left", fill="both", expand=True)
    page = tk.Frame(toile, bg=PANNEAU)
    fenetre_page = toile.create_window((0, 0), window=page, anchor="nw")
    page.bind("<Configure>", lambda e: toile.configure(scrollregion=toile.bbox("all")))
    toile.bind("<Configure>", lambda e: toile.itemconfigure(fenetre_page, width=e.width))

    def molette(e):
        cible = toile
        try:
            w = racine.winfo_containing(e.x_root, e.y_root)
            while w is not None:
                if w is menu_cadre:
                    debut, fin = menu_toile.yview()
                    if fin - debut < 0.999:           # la colonne déborde : c'est elle qui défile
                        cible = menu_toile
                    break
                w = w.master
        except Exception:
            pass
        cible.yview_scroll(int(-e.delta / 120) or (-1 if e.delta > 0 else 1), "units")
    racine.bind_all("<MouseWheel>", molette)

    # 1.82 (problème signalé sur un portable 1366×768 : « les menus des réglages ne se déroulent pas ») : sans molette
    # (pavé tactile mal reconnu, écran tactile), on ne pouvait pas faire défiler. Les fines barres se prennent maintenant
    # à la souris (glisser ou cliquer), et Page préc. / Page suiv. / Début / Fin font défiler la page.
    def barre_tirable(b, t):
        b.configure(width=px(12), height=1, cursor="hand2")      # la hauteur vient du pack (fill="y")

        def aller(e):
            debut, fin = t.yview()
            vue = fin - debut
            if vue >= 0.999:
                return
            h = max(1, b.winfo_height())
            t.yview_moveto(min(1.0 - vue, max(0.0, e.y / h - vue / 2)))
        b.bind("<Button-1>", aller)
        b.bind("<B1-Motion>", aller)
    barre_tirable(barre, toile)
    barre_tirable(menu_barre, menu_toile)

    def touche_page(e):
        if isinstance(racine.focus_get(), (tk.Entry, tk.Text)):
            return
        if e.keysym in ("Prior", "Next"):
            toile.yview_scroll(-1 if e.keysym == "Prior" else 1, "pages")
        elif e.keysym == "Home":
            toile.yview_moveto(0)
        elif e.keysym == "End":
            toile.yview_moveto(1)
    for k in ("<Prior>", "<Next>", "<Home>", "<End>"):
        racine.bind_all(k, touche_page, add="+")

    fusion = {"dans": False, "saute": False}      # 1.78 : une catégorie réunit plusieurs anciennes pages
    masque = {"debut": None}
    # réglages « avancés » : cachés en mode Essentiel (le mode se change en bas du menu)
    # 1.85 (TonyNio, 01/12/2026) : « Désinstallation » est visible aussi en mode Essentiel : c'est important
    AVANCEES = {"Choix des appareils", "Couleurs et reflets", "Vie du réacteur", "Mode discret", "Jauges", "Écoute", "Diagnostic", "Vitesse"}

    def mode_avance():
        return bool(_lire().get("mode_avance", False))

    def fin_masque():
        """Efface ce qui a été construit depuis le début d'une section avancée (mode Essentiel)."""
        debut = masque["debut"]
        masque["debut"] = None
        if debut is None:
            return
        for w in page.winfo_children()[debut:]:
            w.destroy()

    def elargir_textes(_e=None):
        """2.23 (n° 146) : les textes seuls sur une ligne prennent la largeur de la page."""
        try:
            large = page.winfo_width() - 2 * 22 - px(12)
            if large < px(300):
                return
            for w in page.winfo_children():
                if isinstance(w, tk.Label) and int(float(str(w.cget("wraplength") or 0))) >= px(500) - 2 and not str(w.cget("image")):
                    w.configure(wraplength=max(px(520), large))
        except tk.TclError:
            pass

    def ajuster_lignes(racine_w=None):
        """Dans chaque carte, le texte de gauche cède la place aux boutons/curseurs/valeurs de droite : il passe à la
        ligne au lieu de les écraser (petits écrans, grandes échelles Windows). Ne change rien quand tout tient."""
        def enfants(w):
            for c_ in w.winfo_children():
                yield c_
                yield from enfants(c_)
        if racine_w is None:
            elargir_textes()
        for f_ in enfants(racine_w or page):
            if not isinstance(f_, tk.Frame):
                continue
            try:
                esclaves = f_.pack_slaves()
                if len(esclaves) < 2:
                    continue
                cotes = [str(s_.pack_info().get("side")) for s_ in esclaves]
                if "right" not in cotes:
                    continue
                dernier_droit = max(i_ for i_, c_ in enumerate(cotes) if c_ == "right")
                for i_, s_ in enumerate(esclaves):
                    if (i_ < dernier_droit and cotes[i_] == "left" and isinstance(s_, tk.Label) and str(s_.cget("text")).strip()
                            and not str(s_.cget("image")) and str(s_.cget("cursor")) != "hand2"
                            and int(float(s_.cget("width") or 0)) == 0 and not getattr(s_, "_ajuste", False)):
                        s_._ajuste = True
                        s_.pack_configure(after=esclaves[-1], fill="x", expand=True)
                        s_.configure(justify="left", anchor="w")

                        def plier(_e=None, l_=s_):
                            try:
                                _plier(l_, max(px(90), l_.winfo_width() - 4))
                            except tk.TclError:
                                pass
                        s_.bind("<Configure>", plier, add="+")
            except tk.TclError:
                continue

    def vider():
        if fusion["saute"]:                       # 2e page d'une catégorie : elle se place sous la première
            return
        masque["debut"] = None
        for w in page.winfo_children():
            w.destroy()
        toile.yview_moveto(0)

    def titre(texte, sous=""):
        fin_masque()
        if texte in ("Aide", "Assistance") and not (texte == "Aide" and fusion["saute"]):      # 2.23 (n° 150) : un seul bloc Discord par page
            import jarvis_discord
            entete = tk.Frame(page, bg=PANNEAU)
            entete.pack(fill="x", padx=22, pady=(18, 0))
            jarvis_discord.bouton(tk, entete)
            import jarvis_liaison
            if jarvis_liaison.ACTIF:
                actions = ligne()
                # 2.20 (TonyNio) : une fois le compte relié, c'est écrit ; en attente de validation, c'est dit aussi
                genre_lien, pseudo_lien = jarvis_liaison.etat()
                if genre_lien == "relie":
                    tk.Label(actions, text="✓ Discord relié" + (" : " + pseudo_lien if pseudo_lien else ""), bg=actions.cget("bg"),
                             fg=TEXTE, font=(POLICE[0], POLICE[1], "bold")).pack(side="left", padx=12, pady=8)
                    boutons_lien = (("Délier", True),)
                elif genre_lien == "attente":
                    tk.Label(actions, text="⏳ Discord : en attente de validation", bg=actions.cget("bg"), fg=DISCRET,
                             font=POLICE).pack(side="left", padx=12, pady=8)
                    boutons_lien = (("Nouveau code", False), ("Délier", True))
                else:
                    boutons_lien = (("Relier mon Discord", False),)
                for nom, retrait in boutons_lien:
                    bouton(actions, nom, lambda r=retrait: jarvis_liaison.fenetre(page, r)).pack(side="left", padx=8, pady=4)
            tk.Label(entete, text=texte, bg=PANNEAU, fg=TEXTE, font=(HUD, 17)).pack(side="left")
        else:
            tk.Label(page, text=texte, bg=PANNEAU, fg=TEXTE, font=(HUD, 17)).pack(anchor="w", padx=22, pady=(18, 0))
        if sous:
            tk.Label(page, text=sous, bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(2, 8))

    def section(texte):
        fin_masque()
        if texte in AVANCEES and not mode_avance():
            masque["debut"] = len(page.winfo_children())      # tout ce qui suit, jusqu'à la section suivante, est effacé
            return
        ligne_s = tk.Frame(page, bg=PANNEAU)
        ligne_s._section = texte                  # la recherche s'en sert pour descendre à cette section
        ligne_s.pack(anchor="w", fill="x", padx=22, pady=(18, 5))
        Lb, Hb = px(8), px(8)

        def dessin_s(sf, k):                      # un petit losange lumineux, comme les repères du réacteur
            pg = __import__("pygame")
            m_ = Lb * k / 2
            pg.draw.polygon(sf, _rgb(accent["c"]), [(m_, 0), (Lb * k, m_), (m_, Hb * k), (0, m_)])
        barre = tk.Label(ligne_s, image=_image_aa(Lb, Hb, PANNEAU, dessin_s, ("section2", accent["c"], PANNEAU)), bg=PANNEAU, bd=0)
        barre.pack(side="left", padx=(0, 9))
        tk.Label(ligne_s, text=texte.upper(), bg=PANNEAU, fg=accent["c"], font=(HUD, 9)).pack(side="left")
        trait = tk.Canvas(ligne_s, height=px(8), bg=PANNEAU, highlightthickness=0)
        trait.pack(side="left", fill="x", expand=True, padx=(px(10), px(4)))

        def dessin_trait(_e=None, tr=trait):          # une ligne qui s'éteint vers la droite (titres du réacteur)
            try:
                tr.delete("all")
                w_ = tr.winfo_width()
                n_ = 16
                for i_ in range(n_):
                    tr.create_line(w_ * i_ / n_, px(4), w_ * (i_ + 1) / n_ + 1, px(4),
                                   fill=_hex(_melange(_rgb(PANNEAU), _rgb(accent["c"]), 0.55 * (1 - i_ / n_) ** 1.4)))
            except tk.TclError:
                pass
        trait.bind("<Configure>", dessin_trait)

    def carte(parent):
        """Une carte aux coins arrondis, avec une ombre dessous et un reflet dessus (effet de relief)."""
        haut = tk.Canvas(parent, bg=PANNEAU, highlightthickness=0, height=px(52))
        haut.pack(fill="x", padx=px(14), pady=px(2))
        cadre = tk.Frame(haut, bg=PANNEAU2)
        fen = haut.create_window(px(9), px(5), window=cadre, anchor="nw")

        deja = {"taille": None, "prevu": False}

        def redessiner(_=None):
            # fluidité : pendant qu'une page se met en place, les cartes reçoivent des dizaines d'événements
            # « taille changée » ; on ne redessine qu'une fois, quand tout est posé, et seulement si la taille a changé
            if not deja["prevu"]:
                deja["prevu"] = True
                haut.after_idle(_redessiner)

        def _redessiner():
            deja["prevu"] = False
            try:
                w = max(haut.winfo_width(), 20)
                h = cadre.winfo_reqheight() + px(12)
            except tk.TclError:
                return
            if int(float(haut.cget("height"))) != h:
                haut.configure(height=h)
            if deja.get("larg") != w:
                deja["larg"] = w
                haut.itemconfigure(fen, width=max(1, w - px(18)))
            if deja["taille"] == (w, h, PANNEAU, PANNEAU2, BORD):
                return
            deja["taille"] = (w, h, PANNEAU, PANNEAU2, BORD)
            haut.delete("fond")
            ombre = _hex(_melange(_rgb(PANNEAU), (0, 0, 0), 0.55))
            lumiere = _hex(_melange(_rgb(PANNEAU2), (255, 255, 255), 0.16))

            acc_ = _rgb(accent["c"])

            def dessin(sf, k, w=w, h=h):
                # 1.84 : une plaque de verre sombre, comme les fenêtres du réacteur : ombre douce, bord fin teinté par la
                # couleur du thème, reflet lumineux sur le haut qui s'éteint vers les côtés
                pygame_ = __import__("pygame")
                x0_, y0_, ww_, hh_ = k, k, (w - 3) * k, (h - px(5) - 1) * k
                rr_ = px(11) * k
                pygame_.draw.rect(sf, _rgb(ombre), (2 * k, px(4) * k, (w - 4) * k, (h - px(5)) * k), border_radius=rr_)
                pygame_.draw.rect(sf, _rgb(PANNEAU2), (x0_, y0_, ww_, hh_), border_radius=rr_)
                haut_ = _melange(_rgb(PANNEAU2), acc_, 0.07)            # le haut un peu plus lumineux (verre éclairé)
                for yy in range(int(hh_ * 0.5)):
                    f_ = (1 - yy / (hh_ * 0.5)) ** 2
                    pygame_.draw.line(sf, _melange_ent(_rgb(PANNEAU2), haut_, f_), (x0_ + rr_ // 2, y0_ + yy),
                                      (x0_ + ww_ - rr_ // 2, y0_ + yy))
                pygame_.draw.rect(sf, _melange_ent(_rgb(BORD), acc_, 0.22), (x0_, y0_, ww_, hh_), width=max(1, k), border_radius=rr_)
                n_ = 24                                                   # reflet du haut : fort au milieu-gauche
                for i_ in range(n_):
                    u_ = i_ / n_
                    f_ = max(0.0, 1 - abs(u_ - 0.35) / 0.45) ** 1.5
                    pygame_.draw.line(sf, _melange_ent(_melange(_rgb(BORD), acc_, 0.22), _melange(acc_, (255, 255, 255), 0.5), 0.55 * f_),
                                      (x0_ + rr_ + (ww_ - 2 * rr_) * u_, y0_), (x0_ + rr_ + (ww_ - 2 * rr_) * (u_ + 1 / n_), y0_), max(1, k))
            img = _image_aa(w, h, PANNEAU, dessin, ("carte3", w, h, PANNEAU, PANNEAU2, BORD, accent["c"]))
            haut.create_image(0, 0, anchor="nw", image=img, tags="fond")
            haut.tag_lower("fond")
        cadre.bind("<Configure>", redessiner)
        haut.bind("<Configure>", redessiner)
        return cadre

    def ligne():
        return carte(page)

    def bouton(parent, texte, action, fort=False):
        import tkinter.font as tkfont
        police_b = ("Segoe UI Semibold", 10)
        fond_parent = parent.cget("bg")
        L_b = tkfont.Font(family="Segoe UI Semibold", size=10).measure(texte) + px(36)
        H_b = px(34)

        def image_bouton(survole):
            # 1.84 : bouton principal lumineux (couleur du thème) ; les autres en verre, bord teinté, qui s'allume au survol
            acc_ = _rgb(accent["c"])
            if fort:
                col = _melange(acc_, (255, 255, 255), 0.22 if survole else 0.0)
                bord_c = _melange(acc_, (255, 255, 255), 0.55)
            else:
                col = _melange(_rgb(fond_parent), acc_, 0.20 if survole else 0.09)
                bord_c = _melange(_rgb(BORD), acc_, 0.75 if survole else 0.35)
            haut_c = _melange(col, (255, 255, 255), 0.22)
            bas_c = _melange(col, (0, 0, 0), 0.40)

            def dessin(sf, k):
                pg = __import__("pygame")
                rr_ = px(9) * k
                pg.draw.rect(sf, tuple(int(v) for v in bas_c), (k, 2 * k, (L_b - 2) * k, (H_b - 2) * k), border_radius=rr_)
                pg.draw.rect(sf, tuple(int(v) for v in col), (k, k, (L_b - 2) * k, (H_b - px(3)) * k), border_radius=rr_)
                pg.draw.rect(sf, tuple(int(v) for v in bord_c), (k, k, (L_b - 2) * k, (H_b - px(3)) * k), width=max(1, k),
                             border_radius=rr_)
                pg.draw.line(sf, tuple(int(v) for v in haut_c), (px(10) * k, 2 * k), ((L_b - px(10)) * k, 2 * k), k)
            return _image_aa(L_b, H_b, fond_parent, dessin, ("bouton3", L_b, fort, survole, accent["c"], fond_parent, BORD))
        b = tk.Label(parent, text=texte, image=image_bouton(False), compound="center", bg=fond_parent,
                     fg=ENCRE if fort else TEXTE, font=police_b, padx=0, pady=0, bd=0, cursor="hand2")
        b.bind("<Button-1>", lambda e: action())
        b.bind("<Enter>", lambda e: b.configure(image=image_bouton(True)))
        b.bind("<Leave>", lambda e: b.configure(image=image_bouton(False)))
        return b

    def interrupteur(parent, actif, changer):
        etat = {"v": bool(actif)}
        c = tk.Canvas(parent, width=px(46), height=px(24), bg=PANNEAU2, highlightthickness=0, cursor="hand2")

        def dessiner():
            c.delete("all")
            fond = accent["c"] if etat["v"] else OFF
            L_, H_ = px(46), px(24)

            def dessin(sf, k):
                pg = __import__("pygame")
                if etat["v"]:                              # allumé : un halo de la couleur du thème autour du rail
                    pg.draw.rect(sf, _melange_ent(_rgb(PANNEAU2), _rgb(fond), 0.35), (0, 0, L_ * k, H_ * k), border_radius=H_ * k // 2)
                pg.draw.rect(sf, _rgb(fond), (2 * k, 2 * k, (L_ - 4) * k, (H_ - 4) * k), border_radius=H_ * k // 2)
                x_ = (L_ - px(12) if etat["v"] else px(12)) * k
                y_ = H_ * k // 2
                r_ = px(8) * k
                pg.draw.circle(sf, _rgb(_hex(_melange(_rgb(fond), (0, 0, 0), 0.5))), (x_, y_ + k), r_)
                pg.draw.circle(sf, (251, 249, 255), (x_, y_), r_)
            img = _image_aa(L_, H_, PANNEAU2, dessin, ("inter", etat["v"], fond, PANNEAU2, OFF))
            c.create_image(0, 0, anchor="nw", image=img)

        def basculer(_=None):
            etat["v"] = not etat["v"]
            dessiner()
            changer(etat["v"])
        c.bind("<Button-1>", basculer)
        dessiner()
        return c

    def fabrique_curseur(parent, val, mini, maxi, pas, commande):
        """Curseur dessiné : rail arrondi qui se remplit, bouton rond avec une ombre."""
        L, H, marge, r = px(190), px(30), px(12), px(10)
        c = tk.Canvas(parent, width=L, height=H, bg=PANNEAU2, highlightthickness=0, cursor="hand2")

        def cale(v):
            v = min(float(maxi), max(float(mini), float(v)))
            if pas:
                v = round((v - mini) / pas) * pas + mini
            return min(float(maxi), max(float(mini), v))
        etat = {"v": cale(val)}

        def dessiner():
            c.delete("all")
            y = H // 2
            fraction = (etat["v"] - mini) / (maxi - mini) if maxi > mini else 0.0
            x = marge + fraction * (L - 2 * marge)

            def dessin(sf, k):
                pg = __import__("pygame")
                ep_ = px(7) * k
                for a_, b_, col in ((marge, L - marge, CREUX), (marge, x, accent["c"])):
                    if b_ - a_ < 1 and col != CREUX:
                        continue
                    pg.draw.line(sf, _rgb(col), (a_ * k, y * k), (b_ * k, y * k), ep_)
                    pg.draw.circle(sf, _rgb(col), (a_ * k, y * k), ep_ // 2)
                    pg.draw.circle(sf, _rgb(col), (b_ * k, y * k), ep_ // 2)
                pg.draw.circle(sf, _rgb(_hex(_melange(_rgb(PANNEAU2), (0, 0, 0), 0.55))), (x * k, (y + px(3)) * k), r * k)
                pg.draw.circle(sf, (251, 249, 255), (x * k, y * k), r * k)
                pg.draw.circle(sf, _rgb(accent["c"]), (x * k, y * k), r * k, width=px(2) * k)
                pg.draw.circle(sf, _rgb(accent["c"]), (x * k, y * k), int(px(3.5) * k))
            c._img_curseur = _image_aa(L, H, PANNEAU2, dessin)
            c.create_image(0, 0, anchor="nw", image=c._img_curseur)

        def regler_v(v):
            v = cale(v)
            if v != etat["v"]:
                etat["v"] = v
                dessiner()
                commande(v)

        def souris(e):
            f = min(1.0, max(0.0, (e.x - marge) / max(1, L - 2 * marge)))
            regler_v(mini + f * (maxi - mini))
        c.bind("<Button-1>", souris)
        c.bind("<B1-Motion>", souris)
        c.set = regler_v                      # même usage qu'un curseur Tk : .set(valeur)
        c.get = lambda: etat["v"]
        c.mini, c.maxi, c._curseur = float(mini), float(maxi), True
        dessiner()
        return c

    def curseur(parent, val, mini, maxi, pas, changer, unite="", formate=None):
        cadre = tk.Frame(parent, bg=PANNEAU2)
        affiche = tk.Label(cadre, width=8, bg=PANNEAU2, fg=TEXTE, font=POLICE, anchor="e")

        def montrer(v):
            v = float(v)
            if formate:
                affiche.configure(text=formate(v))
                return
            affiche.configure(text=(f"{v:.0f}" if pas >= 1 else f"{v:.2f}".rstrip("0").rstrip(".")) + (f" {unite}" if unite else ""))

        def bouge(v):
            montrer(v)
            changer(round(float(v) / pas) * pas if pas else float(v))
        echelle = fabrique_curseur(cadre, val, mini, maxi, pas, bouge)
        echelle.pack(side="left")
        affiche.pack(side="left", padx=(6, 0))
        montrer(val)
        return cadre

    def choix(parent, actuel, options, changer):
        variable = tk.StringVar(parent, value=actuel)
        o = tk.OptionMenu(parent, variable, *options, command=changer)
        fond_p = parent.cget("bg")
        L_o, H_o = px(190), px(34)

        def image_o(survole):
            col = SURVOL if survole else BORD
            haut_c = _hex(_melange(_rgb(col), (255, 255, 255), 0.18))
            bas_c = _hex(_melange(_rgb(col), (0, 0, 0), 0.35))

            def dessin(sf, k):
                pg = __import__("pygame")
                acc_ = _rgb(accent["c"])
                fond_c = _melange_ent(_rgb(fond_p), acc_, 0.18 if survole else 0.08)
                pg.draw.rect(sf, _rgb(bas_c), (k, 2 * k, (L_o - 2) * k, (H_o - 2) * k), border_radius=px(9) * k)
                pg.draw.rect(sf, fond_c, (k, k, (L_o - 2) * k, (H_o - px(3)) * k), border_radius=px(9) * k)
                pg.draw.rect(sf, _melange_ent(_rgb(BORD), acc_, 0.7 if survole else 0.35), (k, k, (L_o - 2) * k, (H_o - px(3)) * k),
                             width=max(1, k), border_radius=px(9) * k)
                xc_, yc_ = (L_o - px(15)) * k, (H_o // 2 - px(1)) * k       # une petite flèche : la liste se déroule
                d_ = px(4) * k
                pg.draw.polygon(sf, acc_, [(xc_ - d_, yc_ - d_ // 2), (xc_ + d_, yc_ - d_ // 2), (xc_, yc_ + d_ // 2 + k)])
            return _image_aa(L_o, H_o, fond_p, dessin, ("choix3", L_o, col, fond_p, accent["c"], survole))
        o.configure(bg=fond_p, fg=TEXTE, activebackground=fond_p, activeforeground=TEXTE, highlightthickness=0,
                    bd=0, relief="flat", font=POLICE, indicatoron=0, padx=0, pady=0,
                    image=image_o(False), compound="center")
        o.bind("<Enter>", lambda e: o.configure(image=image_o(True)))
        o.bind("<Leave>", lambda e: o.configure(image=image_o(False)))
        o["menu"].configure(bg=BORD, fg=TEXTE, activebackground=accent["c"], activeforeground=ENCRE, bd=0, font=POLICE)
        return o

    def reglage(cle, libelle, genre, options, onglet_actuel):
        cadre = ligne()
        # le nom du réglage est placé APRÈS le bouton/curseur : c'est lui qui passe à la ligne s'il manque de place,
        # jamais la valeur affichée (ex. « 250 px » coupé sur un petit écran ou avec une grande échelle Windows)
        nom_reglage = tk.Label(cadre, text=libelle, bg=PANNEAU2, fg=TEXTE, font=POLICE, justify="left", anchor="w")
        val = valeur(cle)
        if genre == "bool":
            interrupteur(cadre, val, lambda v, c=cle: regler(c, bool(v))).pack(side="right", padx=12)
        elif genre == "nombre":
            mini, maxi, pas, unite = options
            mode, formate = FORMATS.get(cle), None
            if mode == "pour_cent":
                formate = lambda v: f"{round(v * 100)} %"
            elif mode == "plage":
                formate = lambda v, a=mini, b=maxi: f"{round((v - a) / (b - a) * 100)} %"
            elif mode == "px":
                formate = lambda v: f"{int(round(v))} px"
            curseur(cadre, val if val is not None else mini, mini, maxi, pas, lambda v, c=cle: regler(c, v), unite,
                    formate).pack(side="right", padx=12)
        elif genre == "duree":
            # curseur de mini à maxi secondes, puis une dernière position « Illimité » (valeur 0)
            mini, maxi, pas = options
            illimite = maxi + pas
            depart = illimite if not val else min(max(float(val), mini), maxi)
            bloc = tk.Frame(cadre, bg=PANNEAU2)         # même présentation que les autres curseurs
            bloc.pack(side="right", padx=12)
            texte = tk.Label(bloc, bg=PANNEAU2, fg=TEXTE, font=POLICE, width=8, anchor="e")

            def nom_duree(s):
                s = int(round(float(s)))
                if s > maxi:
                    return "Illimité"
                if s < 60:
                    return f"{s} s"
                m, r = divmod(s, 60)
                return f"{m} min" + (f" {r:02d}" if r else "")

            def bouge_duree(v, c=cle):
                s = int(round(float(v) / pas) * pas)
                texte.configure(text=nom_duree(s))
                regler(c, 0 if s > maxi else s)
            fabrique_curseur(bloc, depart, mini, illimite, pas, bouge_duree).pack(side="left")
            texte.pack(side="left", padx=(6, 0))
            texte.configure(text=nom_duree(depart))
        elif genre == "choix":
            noms = [n for n, _ in options]
            actuel = next((n for n, v in options if v == val), None)
            actuel = actuel or noms[0]
            choix(cadre, actuel, noms, lambda n, c=cle, o=options: regler(c, dict(o)[n])).pack(side="right", padx=12, pady=4)
        nom_reglage.pack(side="left", fill="x", expand=True, padx=12, pady=9)

        def plier(_e=None, l=nom_reglage):
            try:
                _plier(l, max(px(90), l.winfo_width() - 4))
            except tk.TclError:
                pass
        nom_reglage.bind("<Configure>", plier, add="+")
        if cle in AIDES:                       # une courte phrase grise juste sous la carte du réglage
            aide = tk.Label(page, text=AIDES[cle], bg=PANNEAU, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(480),
                            justify="left", anchor="w")
            aide.pack(fill="x", padx=24, pady=(0, 4))     # passe à la ligne selon la vraie largeur (jamais coupé)
            aide.bind("<Configure>", lambda e, a=aide: _plier(a, max(60, e.width - 4)), add="+")

    def remise_page(onglet, en_plus, refaire):
        """En bas d'une page : « Remettre cette page par défaut » (seulement les réglages de cette page)."""
        fin_masque()
        def remettre():
            if not messagebox.askyesno("Jarvis", "Remettre les réglages de cette page comme à l'installation ?\n\n"
                                                 "Les autres pages ne sont pas touchées.", parent=racine):
                return
            donnees = _lire()
            for cle in [e[0] for e in REGLAGES if e[1] in ((onglet,) if isinstance(onglet, str) else tuple(onglet))] + list(en_plus):
                if cle in DEFAUTS:
                    try:
                        _appliquer(cle, DEFAUTS[cle])
                    except Exception as erreur:
                        print("Remise par défaut :", cle, erreur)
                donnees.pop(cle, None)
            _ecrire(donnees)
            try:
                if "Apparence" in ((onglet,) if isinstance(onglet, str) else tuple(onglet)):
                    jarvis_extras.choisir_theme("vice city")
                    suivre()
                elif onglet == "Son":
                    import jarvis_voix
                    jarvis_voix.regler_voix("henri", jarvis_voix.VITESSE_NORMALE)
            except Exception as erreur:
                print("Remise par défaut :", erreur)
            refaire()
        bouton(page, "Remettre cette page par défaut", remettre).pack(anchor="w", padx=22, pady=(18, 20))

    # --- Les pages ---

    # --- Apparence (1.78) : une seule page ; les thèmes en haut, le reste en sections qu'on ouvre et referme ---

    def rafraichir_apparence():
        """Redessine la page Apparence en gardant la place où l'on est."""
        plies["cache"] = (0.0, {})
        place = toile.yview()[0]
        page_apparence()
        fin_masque()
        ajuster_lignes()
        racine.update_idletasks()
        toile.yview_moveto(place)

    def tuile_theme(cadre, i, nom, pal, actuel):
        tuile = tk.Canvas(cadre, width=px(112), height=px(58), bg=PANNEAU, highlightthickness=0, cursor="hand2")
        # une bande arrondie en dégradé, qui passe par les couleurs du thème
        x0, x1, y0, y1, rb = px(6), px(106), px(6), px(36), px(8)
        cols = [_rgb(c) for c in pal]
        for x in range(x0, x1):
            p = (x - x0) / max(1, x1 - x0 - 1) * (len(cols) - 1)
            a, b = cols[int(p)], cols[min(len(cols) - 1, int(p) + 1)]
            coupe = 0
            if x < x0 + rb:
                coupe = rb - math.sqrt(max(0.0, rb * rb - (x0 + rb - x) ** 2))
            elif x > x1 - rb:
                coupe = rb - math.sqrt(max(0.0, rb * rb - (x - (x1 - rb)) ** 2))
            tuile.create_line(x, y0 + coupe, x, y1 - coupe, fill=_hex(_melange(a, b, p - int(p))))
        etiquette = nom.title() if len(nom) <= 14 else nom.title()[:13] + "…"
        tuile.create_text(px(56), px(47), text=etiquette, fill=TEXTE if nom != actuel else pal[0], font=("Segoe UI", 9))
        if nom == actuel:
            tuile.create_rectangle(px(2), px(2), px(110), px(56), outline=pal[0], width=2)

        def choisir(_=None, n=nom):
            survol["p"] = None
            jarvis_extras.choisir_theme(n)
            if not suivre():
                rafraichir_apparence()
        tuile.bind("<Button-1>", choisir)
        # au survol, l'aperçu à droite prend ce thème (sans rien changer tant qu'on ne clique pas)
        tuile.bind("<Enter>", lambda e, p=pal, n=nom: survol.update(p=list(p), nom=n))
        tuile.bind("<Leave>", lambda e: survol.update(p=None))
        tuile.grid(row=i // 4, column=i % 4, padx=4, pady=4)

    def tuile_plus(cadre, i):
        t = tk.Canvas(cadre, width=px(112), height=px(58), bg=PANNEAU, highlightthickness=0, cursor="hand2")
        t.create_rectangle(px(6), px(6), px(106), px(36), outline=DISCRET, dash=(3, 3))
        t.create_text(px(56), px(20), text="+", fill=ACCENT, font=("Segoe UI", 15))
        t.create_text(px(56), px(47), text="Mon thème", fill=TEXTE, font=("Segoe UI", 9))
        t.bind("<Button-1>", lambda e: ouvrir_edition(None))
        t.grid(row=i // 4, column=i % 4, padx=4, pady=4)

    def ouvrir_edition(nom):
        """Ouvre l'éditeur : un nouveau thème (nom=None, il part des couleurs du thème actuel) ou un thème de la personne."""
        if nom:
            base = list(jarvis_extras.themes_perso().get(nom, ()))
        else:
            base = list(jarvis_extras.palette(jarvis_extras.theme_actuel()) or ())[:5]
        while len(base) < 2:
            base.append("#ff2e97" if not base else "#9d4dff")
        plies["edition"] = {"nom": nom or "", "couleurs": [str(c).lower() for c in base], "ancien": nom}
        rafraichir_apparence()

    def fermer_edition():
        plies["edition"] = None
        survol["p"] = None
        rafraichir_apparence()

    def changer_couleur(i):
        ed = plies["edition"]
        if not ed or i >= len(ed["couleurs"]):
            return
        from tkinter import colorchooser
        try:
            _, choisie = colorchooser.askcolor(color=ed["couleurs"][i], parent=racine, title="Choisis une couleur")
        except Exception as erreur:
            print("Palette de couleurs :", erreur)
            return
        if choisie:
            ed["couleurs"][i] = str(choisie).lower()
            rafraichir_apparence()

    def ajouter_couleur(retirer=False):
        ed = plies["edition"]
        if not ed:
            return
        if retirer and len(ed["couleurs"]) > 2:
            ed["couleurs"].pop()
        elif not retirer and len(ed["couleurs"]) < 5:
            ed["couleurs"].append(ed["couleurs"][-1])
        rafraichir_apparence()

    def enregistrer_edition():
        ed = plies["edition"]
        if not ed:
            return
        ok, res = jarvis_extras.enregistrer_theme(ed["nom"], ed["couleurs"])
        if not ok:
            messagebox.showinfo("Jarvis", res, parent=racine)
            return
        if ed["ancien"] and ed["ancien"] != res:
            jarvis_extras.supprimer_theme(ed["ancien"])           # le thème a changé de nom : l'ancien disparaît
        jarvis_extras.choisir_theme(res)
        plies["edition"] = None
        survol["p"] = None
        if not suivre():
            rafraichir_apparence()

    def supprimer_actuel(nom):
        if not messagebox.askyesno("Jarvis", f"Supprimer votre thème « {nom.title()} » ?\n\nLe réacteur repasse en Vice City.", parent=racine):
            return
        jarvis_extras.supprimer_theme(nom)
        plies["edition"] = None
        if not suivre():
            rafraichir_apparence()

    def formulaire_theme():
        ed = plies["edition"]
        section("Modifier mon thème" if ed["ancien"] else "Créer mon thème")
        cadre = ligne()
        tk.Label(cadre, text="Nom", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        nom_var = tk.StringVar(value=ed["nom"])
        nom_var.trace_add("write", lambda *a: ed.__setitem__("nom", nom_var.get()))
        # (30/11 : le champ se confondait avec le fond, on ne voyait pas où écrire) : cadre de la couleur du thème,
        # et le curseur y est placé dès que l'éditeur s'ouvre
        saisie = tk.Entry(cadre, textvariable=nom_var, width=22, bg=BORD, fg=TEXTE, insertbackground=TEXTE, relief="flat",
                          font=POLICE, highlightthickness=1, highlightbackground=DISCRET, highlightcolor=ACCENT)
        saisie.pack(side="right", padx=12, pady=6, ipady=4)
        saisie.bind("<Return>", lambda e: enregistrer_edition())
        if not ed["nom"]:
            tk.Label(cadre, text="écrivez le nom ici →", bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9)).pack(side="right")
        if not ed.get("focus_mis"):
            ed["focus_mis"] = True
            racine.after(80, lambda: saisie.winfo_exists() and (saisie.focus_set(), saisie.icursor("end")))
        cadre = ligne()
        tk.Label(cadre, text="Couleurs (clique pour changer)", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        rangee = tk.Frame(cadre, bg=PANNEAU2)
        rangee.pack(side="right", padx=12, pady=6)
        for i, c in enumerate(ed["couleurs"]):
            pastille = tk.Canvas(rangee, width=px(30), height=px(30), bg=c, highlightthickness=2, highlightbackground=BORD, cursor="hand2")
            pastille.pack(side="left", padx=3)
            pastille.bind("<Button-1>", lambda e, k=i: changer_couleur(k))
        cadre = tk.Frame(page, bg=PANNEAU)
        cadre.pack(fill="x", padx=18, pady=(4, 0))
        if len(ed["couleurs"]) < 5:
            bouton(cadre, "+ Une couleur", lambda: ajouter_couleur()).pack(side="left", padx=(4, 6))
        if len(ed["couleurs"]) > 2:
            bouton(cadre, "− Une couleur", lambda: ajouter_couleur(True)).pack(side="left", padx=(0, 6))
        bouton(cadre, "Enregistrer", enregistrer_edition, fort=True).pack(side="left", padx=(12, 6))
        bouton(cadre, "Annuler", fermer_edition).pack(side="left")

    def basculer(nom):
        plies["ouverts"][nom] = not plies["ouverts"].get(nom, False)
        rafraichir_apparence()

    def remettre_section(nom, cles):
        if not messagebox.askyesno("Jarvis", f"Remettre la section « {nom} » comme à l'installation ?\n\n"
                                             "Le reste n'est pas touché.", parent=racine):
            return
        donnees = _lire()
        for cle in cles:
            if cle in DEFAUTS:
                try:
                    _appliquer(cle, DEFAUTS[cle])
                except Exception as erreur:
                    print("Remise par défaut :", cle, erreur)
            donnees.pop(cle, None)
        _ecrire(donnees)
        rafraichir_apparence()

    def groupe(nom, remplir, cles_remise=()):
        """Une section qu'on ouvre ou referme d'un clic ; ouverte, elle finit par « Rétablir cette section »."""
        if nom in AVANCEES and not mode_avance():
            return
        ouvert = plies["ouverts"].get(nom, False)
        tete = tk.Label(page, text=("▾  " if ouvert else "▸  ") + nom, bg=PANNEAU, fg=ACCENT if ouvert else TEXTE,
                        font=POLICE_TITRE, cursor="hand2", anchor="w")
        tete.pack(fill="x", padx=18, pady=(14, 2))
        tete._groupe = nom                     # la recherche s'en sert pour ouvrir la section qui cache un réglage
        tete.bind("<Button-1>", lambda e, n=nom: basculer(n))
        if ouvert:
            remplir()
            if cles_remise:
                bouton(page, "Rétablir cette section", lambda: remettre_section(nom, cles_remise)).pack(anchor="w", padx=22, pady=(8, 2))

    def reglages_de(cles):
        for c, onglet, libelle, genre, _, _, options in REGLAGES:
            if c in cles:
                reglage(c, libelle, genre, options, "Apparence")

    def remplir_nuit():
        reglages_de(("doux_nuit", "douceur_nuit"))
        cadre = ligne()
        tk.Label(cadre, text="Mode nuit automatique", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        choix(cadre, choix_actuel("nuit_auto"), list(NUIT_AUTO), lambda n: regler("nuit_auto", n)).pack(side="right", padx=12, pady=4)

    def remplir_jauges():
        reglages_de(("icones",))
        for code, nom in JAUGES_POSSIBLES:
            cadre = ligne()
            tk.Label(cadre, text=nom, bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
            m = _module("jarvis_affichage")

            def changer(v, code=code):
                actuelles = list(getattr(_module("jarvis_affichage"), "JAUGES", ()))
                if v and code not in actuelles:
                    actuelles.append(code)
                elif not v and code in actuelles:
                    actuelles.remove(code)
                regler("jauges", [c for c, _ in JAUGES_POSSIBLES if c in actuelles])
            interrupteur(cadre, m is not None and code in m.JAUGES, changer).pack(side="right", padx=12)

    def remplir_taille():
        reglages_de(("taille", "devant"))
        cadre = ligne()
        tk.Label(cadre, text="Placer le réacteur", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        choix(cadre, "choisir…", list(COINS), placer).pack(side="right", padx=12, pady=4)

    def modeles_prisme():
        """Vignettes statiques. La sélection conserve la préférence existante."""
        zone=tk.Frame(page,bg=PANNEAU2,highlightbackground=BORD,highlightthickness=1)
        zone.pack(fill="x",padx=20,pady=(4,8),ipady=2)
        boutons=[]
        def vignette(astra):
            def dessin(sf,k):
                import pygame as pg
                w,h=sf.get_size()
                cx,cy=w//2,int(h*.44)
                r=h*.33
                ton=_rgb(ACCENT)
                fond=_rgb(CREUX)
                for i in range(35,0,-1):
                    pg.draw.circle(sf,_melange_ent(fond,ton,.44*(1-i/36)**2),(cx,cy),round(r*i/19))
                for i in range(15):
                    c=_melange_ent(fond,ton,.35+.6*(i%4)/4)
                    points=[]
                    for j in range(81):
                        u=math.pi*j/40
                        x,y=math.cos(u),math.sin(u)
                        if astra:
                            x,y=x*math.cos(i)-.34*y*math.sin(i),x*math.sin(i)+.34*y*math.cos(i)
                        else:
                            f=.76+.13*math.cos(5*u+i*.6)+.09*math.sin(3*u+i*.3)
                            x,y=x*f,y*f
                        points.append((cx+r*x,cy+r*y))
                    pg.draw.aalines(sf,c,True,points)
                for angle in (-.38,.46):
                    pg.draw.aalines(sf,ton,True,[(cx+1.55*r*math.cos(j*.08),cy+r*(angle*math.cos(j*.08)+.32*math.sin(j*.08))) for j in range(79)])
                for i in range(3):
                    pg.draw.ellipse(sf,ton,(cx-r*1.35,h*.82+i*k,2.7*r,h*.09),1)
                pg.draw.circle(sf,ton,(cx,cy),round(r*.28))
                pg.draw.circle(sf,(238,251,255),(cx,cy),round(r*.16))
            return _image_aa(px(100),px(58),CREUX,dessin,("reacteur-prisme",astra,CREUX,ACCENT,px(58)))
        def choisir(valeur):
            regler("astra",valeur)
            selection()
        def selection():
            for i,btn in enumerate(boutons):
                choisi=bool(i)==bool(choix_actuel("astra"))
                btn.configure(fg=ACCENT if choisi else TEXTE,highlightbackground=ACCENT if choisi else BORD,
                              text=("✓  " if choisi else "")+("Astra" if i else "Horizon"))
        for i in range(2):
            image=vignette(bool(i))
            b=tk.Button(zone,image=image,compound="top",font=POLICE_TITRE,command=lambda val=bool(i):choisir(val),
                        activebackground=SURVOL,activeforeground=TEXTE,cursor="hand2",bg=CREUX,
                        highlightthickness=2,highlightcolor=TEXTE,relief="flat",bd=0,pady=4,takefocus=1)
            b._modele=image
            b.bind("<Return>",lambda ev,btn=b:btn.invoke())
            b.pack(side="left",expand=True,fill="both",padx=4,pady=4)
            boutons.append(b)
        selection()

    def page_apparence():
        vider()
        titre("Apparence", "Tout s'applique en direct sur le réacteur, et dans l'aperçu à droite.")
        section("Modèle du réacteur")
        modeles_prisme()
        section("Thèmes")
        cadre = tk.Frame(page, bg=PANNEAU)
        cadre.pack(fill="x", padx=18, pady=4)
        actuel = jarvis_extras.theme_actuel()
        noms = list(dict.fromkeys(["bleu", "vice city", "vert", "violet", "iron man",
                                  *jarvis_extras.themes_visibles()]))
        for i, nom in enumerate(noms):
            tuile_theme(cadre, i, nom, jarvis_extras.palette(nom), actuel)
        if len(jarvis_extras.themes_perso()) < jarvis_extras.MAX_THEMES_PERSO:
            tuile_plus(cadre, len(noms))
        if plies["edition"]:
            formulaire_theme()
        elif actuel in jarvis_extras.themes_perso():
            cadre = tk.Frame(page, bg=PANNEAU)
            cadre.pack(fill="x", padx=18, pady=(2, 0))
            bouton(cadre, "Modifier ce thème", lambda n=actuel: ouvrir_edition(n)).pack(side="left", padx=(4, 6))
            bouton(cadre, "Supprimer ce thème", lambda n=actuel: supprimer_actuel(n)).pack(side="left")
        groupe("Couleurs et reflets", lambda: reglages_de(("cycle", "vitesse_reflet", "longueur_reflet", "nb_reflets", "reflet_reacteur", "tour_reacteur")),
               ("cycle", "vitesse_reflet", "longueur_reflet", "nb_reflets", "reflet_reacteur", "tour_reacteur"))
        groupe("La nuit", remplir_nuit, ("doux_nuit", "douceur_nuit", "nuit_auto"))
        groupe("Vie du réacteur", lambda: reglages_de(("regard", "force_regard", "danse", "force_danse", "fetes", "halo", "relief")),
               ("regard", "force_regard", "danse", "force_danse", "fetes", "halo", "relief"))
        groupe("Mode discret", lambda: reglages_de(("discret", "delai_discret", "taille_discrete", "panneau_compact")),
               ("discret", "delai_discret", "taille_discrete", "panneau_compact"))
        groupe("Jauges", remplir_jauges, ("icones", "jauges"))
        groupe("Taille et place", remplir_taille, ("taille", "devant"))
        section("Performances et mode léger")
        explication = tk.Label(page, text="Horizon par défaut. Le mode léger conserve le réacteur classique "
                            "sans effacer votre choix. Le mode léger se règle aussi dans Mon PC, partie Vitesse.",
                 bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(360), justify="left", anchor="w")
        explication.pack(fill="x", padx=22, pady=(0, 4))
        explication.bind("<Configure>", lambda e: explication.config(wraplength=max(100, e.width - 8)))
        try:
            carte_mode_leger()
        except Exception as erreur:
            print("Réglages (mode léger) :", erreur)
        remise_page(("Apparence", "Réacteur"), ("nuit_auto", "jauges"), page_apparence)

    def page_reacteur():                  # (ancien onglet, fusionné dans Apparence)
        plies["ouverts"]["Vie du réacteur"] = True
        page_apparence()

    def placer(coin):
        import ctypes
        m = _module("jarvis_affichage")
        aff = getattr(m, "actuel", None) if m else None
        if aff is None:
            return
        user32 = ctypes.windll.user32
        largeur, hauteur = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        x = largeur - aff.w - 40 if "droite" in coin else 40
        y = hauteur - aff.h - 140 if "bas" in coin else 40
        user32.SetWindowPos(aff.hwnd, 0, x, y, 0, 0, 0x0001 | 0x0004 | 0x0010)
        aff.enregistrer_position()

    def page_son():
        return jarvis_reglages_pages.page_son(_ui)   # (point 9 : page sortie)

    def page_conversation():
        vider()
        titre("Conversation vocale", "Parler à Jarvis comme à une personne.")
        tk.Label(page, text="Allumé, Jarvis dit sa réponse pendant que Claude l'écrit, et vous pouvez lui couper la parole "
                            "simplement en parlant. Éteint, Jarvis fonctionne exactement comme avant.",
                 bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 8))
        tk.Label(page, text="Pour utiliser cette fonctionnalité, il faut au minimum un abonnement Claude Pro, avec Claude "
                            "installé et connecté à Jarvis sur ce PC.",
                 bg=PANNEAU, fg="#ff1a1a", font=("Segoe UI Semibold", 11), wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 8))
        section("Mode conversation")
        jconv = _module("jarvis_conversation")
        if jconv is not None and not getattr(jconv, "AUTORISE", False):
            tk.Label(page, text="Sur ce PC, aucun abonnement Claude Pro n'est détecté : ce mode ne peut pas être allumé.",
                     bg=PANNEAU, fg="#ff1a1a", font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 8))

        def bascule_conversation(v):
            if v and jconv is not None and not jconv.abonnement_pro(force=True):
                _mb = messagebox
                _mb.showinfo("Jarvis", "Le mode conversation vocale est réservé à l'abonnement Claude Pro (ou supérieur), "
                                       "avec Claude installé et connecté à Jarvis sur ce PC. Sans lui, il ne "
                                       "fonctionnerait pas correctement : il reste éteint.", parent=racine)
                regler("conversation", False)
                racine.after(50, page_conversation)
                return
            regler("conversation", bool(v))

        r0 = next(x for x in REGLAGES if x[0] == "conversation")
        cadre0 = ligne()
        tk.Label(cadre0, text=r0[2], bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        interrupteur(cadre0, bool(valeur("conversation")) and bool(getattr(jconv, "AUTORISE", False)),
                     bascule_conversation).pack(side="right", padx=12)
        for c in ("conv_hesitation", "conv_casque", "conv_session", "conv_sans_nom"):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Conversation vocale")
        try:
            import jarvis_claude
            if getattr(jarvis_claude, "micro_coupe", False):
                tk.Label(page, text=("Le micro de Jarvis est entièrement coupé : le micro de Windows est fermé, Jarvis n'entend "
                                     "plus rien. Pour le rallumer : clic droit sur le réacteur, puis « Rallumer le micro »."
                                     if getattr(jarvis_claude, "micro_total", False) else
                                     "Le micro de Jarvis est coupé en ce moment : il n'écoute rien. Dites « Jarvis, rallume ton micro » "
                                     "ou utilisez le menu du réacteur."), bg=PANNEAU, fg="#ffa53a", font=POLICE,
                         wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=8)
        except Exception:
            pass
        remise_page("Conversation vocale", (), page_conversation)

    def page_alertes():
        vider()
        titre("Alertes et automatismes", "Ce que Jarvis te dit de lui-même, sans que tu le lui demandes.")
        section("Alertes")
        for c in ("alertes", "niveau_alertes", "alertes_materiel"):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Alertes")
        section("Automatismes")
        for c in ("routines_prog", "veille", "mode_jeu_auto"):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Alertes")
        remise_page("Alertes", (), page_alertes)

    def _apres_profil(dit, erreur=False):
        (messagebox.showerror if erreur else messagebox.showinfo)("Jarvis", dit, parent=racine)
        aller("Profils")

    def ajouter_profil(prenom, enfant):
        propre = jarvis_profils._prenom_propre(" ".join(str(prenom).split()))[:30]
        refus = jarvis_profils._refus_gestion()
        if refus or not propre:
            messagebox.showinfo("Jarvis", refus or "Écrivez d'abord un prénom.", parent=racine)
            return
        if jarvis_profils._simple(propre) in jarvis_profils._lire():
            messagebox.showinfo("Jarvis", f"Il y a déjà un profil {propre}.", parent=racine)
            return
        if jarvis_profils._creer(propre, bool(enfant)) is None:
            _apres_profil("Je n'ai pas réussi à créer ce profil. Vérifiez le prénom.", True)
        else:
            _apres_profil(f"Le profil{' enfant' if enfant else ''} de {propre} est créé, avec sa propre mémoire.")

    def utiliser_profil(ident):
        _apres_profil(jarvis_profils._passer(ident or None))

    def supprimer_profil(ident, prenom):
        refus = jarvis_profils._refus_gestion()
        if refus:
            messagebox.showinfo("Jarvis", refus, parent=racine)
            return
        if messagebox.askyesno("Jarvis", f"Supprimer le profil de {prenom} ? Sa mémoire, ses notes et ses rappels ne seront plus utilisés.", parent=racine):
            _apres_profil(str(jarvis_profils._supprimer(ident)))

    def page_profils():
        vider()
        titre("Profils", "Chaque personne a sa mémoire, ses notes et, si elle le veut, sa voix reconnue.")
        lignes = [("", jarvis_profils.PRINCIPAL["prenom"] or "Profil principal", False)]
        lignes += [(i, p.get("prenom", i), bool(p.get("enfant"))) for i, p in jarvis_profils._lire().items()]
        import jarvis_famille
        for ident, prenom, enfant in lignes:
            cadre = ligne()
            tk.Label(cadre, text=prenom, bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 11)).pack(side="left", padx=12, pady=10)
            infos = ["profil principal" if not ident else ("enfant" if enfant else "adulte")]
            classe = jarvis_famille._classe_de(ident or None)
            if classe:
                infos.append(classe)
            voix = os.path.exists(os.path.join(jarvis_profils.DOSSIER, ident or "_principal", "voix.json"))
            infos.append("voix reconnue" if voix else "voix pas encore apprise")
            etoiles = len(jarvis_profils._lire().get(ident, {}).get("etoiles") or []) if ident else 0
            if etoiles:
                infos.append(f"{etoiles} étoile{'s' if etoiles > 1 else ''}")
            if (jarvis_profils.actif() or "") == ident:
                infos.append("en ce moment")
            if ident:
                bouton(cadre, "Supprimer", lambda i=ident, p=prenom: supprimer_profil(i, p)).pack(side="right", padx=(4, 12), pady=6)
            if (jarvis_profils.actif() or "") != ident:
                bouton(cadre, "Utiliser", lambda i=ident: utiliser_profil(i)).pack(side="right", padx=4, pady=6)
            tk.Label(cadre, text=" · ".join(infos), bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(230),
                     justify="right").pack(side="right", padx=12)
        cadre = ligne()                                 # 2.23 (n° 148) : sans micro, un débutant ne savait pas quoi faire
        nouveau, enfant_var = tk.StringVar(racine), tk.BooleanVar(racine, value=False)
        bouton(cadre, "Ajouter", lambda: ajouter_profil(nouveau.get(), enfant_var.get()), fort=True).pack(side="right", padx=12, pady=8)
        tk.Checkbutton(cadre, text="Enfant", variable=enfant_var, bg=PANNEAU2, fg=TEXTE, selectcolor=PANNEAU, activebackground=PANNEAU2,
                       activeforeground=TEXTE, font=POLICE).pack(side="right", padx=6)
        tk.Label(cadre, text="Prénom :", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=(12, 6), pady=8)
        champ_nom = tk.Entry(cadre, textvariable=nouveau, bg=BORD, fg=TEXTE, insertbackground=TEXTE, relief="flat", font=POLICE,
                             highlightthickness=1, highlightbackground=SURVOL, highlightcolor=accent["c"])
        champ_nom.pack(side="left", fill="x", expand=True, padx=4, pady=8, ipady=5)
        champ_nom.bind("<Return>", lambda _e: ajouter_profil(nouveau.get(), enfant_var.get()))
        tk.Label(page, text="À la voix : « crée un profil pour Marie », « crée un profil enfant pour Léo », « Jarvis, c'est "
                            "Marie », « apprends ma voix », « supprime le profil de Marie ».", bg=PANNEAU, fg=DISCRET,
                 font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=12)
        # 2.24 : la recherche menait ici pour ces réglages, sans rien montrer
        tk.Label(page, text="Aussi à la voix : le tutoiement (« tutoie-moi », « vouvoie-moi »), la longueur des réponses (« fais des "
                            "réponses plus courtes ») et la ville de la météo (« ma ville est Toulouse »).", bg=PANNEAU, fg=DISCRET,
                 font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 12))
        section("Mode enfant")
        for c in ("deux_voix", "francais"):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Profils")

    def page_aide():
        vider()
        titre("Aide", "Toutes les commandes, rangées par thème. Pour chercher, écrivez un mot dans la case, par exemple : minuteur.")
        recherche = tk.StringVar(racine)
        champ = tk.Entry(page, textvariable=recherche, bg=BORD, fg=TEXTE, insertbackground=TEXTE, relief="flat",
                         font=("Segoe UI", 11), highlightthickness=1, highlightbackground=SURVOL, highlightcolor=accent["c"])
        champ.pack(fill="x", padx=22, pady=(4, 8), ipady=6)
        liste = tk.Frame(page, bg=PANNEAU)
        liste.pack(fill="both", expand=True)

        def remplir(*_):
            for w in liste.winfo_children():
                w.destroy()
            cherche = recherche.get().lower().strip()
            theme = None
            for groupe, commande, detail in AIDE:
                if cherche and cherche not in (groupe + commande + detail).lower():
                    continue
                if groupe != theme:
                    theme = groupe
                    tk.Label(liste, text=groupe.upper(), bg=PANNEAU, fg=accent["c"], font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=22, pady=(12, 3))
                cadre = carte(liste)
                tk.Label(cadre, text=commande, bg=PANNEAU2, fg=TEXTE, font=POLICE, wraplength=px(500), justify="left").pack(anchor="w", padx=12, pady=(6, 0 if detail else 6))
                if detail:
                    tk.Label(cadre, text=detail, bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(500), justify="left").pack(anchor="w", padx=12, pady=(0, 6))
        recherche.trace_add("write", remplir)
        remplir()
        champ.focus_set()

    def page_historique():
        vider()
        titre("Historique", "Vos dernières demandes et les réponses de Jarvis. Tout reste sur ce PC. "
                            "(Ce que Jarvis a retenu est dans Accueil, « Mémoire ».)")
        section("Dernières demandes")
        import jarvis_permissions as permissions
        session = permissions.session_historique()
        echanges = historique(30)          # (1.84 : les 30 dernières suffisent, la page s'ouvre plus vite)
        if not echanges:
            tk.Label(page, text="Rien pour l'instant.", bg=PANNEAU, fg=DISCRET, font=POLICE).pack(anchor="w", padx=22)
        if not echanges or not session or session != permissions.session_historique():
            return
        zone_historique = tk.Frame(page, bg=PANNEAU)
        zone_historique.pack(fill="x")

        def verifier_session():
            if not zone_historique.winfo_exists():
                return
            if session[0] is not permissions._session or permissions._restreint():
                zone_historique.destroy()
                return
            racine.after(200, verifier_session)

        racine.after(200, verifier_session)
        for demande, reponse in echanges:
            cadre = tk.Frame(zone_historique, bg=PANNEAU2)
            cadre.pack(fill="x", padx=12, pady=4)
            tk.Label(cadre, text="Vous : " + demande, bg=PANNEAU2, fg=TEXTE, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=12, pady=(7, 0))
            tk.Label(cadre, text="Jarvis : " + reponse[:400], bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(520), justify="left").pack(anchor="w", padx=12, pady=(1, 7))

    def page_sante():
        vider()
        titre("Santé", "Vérifiez que tout ce dont Jarvis a besoin fonctionne. "
                       "Vous pouvez aussi dire « Jarvis, fais un diagnostic ».")
        section("Diagnostic")
        couleurs = {"ok": "#3ddc84", "attention": "#ffb340", "erreur": "#ff5c5c", "inconnu": DISCRET}
        zone = tk.Frame(page, bg=PANNEAU)
        zone.pack(fill="x")
        cadre = ligne()
        etat = tk.Label(cadre, text="", bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(330), justify="left")
        etat.pack(side="left", padx=12, pady=9)

        en_cours = False

        def lancer():
            nonlocal en_cours
            if en_cours:
                return
            import jarvis_sante
            for w in zone.winfo_children():
                w.destroy()
            etat.configure(text="Vérification en cours…")
            # Les résultats de recherche pointent sur des lignes stables, même
            # pendant la vérification. La fin du diagnostic ne change pas la page.
            champs = {}
            for nom, _ in jarvis_sante.VERIFICATIONS:
                l = carte(zone)
                voyant = tk.Label(l, text="●", bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 12))
                voyant.pack(side="left", padx=(12, 4), pady=7)
                tk.Label(l, text=nom, bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", pady=7)
                info = tk.Label(l, text="En cours…", bg=PANNEAU2, fg=DISCRET, font=POLICE,
                                wraplength=px(260), justify="right")
                info.pack(side="right", padx=12, pady=7)
                champs[nom] = voyant, info
            en_cours = True
            resultat = {}

            def collecte():
                try:
                    resultat["liste"] = jarvis_sante.diagnostic()
                except Exception:
                    resultat["liste"] = []

            try:
                threading.Thread(target=collecte, daemon=True).start()
            except RuntimeError:
                resultat["liste"] = []

            def attendre():
                nonlocal en_cours
                try:
                    if not zone.winfo_exists():
                        return
                except tk.TclError:
                    return
                if "liste" not in resultat:
                    racine.after(250, attendre)
                    return
                en_cours = False
                lignes = {n: (e, detail) for n, e, detail in resultat["liste"]}
                problemes = inconnus = 0
                for nom, (voyant, info) in champs.items():
                    e, detail = lignes.get(nom, ("inconnu", "Vérification indisponible"))
                    aide = jarvis_sante.conseil(nom, e)
                    voyant.configure(fg=couleurs.get(e, DISCRET))
                    info.configure(text=str(detail) + (("\n" + aide) if aide else ""))
                    problemes += e in ("erreur", "attention")
                    inconnus += e not in ("erreur", "attention", "ok")
                phrases = []
                if problemes:
                    phrases.append(f"{problemes} point{'s' if problemes > 1 else ''} à regarder.")
                if inconnus or not champs:
                    phrases.append("Vérification incomplète.")
                etat.configure(text=" ".join(phrases) or "Tout fonctionne.")
            attendre()
        bouton(cadre, "Relancer le diagnostic", lancer, fort=True).pack(side="right", padx=12, pady=5)
        lancer()

    def carte_mode_leger():
        """Mode léger (petits PC) : automatique, toujours ou jamais. Pris en compte sans redémarrage."""
        import json as _json
        fichier = jarvis_config.chemin("mode_leger.json")
        try:
            with open(fichier, encoding="utf-8") as f:
                etat = _json.load(f)
            etat = etat if isinstance(etat, dict) else {}
        except (OSError, ValueError):
            etat = {}
        noms = {"auto": "Automatique", "toujours": "Toujours", "jamais": "Jamais"}
        cadre = ligne()
        gauche = tk.Frame(cadre, bg=PANNEAU2)
        gauche.pack(side="left", padx=12, pady=9)
        tk.Label(gauche, text="Mode léger (pour les PC peu puissants)", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(anchor="w")
        from jarvis_leger import allure_legere
        actif = allure_legere(etat)
        detail = ("En ce moment : activé" + (f" depuis le {etat['depuis']}" if etat.get("depuis") else "") if actif
                  else "En ce moment : désactivé") + (". Activé : l'ancien réacteur, plus économe, et les commandes simples "
                                                       "(son, fenêtres, musique…) partent tout de suite. Désactivé : le "
                                                       "réacteur holographique en 3D. Automatique : Jarvis choisit selon "
                                                       "la puissance du PC.")
        note = tk.Label(gauche, text=detail, bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(330),
                        justify="left")
        note.pack(anchor="w")

        def changer(nom):
            cle = next(k for k, v in noms.items() if v == nom)
            from jarvis_leger import choisir, actif as est_leger
            try:
                resultat = choisir(fichier, cle)
                note.configure(text="Mode léger " + ("activé" if est_leger(resultat) else "désactivé")
                               + ". Le réacteur et les commandes suivent ce choix dans quelques secondes.")
            except OSError:
                note.configure(text="Je n'ai pas pu enregistrer ce choix.")
        choix(cadre, noms.get(etat.get("choix", "auto"), "Automatique"), list(noms.values()), changer).pack(
            side="right", padx=12, pady=4)

    def page_systeme():
        if jarvis_reglages_pages.reserve_aux_adultes(_ui, "Système"):
            return
        vider()
        titre("Système", "Démarrage, sauvegarde et remise à zéro des réglages.")
        section("Démarrage")
        cadre = ligne()
        tk.Label(cadre, text="Lancer Jarvis avec Windows", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        interrupteur(cadre, demarrage_actif(), demarrage_windows).pack(side="right", padx=12)
        section("Contrôle du PC")
        r = next(x for x in REGLAGES if x[0] == "boutons_windows")
        reglage("boutons_windows", r[2], r[3], r[6], "Système")
        section("Vitesse")
        try:
            carte_mode_leger()
        except Exception as erreur:
            print("Réglages (mode léger) :", erreur)
        section("Sauvegarde")
        cadre = ligne()
        tk.Label(cadre, text="Réglages, profils, mémoires, rappels, notes et listes", bg=PANNEAU2, fg=TEXTE, font=POLICE,
                 wraplength=px(300), justify="left").pack(side="left", padx=12, pady=9)

        def faire_sauvegarde():
            try:
                chemin = sauvegarder()
                messagebox.showinfo("Jarvis", "Sauvegarde faite :\n" + chemin, parent=racine)
            except Exception as erreur:
                messagebox.showerror("Jarvis", f"Sauvegarde impossible : {erreur}", parent=racine)

        def faire_restauration():
            chemin = filedialog.askopenfilename(parent=racine, title="Choisir une sauvegarde de Jarvis",
                                                initialdir=DOSSIER_SAUVEGARDES if os.path.isdir(DOSSIER_SAUVEGARDES) else None,
                                                filetypes=[("Sauvegarde de Jarvis", "*.zip")])
            if not chemin:
                return
            if not messagebox.askyesno("Jarvis", "Remettre cette sauvegarde ? Vos réglages, profils, mémoires, rappels et "
                                                 "notes actuels seront remplacés par ceux de la sauvegarde.\n\n"
                                                 "Jarvis redémarrera ensuite.", parent=racine):
                return
            try:
                sauvegarder()                       # par précaution : l'état actuel est gardé avant
                n = restaurer(chemin)
                messagebox.showinfo("Jarvis", f"{n} fichier(s) remis. Jarvis redémarre.", parent=racine)
                racine.destroy()
                jarvis_claude.redemarrer()
            except Exception as erreur:
                messagebox.showerror("Jarvis", f"Restauration impossible : {erreur}", parent=racine)
        boites = tk.Frame(cadre, bg=PANNEAU2)
        boites.pack(side="right", padx=8)
        bouton(boites, "Restaurer…", faire_restauration).pack(side="right", padx=4, pady=5)
        bouton(boites, "Sauvegarder", faire_sauvegarde, fort=True).pack(side="right", padx=4, pady=5)
        tk.Label(page, text="Les sauvegardes vont dans Documents, dossier « Jarvis - sauvegardes ».", bg=PANNEAU,
                 fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=4)
        section("Paramètres par défaut")
        cadre = ligne()
        tk.Label(cadre, text="Tout remettre comme à l'installation", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)

        def remettre():
            if messagebox.askyesno("Jarvis", "Remettre tous les réglages par défaut ?\n\nLes profils, les mémoires, les voix "
                                             "enregistrées, les rappels, les notes et les listes ne sont pas touchés.",
                                   parent=racine):
                par_defaut()
                accent["c"] = ACCENT
                page_systeme()
                messagebox.showinfo("Jarvis", "C'est fait : les réglages sont revenus par défaut.", parent=racine)
        bouton(cadre, "Par défaut…", remettre).pack(side="right", padx=12, pady=5)

    def page_a_propos():
        return jarvis_reglages_pages.page_a_propos(_ui)   # (point 9 : page sortie)

    def page_rapports():
        return jarvis_reglages_pages.page_rapports(_ui)   # (point 9 : page sortie)

    def page_comptes():
        return jarvis_reglages_pages.page_comptes(_ui)   # (point 9 : page sortie)

    def page_soutien():
        import jarvis_soutien_ui                      # 2.14 : chargé seulement quand on ouvre l'onglet (QR code compris)
        return jarvis_soutien_ui.page_soutien(_ui)

    def carte_action(texte, sous, libelle, action, fort):
        """Une carte : un titre, une phrase grise et un bouton à droite."""
        cadre = ligne()
        gauche = tk.Frame(cadre, bg=PANNEAU2)
        gauche.pack(side="left", padx=12, pady=9)
        tk.Label(gauche, text=texte, bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 10), wraplength=px(300),
                 justify="left").pack(anchor="w")
        if sous:
            tk.Label(gauche, text=sous, bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(300),
                     justify="left").pack(anchor="w")
        bouton(cadre, libelle, action, fort=fort).pack(side="right", padx=12, pady=8)

    def obsidian_relie():
        try:
            import jarvis_obsidian
            ob_ = jarvis_obsidian.reglages()
            return bool(ob_["actif"]) and os.path.isdir(ob_["dossier"])
        except Exception:
            return False

    def ouvrir_memoire_obsidian():
        """Ouvre l'accueil de la mémoire dans Obsidian (sans bloquer la fenêtre : la mémoire se met à jour avant)."""
        def tache():
            try:
                import jarvis_obsidian_memoire
                if jarvis_obsidian_memoire.ouvrir() is None:
                    racine.after(0, lambda: messagebox.showinfo(
                        "Jarvis", "La mémoire n'est pas encore dans Obsidian : reliez d'abord votre coffre (bouton « Me guider "
                                  "pas à pas »).", parent=racine))
            except Exception as erreur:
                print("Réglages (ouvrir la mémoire) :", erreur)
        threading.Thread(target=tache, daemon=True).start()

    def bloc_obsidian():
        return jarvis_reglages_pages.bloc_obsidian(_ui)   # (point 9 : page sortie)

    def bloc_retenu():
        section("Ce que Jarvis a retenu")
        try:
            import jarvis_memoire
            invite = jarvis_memoire._invite()
        except Exception as erreur:
            jarvis_memoire, invite = None, False
            print("Réglages (mémoire) :", erreur)
        if invite:                                  # mode invité : la mémoire du foyer ne se montre pas
            tk.Label(page, text="Mode invité : la mémoire n'est pas affichée.", bg=PANNEAU, fg=DISCRET,
                     font=POLICE).pack(anchor="w", padx=22)
        elif jarvis_memoire is not None:
            tk.Label(page, text="Écrivez ici ce que Jarvis doit retenir. Par exemple : les clés du garage sont dans l'entrée.", bg=PANNEAU,
                     fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22)
            cadre = ligne()
            saisie = tk.StringVar(racine)

            def ajouter(*_):
                texte = saisie.get().strip()
                if len(texte.split()) >= 2:
                    jarvis_memoire.retenir(texte)
                    page_memoire()

            bouton(cadre, "Retenir", ajouter).pack(side="right", padx=12, pady=8)
            champ = tk.Entry(cadre, textvariable=saisie, bg=BORD, fg=TEXTE, insertbackground=TEXTE, relief="flat",
                             font=POLICE, highlightthickness=1, highlightbackground=SURVOL, highlightcolor=accent["c"])
            champ.pack(side="left", fill="x", expand=True, padx=12, pady=8, ipady=5)
            champ.bind("<Return>", ajouter)
            faits = jarvis_memoire.tous()
            if not faits:
                tk.Label(page, text="Rien pour l'instant. Dites « Jarvis, retiens que… », ou écrivez-le dans la case.",
                         bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22)

            def oublier(texte):
                jarvis_memoire.oublier_exact(texte)
                page_memoire()

            noms = []
            for f in faits:
                if f["categorie"] not in noms:
                    noms.append(f["categorie"])
            ordre = [nom for nom, _ in jarvis_memoire.ranger([dict(f) for f in faits])]
            for nom in sorted(noms, key=lambda n: ordre.index(n) if n in ordre else len(ordre)):
                du_rang = [f for f in faits if f["categorie"] == nom]
                if not du_rang:
                    continue
                tk.Label(page, text=f"{nom.upper()}  ({len(du_rang)})", bg=PANNEAU, fg=accent["c"],
                         font=("Segoe UI Semibold", 9)).pack(anchor="w", padx=22, pady=(10, 2))
                for f in du_rang:
                    cadre = ligne()
                    bouton(cadre, "Oublier", lambda t=f["texte"]: oublier(t)).pack(side="right", padx=12, pady=6)
                    note = ("   (ancien : Jarvis ne le rappelle plus)" if f["perime"]
                            else "   (retenu par Jarvis de lui-même)" if f["source"] == "jarvis" else "")
                    _texte_souple(tk.Label(cadre, text=f["texte"] + note, wraplength=px(400), justify="left", anchor="w",
                                           bg=PANNEAU2, fg=DISCRET if f["perime"] else TEXTE, font=POLICE))

    def page_memoire():
        vider()
        titre("Mémoire de Jarvis", "Ce que Jarvis retient de vous et de votre famille. Avec Obsidian, sa mémoire devient un "
                                   "vrai cerveau de notes : vous pouvez la lire, la modifier, et voir en graphique comment "
                                   "tout est relié.")
        relie = obsidian_relie()
        vedette = carte_lumineuse("obsidian") if not relie else tk.Frame(ligne(), bg=PANNEAU2)
        if relie:
            vedette.pack(fill="x", padx=12, pady=9)
        tk.Label(vedette, text="Obsidian : le cerveau de Jarvis", bg=PANNEAU2, fg=TEXTE, font=(HUD, 14)).pack(anchor="w")
        tk.Label(vedette, text=("✓ Relié : sa mémoire est rangée dans votre coffre, une note par thème, une par personne ou "
                                "chose qu'il connaît, et un journal de ce qu'il apprend chaque jour."
                                if relie else
                                "Pas encore relié. Obsidian est gratuit : avec lui, vous voyez tout ce que Jarvis sait, vous le "
                                "corrigez en écrivant, et la vue graphique montre la toile de ses souvenirs."),
                 bg=PANNEAU2, fg="#5FBF7F" if relie else TEXTE, font=("Segoe UI Semibold", 10) if relie else POLICE,
                 wraplength=px(470), justify="left").pack(anchor="w", pady=(3, 0))
        suite_obsidian = vedette.winfo_children()[-1]             # 2.23 (n° 124) : le texte suit la largeur de la carte
        vedette.bind("<Configure>", lambda e: suite_obsidian.winfo_exists() and suite_obsidian.configure(wraplength=max(px(300), e.width - px(24))), add="+")
        rv = tk.Frame(vedette, bg=PANNEAU2)
        rv.pack(anchor="w", pady=(10, 0))
        if relie:
            bouton(rv, "Ouvrir sa mémoire dans Obsidian", ouvrir_memoire_obsidian, fort=True).pack(side="left", padx=(0, 8))
        else:
            bouton(rv, "Me guider pas à pas", lambda: __import__("jarvis_guide_obsidian").ouvrir(), fort=True).pack(side="left")
        bloc_obsidian()
        bloc_retenu()

    def page_accueil():
        return jarvis_reglages_pages.page_accueil(_ui)   # (point 9 : page sortie)

    claude_en_cours = {"v": False}

    def page_claude():
        """(Ancien onglet « Claude » : désormais en haut de l'onglet Assistants. Gardé pour les anciens appels.)"""
        ouvrir_assistants()

    def bloc_claude():
        return jarvis_reglages_pages.bloc_claude(_ui)   # (point 9 : page sortie)

    def accord_en_ligne(nom):
        """1.86 : l'accord est demandé au moment de brancher un assistant en ligne (plus de carte « Étape 1 »)."""
        return messagebox.askyesno(
            "Jarvis", f"Brancher {nom} ?\n\nQuand Jarvis lui pose une question, seul le texte de ta question est "
                      f"envoyé par Internet à {nom}. Rien d'autre de ton PC n'est envoyé : ni tes fichiers, ni ta "
                      "mémoire, ni tes mots de passe.\n\nTu es d'accord ?", parent=racine)

    ia_locale_pc = {"analyse": None, "en_cours": False}

    def carte_ia_locale(texte, maj, plus_tard):
        """1.86 : la carte « IA locale » (une IA qui tourne sur le PC, avec Ollama), sous Claude.
        PC trop modeste : un message en rouge à la place du bouton (choix de TonyNio, sans détail)."""
        import jarvis_assistants as ja
        section("IA locale : une IA sur votre PC")
        cl = tk.Frame(ligne(), bg=PANNEAU2)
        cl.pack(fill="x", padx=12, pady=9)
        tk.Label(cl, text="IA locale (sur ce PC)", bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 14)).pack(anchor="w")
        # aussi celles branchées avec l'ancien réglage (Ollama dans « Autres assistants », ou « Autre service » avec une
        # adresse de ce PC, comme LM Studio)
        branchee = [c for c in ja.charger().get("comptes", []) if c.get("fournisseur") == "ollama" or ja.sur_ce_pc(c)]
        if branchee:
            texte(cl, "✓ Reliée à Jarvis : " + ", ".join(
                (c.get("modele") or "modèle choisi automatiquement") + ("" if c.get("actif", True) else " (mise de côté)")
                for c in branchee), fort=True, couleur="#5FBF7F", haut=2)
        texte(cl, "Elle marche sans Internet, gratuitement et sans limite, et rien ne sort de votre PC. En échange, elle "
                  "utilise la mémoire et la puissance de votre PC quand elle répond, et elle ne peut pas chercher sur "
                  "Internet (pas d'actualités). Le guide vous explique tout avant d'installer quoi que ce soit.", haut=4)
        a = ia_locale_pc["analyse"]
        if a is None:
            texte(cl, "Je regarde ce que votre PC permet…", haut=8)
            if not ia_locale_pc["en_cours"]:
                ia_locale_pc["en_cours"] = True

                def travail():
                    try:
                        import jarvis_guide_ia_locale as G
                        ia_locale_pc["analyse"] = G.analyser(existants=[])   # (le matériel suffit ici : rapide)
                    except Exception as erreur:
                        print("Réglages (IA locale) :", erreur)
                        ia_locale_pc["analyse"] = {"possible": True}
                    ia_locale_pc["en_cours"] = False
                    plus_tard(maj)
                threading.Thread(target=travail, daemon=True).start()
            return
        if not a.get("possible") and not branchee:
            tk.Label(cl, text="Votre PC n'a pas une configuration assez puissante pour faire tourner une IA locale.",
                     bg=PANNEAU2, fg="#FF6B72", font=("Segoe UI Semibold", 11), wraplength=px(480),
                     justify="left").pack(anchor="w", pady=(10, 0))
            return
        bouton(cl, "Changer d'IA locale" if branchee else "Connecter mon IA locale",
               lambda: __import__("jarvis_guide_ia_locale").ouvrir(), fort=not branchee).pack(anchor="w", pady=(10, 0))

    assistants_etat = {"fournisseur": None, "message": "", "occupe": False, "avance": False, "cle_visible": False,
                       "cle": "", "nom": "", "adresse": "", "modele": ""}

    def ouvrir_assistants():
        """Clic sur « Assistants » dans le menu : on repart toujours de la première page (la liste des assistants),
        même si un formulaire était resté à moitié rempli. (Les boutons internes redessinent avec page_assistants.)"""
        if not assistants_etat["occupe"]:
            assistants_etat.update(fournisseur=None, message="", cle="", nom="", adresse="", modele="",
                                   avance=False, cle_visible=False)
        page_assistants()

    def page_assistants():
        jarvis_reglages_pages.page_assistants(_ui)   # (point 9 : page sortie)
        barre_retour("Assistants")

    def page_assistance():
        import jarvis_annonces
        import jarvis_rapports
        import jarvis_rapports_ui
        vider()
        titre("Assistance", "Écrire au créateur de Jarvis, et retrouver ici ses réponses et ses annonces. "
                            "Rien ne part sans votre accord.")
        section("Écrire au créateur de Jarvis")
        cadre = ligne()
        bouton(cadre, "Signaler un problème", lambda: jarvis_rapports_ui.ouvrir_message("probleme"),
               fort=True).pack(side="left", padx=12, pady=8)
        bouton(cadre, "Proposer une amélioration", lambda: jarvis_rapports_ui.ouvrir_message("idee")).pack(
            side="left", pady=8)
        numero = jarvis_annonces.mon_numero()
        if numero:
            tk.Label(page, text=f"Votre numéro d'utilisateur : {numero}. C'est un numéro anonyme : il permet au créateur "
                                "de vous répondre ici. Une liaison Discord volontaire associe votre pseudo à ce numéro.", bg=PANNEAU, fg=DISCRET, font=POLICE,
                     wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(4, 0))
        section("Notifications")
        cadre = ligne()
        interrupteur(cadre, jarvis_rapports.valeur("annonces", True),
                     lambda v: jarvis_rapports.regler("annonces", bool(v))).pack(side="right", padx=12)
        _texte_souple(tk.Label(cadre, text="Recevoir les réponses et les annonces du créateur (affichées, dites à voix "
                                           "haute une seule fois, puis gardées ici). Rien n'est envoyé.",
                               wraplength=px(400), justify="left", anchor="w", bg=PANNEAU2, fg=TEXTE, font=POLICE))
        liste = jarvis_annonces.historique()

        def tout_effacer():
            if messagebox.askyesno("Jarvis", "Effacer toutes les notifications gardées sur ce PC ?", parent=racine):
                jarvis_annonces.effacer()
                page_assistance()

        if not liste:
            tk.Label(page, text="Aucune notification pour l'instant. Quand le créateur vous répond ou a quelque chose à "
                                "dire, ça s'affichera ici.", bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520),
                     justify="left").pack(anchor="w", padx=22, pady=8)
        else:
            cadre = ligne()
            bouton(cadre, "Tout effacer", tout_effacer).pack(side="right", padx=12, pady=6)
            tk.Label(cadre, text=f"{len(liste)} notification(s) gardée(s) sur ce PC", bg=PANNEAU2, fg=TEXTE,
                     font=POLICE).pack(side="left", padx=12, pady=8)
            for a in liste:
                cadre = ligne()
                neuf = not a.get("lu")

                def effacer_une(i=a["id"]):
                    jarvis_annonces.effacer(i)
                    page_assistance()
                bouton(cadre, "Effacer", effacer_une).pack(side="right", padx=12, pady=6)
                bloc = tk.Frame(cadre, bg=PANNEAU2)
                bloc.pack(side="left", fill="x", expand=True, padx=12, pady=6)
                tk.Label(bloc, text=(a.get("date") or "") + ("   NOUVEAU" if neuf else ""), bg=PANNEAU2,
                         fg=accent["c"] if neuf else DISCRET, font=("Segoe UI Semibold", 9)).pack(anchor="w")
                _texte_souple(tk.Label(bloc, text=a["texte"], wraplength=px(380), justify="left", anchor="w",
                                       bg=PANNEAU2, fg=TEXTE, font=POLICE))
            jarvis_annonces.marquer_lu()            # les avoir ouvertes suffit : elles ne sont plus « nouvelles »

        bloc_chat()

    def bloc_chat():
        return jarvis_reglages_pages.bloc_chat(_ui)   # (point 9 : page sortie)

    # 1.78 : 8 catégories, chacune réunit d'anciennes pages (leurs noms restent valables pour ouvrir un réglage)
    # 1.84 : 10 catégories rangées en 4 familles ; une page d'accueil ; Assistants IA et Mémoire en tête
    originales = {"Accueil": page_accueil, "Mémoire": page_memoire, "Son": page_son,
                  "Conversation vocale": page_conversation, "Profils": page_profils,
                  "Comptes": page_comptes, "Historique": page_historique, "Rapports": page_rapports,
                  "Apparence": page_apparence, "Alertes": page_alertes, "Système": page_systeme, "Santé": page_sante,
                  "Aide": page_aide, "Assistance": page_assistance, "À propos": page_a_propos,
                  "Soutenir Jarvis": page_soutien}
    # 2.24 (TonyNio) : 8 rubriques. Assistants, Mémoire et Soutenir Jarvis gardent leur page à elles (A_PART), ouverte depuis leur
    # rubrique ; tous les anciens noms ouvrent toujours le bon endroit.
    GROUPES = [("Accueil", ("Accueil", "Assistants", "Mémoire")), ("Voix et son", ("Son", "Conversation vocale")),
               ("Apparence", ("Apparence",)), ("Comptes et maison", ("Comptes",)), ("Personnes", ("Profils",)),
               ("Vie privée", ("Rapports", "Historique")), ("Mon PC", ("Système", "Alertes", "Santé")),
               ("Aide", ("Assistance", "À propos", "Aide", "Soutenir Jarvis"))]
    A_PART = {"Assistants": "Accueil", "Mémoire": "Accueil", "Soutenir Jarvis": "Aide"}      # page à part -> rubrique du menu
    CAT_DE = {sous: sous if sous in A_PART else cat for cat, subs in GROUPES for sous in subs}
    CAT_DE.update({"Claude": "Assistants", "Réacteur": "Apparence", "Conversation vocale bêta": "Voix et son",
                   "Obsidian": "Mémoire"})
    LIBELLES = {"Assistants": "Assistants IA"}         # le nom montré dans le menu (le nom interne ne change pas)
    marques = {}                                   # début de chaque ancienne page dans la page de sa catégorie

    def acces_directs(subs):
        # Cibles calculées après création des pages. Aucun second formulaire.
        barre = tk.Frame(page,bg=PANNEAU)
        barre.pack(fill="x",padx=18,pady=(10,2))
        barre._acces = True                        # (la recherche ne s'arrête pas sur ces boutons)
        def sauter(sous):
            if sous in A_PART:
                aller(sous)
                return
            idx = marques.get(sous,0)
            if idx: defiler_vers(idx)
            else: toile.yview_moveto(0)
        for sous in subs:
            b = tk.Button(barre,text=sous,command=lambda s=sous:sauter(s),
                          bg=PANNEAU2,fg=TEXTE,activebackground=SURVOL,activeforeground=TEXTE,
                          font=("Segoe UI Semibold",9),cursor="hand2",relief="flat",
                          highlightcolor=ACCENT,highlightbackground=BORD,highlightthickness=1,
                          padx=px(7),pady=px(4),takefocus=True)
            b.pack(side="left",padx=3)
            b.bind("<Return>",lambda ev,btn=b:btn.invoke())
        return barre

    def barre_retour(sous):
        """En haut d'une page à part : revenir à sa rubrique d'un clic."""
        enfants = page.winfo_children()
        rubrique = A_PART[sous]
        barre = tk.Frame(page, bg=PANNEAU)
        barre._acces = True
        bouton(barre, "← Accueil" if rubrique == "Accueil" else "← " + rubrique, lambda: ouvrir_rubrique(rubrique)).pack(side="left", padx=4)
        barre.pack(fill="x", padx=18, pady=(10, 0), **({"before": enfants[0]} if enfants else {}))

    def fabrique(subs):
        def f():
            fusion["dans"] = True
            try:
                for i, s in enumerate(subs):
                    fin_masque()
                    fusion["saute"] = i > 0
                    # 2.24 : la première partie commence toujours en haut (une page refaite garde encore ici ses anciens éléments)
                    marques[s] = len(page.winfo_children()) if i else 0
                    originales[s]()
                    if s in A_PART:
                        barre_retour(s)
                    elif i==0 and len(subs)>1 and page.winfo_children():
                        premier = page.winfo_children()[0]
                        barre = acces_directs(subs + tuple(a for a, r_ in A_PART.items() if r_ == CAT_DE[s]))
                        barre.pack_configure(before=premier)
            finally:
                fusion["dans"] = fusion["saute"] = False
        return f
    categories = {cat: fabrique(tuple(s for s in subs if s not in A_PART)) for cat, subs in GROUPES}
    categories.update({"Assistants": ouvrir_assistants, "Mémoire": fabrique(("Mémoire",)), "Soutenir Jarvis": fabrique(("Soutenir Jarvis",))})

    def ouvrir_rubrique(cat):
        """Une rubrique, depuis son début (tuiles de l'Accueil, bouton de retour)."""
        montrer(cat, categories[cat])

    def _envelopper(sous):
        """Une ancienne page qui se rafraîchit elle-même refait toute sa catégorie."""
        orig = originales[sous]

        def w(*a, **k):
            if fusion["dans"]:
                return orig(*a, **k)
            return categories[CAT_DE[sous]]()
        return w
    page_accueil, page_memoire = _envelopper("Accueil"), _envelopper("Mémoire")
    page_son, page_conversation, page_profils = _envelopper("Son"), _envelopper("Conversation vocale"), _envelopper("Profils")
    page_comptes, page_historique, page_rapports = _envelopper("Comptes"), _envelopper("Historique"), _envelopper("Rapports")
    page_apparence, page_alertes, page_systeme = _envelopper("Apparence"), _envelopper("Alertes"), _envelopper("Système")
    page_sante, page_aide, page_assistance = _envelopper("Santé"), _envelopper("Aide"), _envelopper("Assistance")
    page_a_propos = _envelopper("À propos")
    page_soutien = _envelopper("Soutenir Jarvis")
    pages = [(cat, categories[cat]) for cat, _ in GROUPES]
    FAMILLES = {"Voix et son": "PERSONNALISER", "Comptes et maison": "LE FOYER", "Mon PC": "SYSTÈME ET AIDE"}
    DEBUTS_FAMILLE = tuple(FAMILLES)
    onglets = {}

    # une icône Windows (police Segoe MDL2 Assets) devant chaque rubrique
    icones = {"Apparence": "", "Son": "", "Alertes": "", "Profils": "", "Aide": "",
              "Historique": "", "Santé": "", "Système": "", "À propos": "", "Rapports": "\ue939",
              "Comptes": "\ue715", "Assistance": "\ue8f2", "Claude": "\ue8bd", "Assistants": "\ue774", "Conversation vocale": "\ue720"}

    icones["Réacteur"] = ""
    icones.update({"Voix et son": icones["Son"], "Personnes": icones["Profils"], "Vie privée": icones["Historique"],
                   "Mon PC": icones["Système"], "Comptes et maison": icones["Comptes"]})

    icones.update({"Accueil": "\ue80f", "Mémoire": "\ue8f1"})
    courant = {"nom": None, "f": None}

    def dessin_claude(c, fond):
        """Le logo de Claude : une étoile de rayons de longueurs inégales, en orange Anthropic."""
        c.delete("all")
        longueurs = (10.5, 6.5, 9, 7, 10.5, 6, 9.5, 7, 10, 6.5, 9, 7)

        def dessin(sf, k):
            pg = __import__("pygame")
            cx_ = cy_ = px(12) * k
            for i_, lg in enumerate(longueurs):
                ang = i_ * 2 * math.pi / len(longueurs) - math.pi / 2 + 0.12
                a_ = (cx_ + px(2.2) * k * math.cos(ang), cy_ + px(2.2) * k * math.sin(ang))
                b_ = (cx_ + px(lg) * k * math.cos(ang), cy_ + px(lg) * k * math.sin(ang))
                pg.draw.line(sf, (217, 119, 87), a_, b_, int(px(2.6) * k))
                pg.draw.circle(sf, (217, 119, 87), b_, int(px(1.3) * k))
        c.create_image(0, 0, anchor="nw", image=_image_aa(px(24), px(24), fond, dessin, ("claude", fond)))

    teintes_icones = dict(zip((nom for nom,_ in GROUPES), (
        "#58cfff","#43efcf","#ff8acb","#d797ff","#ffb456","#54efad","#7ca9ff","#58deff")))

    def icone_prisme(n, fond):
        ton = _rgb(teintes_icones.get(n, ACCENT))
        taille = px(23 if PETIT else 26)
        def dessin(sf,k):
            import pygame as pg
            bord = taille*k
            for i in range(3):
                c = _melange_ent(_rgb(fond),ton,(.56,.16,.22)[i])
                pg.draw.rect(sf,c,(i*k,i*k,bord-2*i*k,bord-2*i*k),border_radius=bord//3)
            for y in range(2*k,bord//2):
                force=.36*(1-y/(bord/2))
                x=max(3*k,bord//4-y//2)
                pg.draw.line(sf,_melange_ent(_melange_ent(_rgb(fond),ton,.22),ton,force),
                             (x,y),(bord-x-1,y))
            # Reflets biseautés, calculés une seule fois par couleur et taille.
            clair = _melange_ent(ton, (245, 253, 255), .66)
            pg.draw.line(sf, clair, (bord//3, k), (2*bord//3, k), k)
            pg.draw.line(sf, _melange_ent(ton, _rgb(fond), .3),
                         (bord//3, bord-2*k), (2*bord//3, bord-2*k), k)
            pg.draw.circle(sf, clair, (int(.79*bord),int(.2*bord)), k)
            pg.draw.circle(sf, (255,255,255), (int(.79*bord),int(.2*bord)), max(1,k//2))
        return _image_aa(taille,taille,fond,dessin,("prisme",n,fond,taille))

    def style_ligne(n, actif, survole=False):
        ligne_menu, _, ic, lib = onglets[n]
        w, h = max(ligne_menu.winfo_width(), px(168)), max(ligne_menu.winfo_height(), HL)
        # Les entrées inchangées gardent leur image et leurs couleurs.
        cle_style = (actif, survole, w, h, FOND, PANNEAU2, TEXTE, DISCRET, accent["c"], theme_pose["nom"])
        if getattr(ligne_menu, "_style_prisme", None) == cle_style:
            return
        fond = _hex(_melange(_rgb(PANNEAU2), _rgb(accent["c"]), 0.20)) if actif else (PANNEAU2 if survole else FOND)
        ligne_menu.delete("pilule")
        if actif or survole:
            contour_p = _hex(_melange(_rgb(fond), _rgb(accent["c"]), 0.55))

            def dessin(sf, k):
                # 1.84 : la rubrique choisie est une plaque de verre éclairée par la gauche, avec un trait lumineux
                pg = __import__("pygame")
                acc_ = _rgb(accent["c"])
                pg.draw.rect(sf, _rgb(fond), (px(2) * k, px(2) * k, (w - px(4)) * k, (h - px(4)) * k), border_radius=px(10) * k)
                if actif:
                    larg_ = (w - px(4)) * k
                    for xx in range(int(larg_ * 0.6)):           # la lumière du trait se diffuse dans la plaque
                        f_ = (1 - xx / (larg_ * 0.6)) ** 2
                        pg.draw.line(sf, _melange_ent(_rgb(fond), acc_, 0.22 * f_), (px(2) * k + xx, px(6) * k),
                                     (px(2) * k + xx, (h - px(6)) * k))
                    pg.draw.rect(sf, _rgb(contour_p), (px(2) * k, px(2) * k, (w - px(4)) * k, (h - px(4)) * k),
                                 width=max(1, k), border_radius=px(10) * k)
                    pg.draw.line(sf, _melange_ent(acc_, (255, 255, 255), 0.3), (px(7) * k, px(10) * k), (px(7) * k, (h - px(10)) * k), px(3) * k)
                    x, y, d = (w - px(12))*k, h*k//2, px(3)*k
                    pg.draw.lines(sf, acc_, False, [(x-d,y-d),(x,y),(x-d,y+d)], max(1,k))
            img = _image_aa(w, h, FOND, dessin, ("pilule4", w, h, actif, fond, FOND, accent["c"]))
            ligne_menu.create_image(0, 0, anchor="nw", image=img, tags="pilule")
            ligne_menu.tag_lower("pilule")
        ic.configure(bg=fond)
        lib.configure(bg=fond, fg=TEXTE if actif else DISCRET)
        if getattr(lib, "_pastille", None) is not None:       # le « (bêta) » rouge suit le fond de la ligne
            lib._pastille.configure(bg=fond)
        if n == "Claude":
            dessin_claude(ic, fond)
        else:
            ic._prisme = icone_prisme(n,fond)
            ic.configure(image=ic._prisme, compound="center", width=px(26), height=px(26),
                         fg=teintes_icones.get(n,ACCENT), bd=0, padx=0,pady=0)

        ligne_menu._style_prisme = cle_style

    def rubrique_de(nom):
        """La ligne du menu à éclairer : une page à part éclaire sa rubrique."""
        return A_PART.get(nom, nom)

    def voir_onglet(nom):
        """Si la colonne défile, l'onglet choisi est ramené dans la partie visible."""
        nom = rubrique_de(nom)
        try:
            vue = menu_toile.winfo_height()
            total = menu.winfo_reqheight()
            if vue < px(50) or total <= vue:
                return
            ligne = onglets[nom][0]
            y1 = ligne.winfo_y()
            y2 = y1 + ligne.winfo_height()
            haut = menu_toile.canvasy(0)
            if y1 < haut:
                menu_toile.yview_moveto(max(0.0, (y1 - px(4)) / total))
            elif y2 > haut + vue:
                menu_toile.yview_moveto(min(1.0, (y2 - vue + px(4)) / total))
        except Exception:
            pass

    # fluidité (1.82) : une page déjà construite est gardée ; y revenir est immédiat (Windows met plus d'une seconde
    # à créer les centaines d'éléments d'une grande page comme Aide). Elle est reconstruite si un réglage, le thème ou
    # le mode a changé depuis, ou au bout de 90 s (pour que les informations affichées restent à jour).
    pages_gardees = {}

    profil_erreur = {"e": None}

    def profil_montre():
        """(mode enfant ou invité, profil en cours). Dans le doute : mode restreint."""
        try:
            import jarvis_enfant
            return bool(jarvis_enfant.actif() or jarvis_extras.invite()), jarvis_profils.actif()
        except Exception as erreur:
            if type(erreur).__name__ != profil_erreur["e"]:           # noté une fois, pas à chaque vérification
                profil_erreur["e"] = type(erreur).__name__
                print("Réglages (profil) :", profil_erreur["e"])
            return True, None
    profil_vu = {"p": profil_montre()}

    def suivre_profil():
        """2.24 : la personne change, ou le mode enfant ou invité s'allume : les pages déjà faites sont jetées, celle à l'écran refaite."""
        nouveau = profil_montre()
        if nouveau == profil_vu["p"]:
            return
        profil_vu["p"] = nouveau
        for n in [n for n in pages_gardees if n != courant["nom"]]:
            try:
                pages_gardees.pop(n)["f"].destroy()
            except tk.TclError:
                pass
        if courant["nom"]:
            montrer(courant["nom"], courant["f"])

    def veiller_profil():
        """Sa propre minuterie : l'animation ralentit sur un PC chargé, pas la fermeture d'une page réservée aux adultes."""
        try:
            suivre_profil()
        except Exception as erreur:
            print("Réglages (profil) :", type(erreur).__name__)
        racine.after(500, veiller_profil)
    racine.after(500, veiller_profil)

    def signature_pages():
        def date(ch):
            try:
                return os.path.getmtime(ch)
            except OSError:
                return 0
        try:                       # 1.84 : l'Accueil montre Gemini et Obsidian : leur état change -> la page est refaite
            import jarvis_assistants as ja_s
            import jarvis_obsidian as jo_s
            autres = (date(ja_s.FICHIER), date(jo_s.FICHIER))
        except Exception:
            autres = ()
        return (date(FICHIER), date(jarvis_config.chemin("config.json")), theme_pose["nom"], mode_avance(), profil_montre()) + autres

    def montrer(nom, fonction):
        nonlocal page
        ancien = courant["nom"]
        courant.update(nom=nom, f=fonction)
        placer_apercu()
        for n in onglets:
            style_ligne(n, n == rubrique_de(nom))
        profil_vu["p"] = profil_montre()                         # la page qui se dessine est celle de cette personne
        sig = signature_pages()
        if nom != ancien and ancien not in categories and ancien in pages_gardees:
            # une page de passage (résultats de recherche) n'est jamais gardée
            try:
                ancienne = pages_gardees.pop(ancien)["f"]
                toile.after_idle(lambda f_=ancienne: f_.winfo_exists() and f_.destroy())
            except Exception:
                pass
        gardee = pages_gardees.get(nom)
        if nom != ancien and gardee and gardee["sig"] == sig and time.time() - gardee["t"] < 90:
            try:
                if gardee["f"].winfo_exists():
                    page = gardee["f"]
                    toile.itemconfigure(fenetre_page, window=page)
                    toile.coords(fenetre_page, 0, 0)
                    toile.yview_moveto(0)
                    racine.update_idletasks()
                    toile.configure(scrollregion=toile.bbox("all"))
                    voir_onglet(nom)
                    return
            except tk.TclError:
                pass
        if nom != ancien:                  # chaque catégorie a son propre cadre
            if gardee and gardee["f"].winfo_exists():
                nouvelle = gardee["f"]
            else:
                nouvelle = tk.Frame(toile, bg=PANNEAU)
                nouvelle.bind("<Configure>", lambda e: toile.configure(scrollregion=toile.bbox("all")))
            page = nouvelle
            toile.itemconfigure(fenetre_page, window=page)
            toile.yview_moveto(0)
        pages_gardees[nom] = {"f": page, "sig": sig, "t": time.time()}
        # la page se construit hors de vue, se met à sa taille, puis revient d'un coup (rien ne se déforme à l'écran)
        toile.coords(fenetre_page, -30000, 0)
        t0_ = time.perf_counter()
        try:
            fonction()
            t1_ = time.perf_counter()
            fin_masque()
            ajuster_lignes()
            t2_ = time.perf_counter()
            racine.update_idletasks()
            t3_ = time.perf_counter()
            voir_onglet(nom)
        finally:
            toile.coords(fenetre_page, 0, 0)
        if os.environ.get("JARVIS_MESURE_REGLAGES"):
            print(f"MESURE {nom} : page {1000 * (t1_ - t0_):.0f} ms, ajustement {1000 * (t2_ - t1_):.0f} ms, "
                  f"affichage {1000 * (t3_ - t2_):.0f} ms, {len(page.winfo_children())} éléments", flush=True)
    def defiler_vers(idx):
        try:
            racine.update_idletasks()
            enfants = page.winfo_children()
            if 0 < idx < len(enfants):
                toile.yview_moveto(max(0.0, (enfants[idx].winfo_y() - px(8)) / max(1, page.winfo_height())))
        except Exception:
            pass

    def _tous_les_widgets(parent):
        for w in parent.winfo_children():
            yield w
            yield from _tous_les_widgets(w)

    def clignoter(w):
        """Le réglage trouvé s'allume trois fois, pour qu'on le repère tout de suite."""
        try:
            normal = w.cget("bg")
            vif = _hex(_melange(_rgb(PANNEAU2), _rgb(ACCENT), 0.45))
        except Exception:
            return

        def pas(i):
            try:
                if w.winfo_exists():
                    w.configure(bg=vif if i % 2 == 0 and i < 6 else normal)
                    if i < 6:
                        racine.after(260, lambda: pas(i + 1))
            except tk.TclError:
                pass
        pas(0)

    def _libelle_trouve(voulu, debut):
        exact = approx = None
        for w in _tous_les_widgets(page):
            if w.winfo_class() != "Label":
                continue
            lu = _sans_accents(w.cget("text")).strip()
            if not lu:
                continue
            if lu == voulu:
                return w
            if approx is None and len(debut) >= 8 and lu.startswith(debut):
                approx = w
        return exact or approx

    def _ouvrir_la_section(voulu, debut):
        """Le réglage est dans une section repliée (ou réservée au mode Avancé) : on l'ouvre jusqu'à le trouver."""
        a_remettre_en_essentiel = False
        try:
            for tentative in (0, 1):
                noms = [w._groupe for w in _tous_les_widgets(page) if getattr(w, "_groupe", None)
                        and not plies["ouverts"].get(w._groupe)]
                for nom in noms:
                    plies["ouverts"][nom] = True
                    rafraichir_apparence()
                    racine.update_idletasks()
                    cible = _libelle_trouve(voulu, debut)
                    if cible is not None:
                        return cible
                    plies["ouverts"][nom] = False
                if tentative == 0 and not mode_avance():
                    basculer_mode()                # c'est peut-être un réglage « avancé » : on affiche tout
                    a_remettre_en_essentiel = True
                    racine.update_idletasks()
                else:
                    break
            if a_remettre_en_essentiel:
                basculer_mode()
            rafraichir_apparence()
        except Exception:
            pass
        return None

    def cibler(texte):
        """Descend jusqu'au réglage cherché (son libellé exact, sinon son début) et le fait clignoter."""
        try:
            racine.update_idletasks()
            voulu = _sans_accents(texte).strip()
            debut = re.split(r"[:,]", voulu)[0].strip()
            cible = _libelle_trouve(voulu, debut)
            if cible is None and courant["nom"] == "Apparence":
                cible = _ouvrir_la_section(voulu, debut)
                racine.update_idletasks()
            if cible is None:
                return False
            mettre_en_vue(cible)
            clignoter(cible)
            return True
        except Exception:
            return False

    def mettre_en_vue(w):
        y = w.winfo_rooty() - page.winfo_rooty()
        toile.yview_moveto(min(1.0, max(0.0, (y - px(70)) / max(1, page.winfo_height()))))

    def _zone(sous, section_):
        """(titre de la section, éléments de cette section) dans la partie « sous » de la page affichée. Sans section : toute la partie."""
        enfants = page.winfo_children()
        debut_ = marques.get(sous, 0)
        fin_ = min([m for s, m in marques.items() if CAT_DE.get(s) == CAT_DE.get(sous) and m > debut_], default=len(enfants))
        enfants = [w for w in enfants[debut_:fin_] if not getattr(w, "_acces", False)]
        if not section_:
            return None, enfants
        nom_de = lambda w: getattr(w, "_section", None) or getattr(w, "_groupe", None)
        i = next((i for i, w in enumerate(enfants) if nom_de(w) == section_), None)
        if i is None:
            return None, []
        j = next((j for j in range(i + 1, len(enfants)) if nom_de(enfants[j])), len(enfants))
        return enfants[i], enfants[i + 1:j]

    def _texte_montre(w):
        return " ".join(_sans_accents(w.cget("text")).strip("✓✖⏳⏸←▾▸ \n").split())

    def _element(elements, libelle):
        """L'élément qui porte ce libellé (exact, sinon son début) : un texte, un bouton ou une case."""
        voulu, approche = _sans_accents(libelle).strip(), None
        for w in (x for e in elements for x in (e, *_tous_les_widgets(e))):
            if w.winfo_class() == "Canvas":            # un bouton dessiné (page du soutien) : son texte est dans le dessin
                lu = next((" ".join(_sans_accents(w.itemcget(i, "text")).split()) for i in w.find_all() if w.type(i) == "text"), "")
            elif w.winfo_class() in ("Label", "Button", "Checkbutton"):
                lu = _texte_montre(w)
            else:
                continue
            if lu == voulu:
                return w
            if approche is None and len(voulu) >= 8 and lu.startswith(voulu):
                approche = w
        return approche

    def reveler(sous, texte):
        """2.24 : descend au réglage d'un résultat de recherche ; ouvre d'abord ce qui le cache (mode Essentiel, section repliée,
        autres assistants, filtre de l'aide). Faux si sa destination n'est pas connue."""
        section_, libelle = destination(texte, sous)
        if section_ is None:
            return False
        try:
            if section_ in AVANCEES and not mode_avance():
                basculer_mode()
            racine.update_idletasks()
            tete, elements = _zone(sous, section_)
            if tete is not None and getattr(tete, "_groupe", None) and not plies["ouverts"].get(section_):
                plies["ouverts"][section_] = True
                rafraichir_apparence()
                tete, elements = _zone(sous, section_)
            if courant["nom"] == "Assistants" and (section_ in SECTIONS_AUTRES) != bool(assistants_etat.get("vue_autres")):
                assistants_etat.update(vue_autres=section_ in SECTIONS_AUTRES, fournisseur=None, payants_ouverts=True)
                page_assistants()
                racine.update_idletasks()
                tete, elements = _zone(sous, section_)
            w = _element(elements, libelle) if libelle else tete
            if w is None and sous == "Aide":           # un mot resté dans la case de l'aide cachait cette commande
                montrer(courant["nom"], courant["f"])
                tete, elements = _zone(sous, section_)
                w = _element(elements, libelle)
            w = w or tete
            if w is None:
                return False
            racine.update_idletasks()
            mettre_en_vue(w)
            clignoter(w if w.winfo_class() != "Frame" else w.winfo_children()[1])

            def verifier_vue():                        # les textes longs se replient après coup : on se recale si besoin
                try:
                    y = w.winfo_rooty() - toile.winfo_rooty()
                    if not 0 <= y <= toile.winfo_height() - px(20):
                        mettre_en_vue(w)
                except tk.TclError:
                    pass
            racine.after(300, verifier_vue)
            return True
        except Exception as erreur:
            print("Réglages (recherche) :", type(erreur).__name__, erreur)
            return False

    def aller(sous, texte=None):
        """Ouvre la catégorie d'un réglage (ancien nom de page accepté) et descend jusqu'à lui."""
        cat = CAT_DE.get(sous, sous)
        if cat not in categories:
            return

        def descendre():
            if texte and (reveler(sous, texte) or cibler(texte)):
                return
            if marques.get(sous):
                defiler_vers(marques[sous])
        montrer(cat, categories[cat])
        _fenetre["montree"] = (time.time(), cat)       # 2.16 : la rubrique est vraiment affichée (voir attendre_page)
        racine.after(60, descendre)

    # --- Recherche : un mot (ou plusieurs) et on trouve où le réglage se cache ---
    def _sans_accents(t):
        import unicodedata
        return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")

    EXTRAS = EXTRAS_RECHERCHE                 # 2.20 : la liste est au niveau du module, complétée

    def resultats_recherche(requete):
        """2.20 : pages, réglages, sections, mots-clés, aide ; 2.24 : tous les textes des pages, sauf les pages fermées à ce profil."""
        fermees = PAGES_ADULTES if profil_montre()[0] else ()

        def permis(texte, sous):
            if sous in fermees:
                return False
            return not (fermees and sous == "Mémoire" and destination(texte, sous)[0] == "Réglages d'Obsidian")
        index = [x for x in index_des_reglages(GROUPES) if permis(*x)]
        return chercher_reglages(requete, index, [f for f in fiches_des_pages()[0] if permis(f.texte, f.page)])

    def page_recherche(requete):
        vider()
        titre("Recherche", "Résultats pour « " + requete + " »")
        trouves = resultats_recherche(requete)   # 2.20 : pluriels et fautes de frappe tolérés
        if not trouves:
            tk.Label(page, text="Rien trouvé. Essaie un autre mot : micro, thème, mail, mise à jour, rapport…", bg=PANNEAU,
                     fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=10)
            return

        def montrer_suite(debut_):
            """2.24 : 30 résultats à la fois, et un bouton pour les suivants : aucun n'est perdu."""
            for texte, sous in trouves[debut_:debut_ + 30]:
                cadre = ligne()
                nom_ = tk.Label(cadre, text=texte if len(texte) < 120 else texte[:117] + "…", bg=PANNEAU2, fg=TEXTE, font=POLICE,
                                wraplength=px(330), justify="left", anchor="w")
                nom_.pack(side="left", padx=12, pady=8)
                nom_.bind("<Button-1>", lambda e, s=sous, x=texte: aller(s, x))
                bouton(cadre, "Ouvrir", lambda s=sous, x=texte: aller(s, x)).pack(side="right", padx=10, pady=4)
                rubrique = CAT_DE.get(sous, sous)
                tk.Label(cadre, text=LIBELLES.get(rubrique, rubrique), bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9)).pack(side="right", padx=6)
            reste = len(trouves) - debut_ - 30
            if reste > 0:
                bas = tk.Frame(page, bg=PANNEAU)
                bas.pack(fill="x", padx=18, pady=(6, 14))

                def suite():
                    bas.destroy()
                    montrer_suite(debut_ + 30)
                    ajuster_lignes()
                bouton(bas, "Voir les résultats suivants (%d)" % reste, suite, fort=True).pack(side="left", padx=4)
        montrer_suite(0)

    MARQUE_RECHERCHE = "Rechercher un réglage…"
    recherche_var = tk.StringVar(racine, value=MARQUE_RECHERCHE)
    avant_recherche = {"nom": None, "id": None}
    cadre_recherche = tk.Frame(menu, bg=FOND)
    cadre_recherche.pack(fill="x", padx=px(6), pady=(px(4), px(8)))
    champ_recherche = tk.Entry(cadre_recherche, textvariable=recherche_var, bg=PANNEAU2, fg=DISCRET, insertbackground=TEXTE,
                               relief="flat", font=("Segoe UI", 9), highlightthickness=1, highlightbackground=BORD,
                               highlightcolor=ACCENT)
    loupe = tk.Label(cadre_recherche, text="\ue721", font=("Segoe MDL2 Assets", 10),
                     bg=PANNEAU2, fg=ACCENT, cursor="hand2", padx=px(3))
    loupe.pack(side="left", fill="y")
    loupe.bind("<Button-1>", lambda e: champ_recherche.focus_set())
    champ_recherche.pack(side="left", expand=True, fill="x", ipady=px(5))

    def lancer_recherche():
        avant_recherche["id"] = None
        q = recherche_var.get().strip()
        if not q or q == MARQUE_RECHERCHE:
            if courant["nom"] == "Recherche" and avant_recherche["nom"] in categories:
                montrer(avant_recherche["nom"], categories[avant_recherche["nom"]])
            return
        if courant["nom"] != "Recherche":
            avant_recherche["nom"] = courant["nom"]
        montrer("Recherche", lambda: page_recherche(q))

    def recherche_changee(*_):
        if avant_recherche["id"] is not None:
            try:
                racine.after_cancel(avant_recherche["id"])
            except Exception:
                pass
        if recherche_var.get() != MARQUE_RECHERCHE:
            avant_recherche["id"] = racine.after(300, lancer_recherche)

    def recherche_prise(_e=None):
        if recherche_var.get() == MARQUE_RECHERCHE:
            recherche_var.set("")
        champ_recherche.configure(fg=TEXTE)

    def recherche_perdue(_e=None):
        if not recherche_var.get().strip():
            recherche_var.set(MARQUE_RECHERCHE)
            champ_recherche.configure(fg=DISCRET)

    def recherche_vidée(_e=None):
        recherche_var.set("")
        lancer_recherche()
        racine.focus_set()
    recherche_var.trace_add("write", recherche_changee)
    champ_recherche.bind("<FocusIn>", recherche_prise)
    champ_recherche.bind("<FocusOut>", recherche_perdue)
    champ_recherche.bind("<Escape>", recherche_vidée)
    champ_recherche.bind("<Return>", lambda e: lancer_recherche())      # 2.24 : revenir aux résultats du mot resté dans la case

    def acces_recherche(e):
        if e.widget.winfo_class() in ("Entry", "Text", "TEntry", "TCombobox", "Spinbox", "TSpinbox"):
            return
        champ_recherche.focus_set()
        champ_recherche.selection_range(0, "end")
        return "break"
    racine.bind("<KeyPress-slash>", acces_recherche, add="+")

    # petit écran : les lignes du menu sont plus basses, pour que « Mode : Essentiel / Avancé » reste visible sans défiler
    PETIT = int(racine.winfo_screenheight() * 0.82) < px(640)
    HL = px(28) if PETIT else px(33)       # (1.84 : petit écran : lignes basses et pas de titres de familles)
    for nom, fonction in pages:
        if nom in DEBUTS_FAMILLE and not PETIT:
            tk.Label(menu, text=FAMILLES[nom], bg=FOND, fg=DISCRET, font=(HUD, 8), anchor="w",
                     justify="left", wraplength=px(150)).pack(fill="x", padx=px(14), pady=(px(7), px(1)))
        # au clavier : Tab ou Haut/Bas d'une rubrique à l'autre (contour de la couleur d'accent), Entrée ou Espace l'ouvre
        ligne_menu = tk.Canvas(menu, bg=FOND, width=px(168), height=HL, highlightthickness=2, cursor="hand2",
                               takefocus=1, highlightbackground=FOND, highlightcolor=ACCENT)
        if nom == "Claude":
            ic = tk.Canvas(ligne_menu, width=px(24), height=px(24), bg=FOND, highlightthickness=0, cursor="hand2")
        else:
            ic = tk.Label(ligne_menu, text=icones.get(nom, ""), bg=FOND, fg=DISCRET, font=("Segoe MDL2 Assets", 12), width=2)
        if len(LIBELLES.get(nom, nom)) > 14:            # un nom long passe sur deux lignes, plus petit
            premier, _, reste = nom.partition(" ")
            lib = tk.Label(ligne_menu, text=premier + "\n" + reste, anchor="w", justify="left", bg=FOND, fg=DISCRET,
                           font=("Segoe UI", 9), width=11)
            # Le nombre de pixels nécessaire à deux lignes varie avec la police et le zoom.
            # Seule cette entrée grandit sur un écran peu haut, sans réduire la taille du texte.
            hauteur_nom = lib.winfo_reqheight()
        else:
            lib = tk.Label(ligne_menu, text=LIBELLES.get(nom, nom), anchor="w", bg=FOND, fg=DISCRET, font=("Segoe UI", 11), width=11)
            hauteur_nom = px(24)
        hauteur_ligne = max(HL, hauteur_nom + px(2))
        if hauteur_ligne != HL:
            ligne_menu.configure(height=hauteur_ligne)
        centre_ligne = hauteur_ligne // 2
        ligne_menu.create_window(px(30), centre_ligne, window=ic)
        ligne_menu.create_window(px(52), centre_ligne, window=lib, anchor="w", width=px(108), height=hauteur_nom)
        for w in (ligne_menu, ic, lib):
            w.bind("<Button-1>", lambda e, n=nom, f=fonction: montrer(n, f))
            w.bind("<Enter>", lambda e, n=nom: rubrique_de(courant["nom"]) != n and style_ligne(n, False, True))
            w.bind("<Leave>", lambda e, n=nom: rubrique_de(courant["nom"]) != n and style_ligne(n, False, False))
        ligne_menu.pack(fill="x", pady=px(1))
        onglets[nom] = (ligne_menu, None, ic, lib)
        ligne_menu.bind("<Return>", lambda e, n=nom, f=fonction: montrer(n, f))
        ligne_menu.bind("<space>", lambda e, n=nom, f=fonction: montrer(n, f))
        ligne_menu.bind("<FocusIn>", lambda e, n=nom: voir_onglet(n))
        ligne_menu.bind("<Down>", lambda e: (e.widget.tk_focusNext().focus_set(), "break")[1])
        ligne_menu.bind("<Up>", lambda e: (e.widget.tk_focusPrev().focus_set(), "break")[1])

    # --- Essentiel / Avancé : en haut à droite de la fenêtre (1.84 : le menu tient en entier, sans défiler) ---
    bloc_mode = tk.Frame(entete, bg=FOND, cursor="hand2")
    bloc_mode.place(relx=1.0, x=-px(26), y=px(18), anchor="ne")
    etiquette_mode = tk.Label(bloc_mode, text="", bg=FOND, fg=TEXTE, font=(HUD, 10), cursor="hand2", anchor="e")
    etiquette_mode.pack(anchor="e")
    aide_mode = tk.Label(bloc_mode, text="", bg=FOND, fg=DISCRET, font=("Segoe UI", 8), justify="right",
                         anchor="e", cursor="hand2")
    aide_mode.pack(anchor="e")

    def texte_mode():
        if mode_avance():
            etiquette_mode.configure(text="Mode : Avancé")
            aide_mode.configure(text="Tous les réglages sont affichés. Cliquez pour simplifier.")
        else:
            etiquette_mode.configure(text="Mode : Essentiel")
            aide_mode.configure(text="Seuls les réglages utiles sont affichés. Cliquez pour tout voir.")

    def basculer_mode(_e=None):
        donnees = _lire()
        donnees["mode_avance"] = not mode_avance()
        _ecrire(donnees)
        texte_mode()
        if courant["nom"]:
            place = toile.yview()[0]
            montrer(courant["nom"], courant["f"])
            racine.update_idletasks()
            toile.yview_moveto(place)
    texte_mode()
    etiquette_mode.bind("<Button-1>", basculer_mode)
    aide_mode.bind("<Button-1>", basculer_mode)
    bloc_mode.bind("<Button-1>", basculer_mode)
    for _w in (etiquette_mode, aide_mode):
        _w.bind("<Enter>", lambda e: etiquette_mode.configure(fg=accent["c"]), add="+")
        _w.bind("<Leave>", lambda e: etiquette_mode.configure(fg=TEXTE), add="+")

    # --- Le thème du réacteur change : toute la fenêtre prend les nouvelles couleurs ---
    OPTIONS_COULEUR = ("bg", "fg", "highlightbackground", "highlightcolor", "activebackground", "activeforeground",
                       "troughcolor", "insertbackground")

    def recolorer(widget, table):
        for o in OPTIONS_COULEUR:
            try:
                v = str(widget.cget(o)).lower()
            except Exception:
                continue
            if v in table:
                try:
                    widget.configure(**{o: table[v]})
                except Exception:
                    pass
        for enfant in widget.winfo_children():
            recolorer(enfant, table)

    def suivre():
        """Vrai si les couleurs de la fenêtre viennent de changer."""
        nom = _nom_theme()
        if nom == theme_pose["nom"]:
            return False
        avant = _couleurs_ui()
        _poser_theme(nom)
        theme_pose["nom"] = nom
        apres = _couleurs_ui()
        jarvis_theme_fenetre.habiller(racine, apres)
        table = {avant[k].lower(): apres[k] for k in NOMS_COULEURS if avant[k].lower() != apres[k].lower()}
        accent["c"] = ACCENT
        racine.configure(bg=FOND)
        recolorer(racine, table)
        if courant["nom"]:
            place = toile.yview()[0]
            montrer(courant["nom"], courant["f"])
            racine.update_idletasks()
            toile.yview_moveto(place)
        return True

    # --- Animation : ligne lumineuse de l'en-tête et aperçu du réacteur ---
    debut = time.time()
    tic = {"n": 0}

    lueur = {"gemini_absent": False, "obsidian_absent": False, "cartes": [], "menu": False, "etait": False}

    def carte_lumineuse(genre="gemini"):
        """Cadre dont le contour est parcouru par une lumière douce (même effet que le réacteur), tant que ce qu'il
        propose n'est pas fait (genre « gemini » : Gemini pas connecté ; « obsidian » : Obsidian pas relié).
        Renvoie le cadre intérieur, déjà placé dans la page."""
        cv = tk.Canvas(page, bg=PANNEAU, highlightthickness=0, height=px(60))
        cv.pack(fill="x", padx=px(10), pady=px(6))
        inner = tk.Frame(cv, bg=PANNEAU2)
        fen = cv.create_window(px(5), px(5), window=inner, anchor="nw")
        etat = {"cv": cv, "segs": [], "dim": (0, 0), "genre": genre}
        lueur["cartes"].append(etat)

        def refaire(w, h):
            if etat["dim"] == (w, h) and etat["segs"]:
                return
            for s in etat["segs"]:
                cv.delete(s)
            etat["segs"] = []
            etat["teintes"] = {}
            etat["dim"] = (w, h)
            x0, y0, x1, y1 = 2, 2, w - 3, h - 3
            cote = [x1 - x0, y1 - y0, x1 - x0, y1 - y0]
            per = float(sum(cote))

            def pt(s):
                s = s % per
                if s < cote[0]:
                    return x0 + s, y0
                s -= cote[0]
                if s < cote[1]:
                    return x1, y0 + s
                s -= cote[1]
                if s < cote[2]:
                    return x1 - s, y1
                s -= cote[2]
                return x0, y1 - s
            n = 72
            for i in range(n):
                p, q = pt(i * per / n), pt((i + 1) * per / n)
                etat["segs"].append(cv.create_line(p[0], p[1], q[0], q[1], width=4, fill=PANNEAU, capstyle="round"))

        def dimensionner():
            etat["prevu"] = False
            if not cv.winfo_exists() or not inner.winfo_exists():
                return
            w = max(px(200), cv.winfo_width())
            h = inner.winfo_reqheight() + px(10)
            if etat.get("dimensions") == (w, h):
                return
            etat["dimensions"] = (w, h)
            cv.itemconfigure(fen, width=w - px(10))
            cv.configure(height=h)
            refaire(w, h)

        def ajuster(_e=None):
            if not etat.get("prevu"):
                etat["prevu"] = True
                cv.after_idle(dimensionner)
        cv.bind("<Configure>", ajuster)
        inner.bind("<Configure>", ajuster)
        return inner

    def gemini_absent_maintenant():
        try:
            import jarvis_assistants as ja_
            lueur["gemini_connecte"] = any(c.get("fournisseur") == "gemini" for c in ja_.charger().get("comptes", []))
            if lueur["gemini_connecte"]:
                return False
            if _claude_relie():               # Jarvis 2 : Claude répond déjà ; Gemini n'est qu'un secours, sans clignoter
                return False
            import jarvis_enfant
            if jarvis_enfant.actif() or jarvis_extras.invite():
                return False
            return True
        except Exception:
            return False

    def lueur_tick(t):
        """Tant que Gemini n'est pas branché : la carte Gemini et son entrée du menu (Accueil depuis la 2.24) brillent doucement."""
        if tic["n"] % 20 == 1:
            lueur["gemini_connecte"] = None
            lueur["gemini_absent"] = gemini_absent_maintenant()
        absent = lueur["gemini_absent"]
        entree = onglets.get(rubrique_de("Assistants"))
        if entree is not None:
            lm = entree[0]
            # Le témoin de connexion reste distinct du contour de sélection et du focus clavier.
            if absent and courant.get("nom") != "Assistants":
                if not lueur["menu"]:
                    x, y = px(10), int(lm.cget("height")) // 2
                    r = px(3)
                    lm.create_oval(x-r, y-r, x+r, y+r, outline="", tags="lueurm")
                    lueur["menu"] = True
                force = 0.74 + 0.24 * math.sin(t * 3.0)
                lm.itemconfigure("lueurm", fill=_hex(_melange(_rgb(FOND), _rgb(accent["c"]), force)))
            elif lueur["menu"]:
                lm.delete("lueurm")
                lueur["menu"] = False
        if tic["n"] % 20 == 1:
            lueur["obsidian_absent"] = not obsidian_relie()
        vivantes = []
        for etat in lueur["cartes"]:
            cv = etat["cv"]
            try:
                vivant = bool(cv.winfo_exists())
            except Exception:
                vivant = False
            if not vivant:
                continue
            vivantes.append(etat)
            allume = absent if etat["genre"] == "gemini" else lueur["obsidian_absent"]
            try:
                visible = bool(cv.winfo_ismapped())
                if visible:
                    haut = cv.winfo_rooty() - toile.winfo_rooty()
                    visible = haut < toile.winfo_height() and haut + cv.winfo_height() > 0
            except Exception:
                visible = False
            if allume and visible:
                segs = etat["segs"]
                n = len(segs)
                acc = _rgb(accent["c"])
                base = _melange(_rgb(PANNEAU), acc, 0.30 + 0.12 * math.sin(t * 2.2))      # le contour « respire »
                c1 = _melange(acc, (255, 255, 255), 0.5)
                c2 = _melange((255, 255, 255), acc, 0.25)
                c3 = _melange((255 - acc[0], 255 - acc[1], 255 - acc[2]), (255, 255, 255), 0.35)
                # trois lumières : une vers l'avant, une en sens inverse (blanche), une plus lente (couleur opposée)
                tetes = (((t / 3.0) % 1.0, 1, c1, 0.30), ((-t / 4.5) % 1.0, -1, c2, 0.22), (((t / 6.5) + 0.5) % 1.0, 1, c3, 0.16))
                for i, s in enumerate(segs):
                    pos = i / max(1, n)
                    col = base
                    for tete, sens, cc, larg in tetes:
                        d_ = ((tete - pos) if sens > 0 else (pos - tete)) % 1.0
                        if d_ < larg:
                            col = _melange(col, cc, (1.0 - d_ / larg) ** 1.5)
                    teinte = _hex(col)
                    if etat["teintes"].get(s) != teinte:
                        cv.itemconfigure(s, fill=teinte)
                        etat["teintes"][s] = teinte
            elif not allume and etat.get("eteint") is not True:      # c'est fait : le contour redevient calme
                etat["teintes"] = {}
                for s in etat["segs"]:
                    cv.itemconfigure(s, fill=_hex(_melange(_rgb(PANNEAU), _rgb(accent["c"]), 0.35)))
            etat["eteint"] = not allume
        lueur["cartes"] = vivantes
        if tic["n"] % 20 == 1 and lueur.get("gemini_connecte") and lueur.get("gemini_affiche") is False \
                and courant.get("nom") == "Assistants" and not assistants_etat.get("vue_autres") \
                and not assistants_etat["fournisseur"] and not assistants_etat["occupe"]:
            place = toile.yview()[0]            # Gemini vient d'être branché (ailleurs) : la page se met à jour
            page_assistants()
            racine.update_idletasks()
            toile.yview_moveto(place)
        elif courant.get("nom") in ("Accueil", "Mémoire") and (
                (lueur["etait"] and not absent) or (lueur.get("ob_etait") and not lueur["obsidian_absent"])):
            place = toile.yview()[0]            # 1.84 : Gemini branché ou Obsidian relié ailleurs : la page se met à jour
            montrer(courant["nom"], courant["f"])
            racine.update_idletasks()
            toile.yview_moveto(place)
        lueur["etait"] = absent
        lueur["ob_etait"] = lueur["obsidian_absent"]

    # fluidité (1.82) : l'animation (aperçu du réacteur, reflets) ne doit jamais ralentir les clics.
    # Pendant qu'on clique, fait défiler ou tape, elle se met en pause un court instant, et son rythme s'adapte
    # à ce qu'elle coûte sur ce PC (un PC lent garde toujours au moins les trois quarts du temps pour l'utilisateur).
    calme = {"jusqu": 0.0, "cout": 0.0, "n": 0, "total": 0.0}

    def _agite(_e=None):
        calme["jusqu"] = time.time() + 0.45
    for _ev in ("<ButtonPress>", "<MouseWheel>", "<KeyPress>", "<B1-Motion>"):
        racine.bind_all(_ev, _agite, add="+")

    def animer():
        if time.time() < calme["jusqu"] and not _fenetre.get("a_fermer") and not _fenetre["devant"]:
            _fenetre["pouls"] = time.time()
            racine.after(120, animer)
            return
        debut_image = time.perf_counter()
        try:
            _animer()
        finally:
            cout = time.perf_counter() - debut_image
            calme["cout"] = cout if not calme["cout"] else 0.8 * calme["cout"] + 0.2 * cout
            if os.environ.get("JARVIS_MESURE_REGLAGES"):
                calme["n"] += 1
                calme["total"] += cout
                if calme["n"] % 30 == 0:
                    print(f"MESURE animation : {1000 * calme['total'] / calme['n']:.1f} ms par image", flush=True)

    cercle_apercu = [(math.cos(k * math.pi / 24), math.sin(k * math.pi / 24),
                      math.sin(k * math.pi / 8), math.cos(k * math.pi / 8),
                      math.sin(k * 5 * math.pi / 24), math.cos(k * 5 * math.pi / 24)) for k in range(49)]

    def prochaine_image():
        return max(66, int(calme["cout"] * 1000 * 4))

    def _animer():
        _fenetre["pouls"] = time.time()
        if _fenetre.pop("a_fermer", False):        # « ferme tes réglages » (1.74)
            racine.destroy()
            return
        if _fenetre.pop("guide_maison", False):    # 2.19 : « configure Home Assistant » : le guide s'ouvre tout seul
            try:
                import jarvis_maison_ui
                jarvis_maison_ui.ouvrir(_ui)
            except Exception as erreur:
                print("Réglages (guide Home Assistant) :", type(erreur).__name__)
        guide = _fenetre.pop("guide_images", None)      # 2.24 : « guide des télés », « guide de la domotique »
        if guide:
            try:
                import jarvis_guide_maison
                jarvis_guide_maison.ouvrir(_ui, *guide)
            except Exception as erreur:
                print("Réglages (guide en images) :", type(erreur).__name__)
        if _fenetre["devant"]:
            _fenetre["devant"] = False
            racine.deiconify()
            racine.lift()
            racine.focus_force()
            demande = _fenetre.pop("page", None)              # un onglet demandé (menu du réacteur, voix) : on y va
            if demande in CAT_DE:
                try:
                    aller(demande)
                except Exception as erreur:
                    _fenetre["echec"] = (time.time(), str(erreur)[:200])
                    print("Réglages (changement d'onglet) :", erreur)
        _veiller_ecran(racine)                     # 2.24 : écran débranché (aussi réduite : contrôle au plus 1 fois/s)
        tic["n"] += 1
        if racine.state() == "iconic":
            if tic["n"] % 2 == 0:
                suivre()
            racine.after(500, animer)
            return
        if tic["n"] % 12 == 0:                # deux fois par seconde : le thème a-t-il changé ?
            suivre()
        t = time.time() - debut
        try:
            lueur_tick(t)
        except Exception as erreur:
            print("Réglages (lueur) :", erreur)
        palette = survol["p"] or (plies["edition"] and plies["edition"]["couleurs"]) or _couleurs_theme(toutes_palettes, theme_pose["nom"])
        m = _module("reacteur")
        cycle = max(1.0, float(getattr(m, "CYCLE_VEILLE", 12) if m else 12))
        couleur = _degrade(palette, t / cycle)
        # en-tête : le petit réacteur (dessiné de nouveau seulement si la couleur ou le thème change), une ligne fine
        # et un reflet qui la parcourt
        cle_entete = (tuple(int(v_ / 24) for v_ in couleur), FOND, TEXTE, courant["nom"], bloc_mode.winfo_x())
        if tic.get("cle_entete") != cle_entete:
            tic["cle_entete"] = cle_entete
            entete_fixe(tuple(int(v_) for v_ in couleur))
        largeur = max(10, entete.winfo_width())
        bas = px(70)
        if tic.get("ligne_entete") != (largeur, bas, FOND, _hex(couleur)):
            tic["ligne_entete"] = (largeur, bas, FOND, _hex(couleur))
            if "ligne" not in tic:
                tic["ligne"] = entete.create_line(0, 0, 0, 0, tags="anim")
                tic["reflet"] = entete.create_line(0, 0, 0, 0, width=2, tags="anim")
            entete.coords(tic["ligne"], 24, bas, largeur - 24, bas)
            entete.itemconfigure(tic["ligne"], fill=_hex(_melange(_rgb(FOND), couleur, 0.45)))
            entete.itemconfigure(tic["reflet"], fill=_hex(_melange(couleur, (255, 255, 255), 0.4)))
        a = _module("jarvis_affichage")
        vitesse = float(getattr(a, "VITESSE_REFLET", 174)) if a else 174.0
        longueur = float(getattr(a, "LONGUEUR_REFLET", 160)) if a else 160.0
        x = 24 + (t * vitesse) % max(1, largeur - 48)
        entete.coords(tic["reflet"], max(24, x - longueur), bas, x, bas)
        # Évite le dessin et les animations de la projection sur les autres pages.
        if not apercu.winfo_ismapped():
            racine.after(prochaine_image(), animer)
            return
        apercu.delete("all")
        cx, cy, r = px(115), px(140), px(78)
        for signe in (-1,1):
            bord=cx+signe*px(109)
            for y,dy in ((px(8),1),(px(277),-1)):
                apercu.create_line(bord-signe*px(20),y,bord-signe*px(5),y,bord,y+dy*px(5),
                                   bord,y+dy*px(21),fill=ACCENT)
        apercu.create_text(px(115), px(18), text="APERÇU", fill=DISCRET, font=("Segoe UI Semibold", 9))
        aff_actuel = getattr(a, "actuel", None) if a else None
        holo = bool(aff_actuel._holo_actif()) if aff_actuel is not None else not bool(getattr(a, "HOLO", True) is False)
        astra = holo and getattr(a, "ASTRA", False)
        if holo:
            apercu.create_text(cx, px(36), text="ASTRA" if astra else "HORIZON", fill=_hex(couleur), font=("Segoe UI", 8))
        if holo:                                   # Mode Holo : la table en perspective sous le réacteur
            yb, yh, lb, lh = cy + r * 1.32, cy + r * 0.2, px(110), px(62)
            for i in range(-4, 5):
                apercu.create_line(cx + lb * i / 4, yb, cx + lh * i / 4, yh, fill=_hex(_melange(_rgb(FOND), couleur, 0.28)))
            for j in range(6):
                u = (j / 5) ** 1.6
                y, l = yh + (yb - yh) * u, lh + (lb - lh) * u
                apercu.create_line(cx - l, y, cx + l, y, fill=_hex(_melange(_rgb(FOND), couleur, 0.22 + 0.2 * u)))
            u = (t * 0.22) % 1.0
            y, l = yb - (yb - yh) * u, lb - (lb - lh) * u
            apercu.create_line(cx - l, y, cx + l, y, fill=_hex(_melange(couleur, (255, 255, 255), 0.4)), width=2)
            apercu.create_polygon(cx - lb, yb, cx + lb, yb, cx + lh, yh, cx - lh, yh, fill="", outline=_hex(_melange(_rgb(FOND), couleur, 0.8)))
        for k in range(36):
            ang = k * math.pi / 18
            niveau = 0.5 + 0.5 * math.sin(t * 1.1 + k * 0.35)
            c = _hex(_melange(_rgb(FOND), _degrade(palette, t / cycle + k / 36 * len(palette)), 0.35 + 0.5 * niveau))
            apercu.create_line(cx + (r + px(14)) * math.cos(ang), cy + (r + px(14)) * math.sin(ang),
                               cx + (r + px(18 + 8 * niveau)) * math.cos(ang), cy + (r + px(18 + 8 * niveau)) * math.sin(ang), fill=c, width=2)
        # le disque sombre, puis des filaments qui ondulent comme sur le vrai réacteur
        apercu.create_oval(cx - r, cy - r, cx + r, cy + r, fill=_hex(_melange(_rgb(FOND), couleur, 0.12)), outline="")
        for i in range(6):
            base = r * (0.72 + 0.045 * i)
            pts = []
            p3, p5 = t * (0.8 + 0.15 * i) + i, -t * (0.6 + 0.1 * i) + 2 * i
            a3, b3 = 0.035 * math.cos(p3), 0.035 * math.sin(p3)
            a5, b5 = 0.025 * math.cos(p5), 0.025 * math.sin(p5)
            for x0, y0, s3, c3, s5, c5 in cercle_apercu:
                rr = base * (1 + s3 * a3 + c3 * b3 + s5 * a5 + c5 * b5)
                pts.extend((cx + rr * x0, cy + rr * y0))
            c_fil = _degrade(palette, t / cycle + i / 6 * len(palette))
            apercu.create_line(*pts, fill=_hex(_melange(_rgb(FOND), c_fil, 0.45 + 0.08 * i)), width=1)
        for i in range(3):
            rr = r * (0.3 + 0.1 * i) * (1 + 0.03 * math.sin(t * 2 + i))
            apercu.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, outline=_hex(_melange(_rgb(FOND), couleur, 0.25 + 0.1 * i)), width=1)
        apercu.create_oval(cx - r, cy - r, cx + r, cy + r, outline=_hex(_melange(_rgb(FOND), couleur, 0.6)), width=2)
        nb = int(getattr(a, "NB_REFLETS", 2)) if a else 2
        tour = float(getattr(a, "TOUR_REFLET_REACTEUR", 7.0)) if a else 7.0
        if not a or getattr(a, "REFLET_REACTEUR", True):
            for j in range(max(1, nb)):
                depart = (t % tour) / tour * 360 + j * 360 / max(1, nb)
                apercu.create_arc(cx - r, cy - r, cx + r, cy + r, start=-depart, extent=45, style="arc",
                                  outline=_hex(_melange(couleur, (255, 255, 255), 0.55)), width=3)
        apercu.create_oval(cx - px(16), cy - px(16), cx + px(16), cy + px(16), fill=_hex(_melange(_rgb(FOND), couleur, 0.85)), outline="")
        if holo:
            for i in range(7,0,-1):
                rayon=px(3*i)
                apercu.create_oval(cx-rayon,cy-rayon,cx+rayon,cy+rayon,outline="",
                                   fill=_hex(_melange(couleur,(255,255,255),1-i/7)))
        if astra:
            for angle in (-0.5, 0.32, 0.65):
                pts = []
                for n in range(49):
                    u = n * math.pi / 24
                    x, y = 1.18*r*math.cos(u), .32*r*math.sin(u+t*.15)
                    pts.extend((cx+x*math.cos(angle)-y*math.sin(angle),cy+x*math.sin(angle)+y*math.cos(angle)))
                apercu.create_line(*pts, fill=_hex(couleur), width=1)
        elif holo:                                   # un anneau qui gravite devant le réacteur
            ry = r * (0.28 + 0.05 * math.sin(t * 0.4))
            apercu.create_arc(cx - r * 1.16, cy - ry, cx + r * 1.16, cy + ry, start=180, extent=180, style="arc",
                              outline=_hex(_melange(_rgb(FOND), couleur, 0.85)), width=2)
        cle_nom = (bool(survol["p"]), bool(plies["edition"]), survol.get("nom"), tuple(palette))
        if tic.get("cle_nom") != cle_nom:                 # le nom du thème ne change presque jamais : inutile de le recalculer 15 fois par seconde
            tic["cle_nom"] = cle_nom
            tic["nom_theme"] = ("Aperçu du thème en cours" if (plies["edition"] and not survol["p"]) else (survol["nom"].title() + " (survol)")) if (survol["p"] or plies["edition"]) else \
                " · ".join(n.title() for n, p in toutes_palettes().items() if [c.lower() for c in p] == [c.lower() for c in palette])
        nom_theme = tic["nom_theme"]
        apercu.create_text(px(115), px(260), text=nom_theme or "", fill=DISCRET, font=("Segoe UI", 9))
        racine.after(prochaine_image(), animer)

    _ui = jarvis_reglages_pages.Contexte(locals(), lambda: page)   # point 9 : les pages sorties de _construire
    depart = _fenetre.pop("page", None)                    # (pour ouvrir directement sur un onglet)
    if depart == "Claude":                                 # l'ancien onglet Claude est en haut de l'onglet Assistants
        depart = "Assistants"
    if depart == "Réacteur":                               # (1.78) fusionné dans Apparence
        depart = "Apparence"
    aller(depart if depart in CAT_DE else "Accueil")
    if _fenetre.get("fermer_apres"):                       # (essais automatiques)
        racine.after(int(_fenetre.pop("fermer_apres") * 1000), racine.destroy)
    animer()
    racine.protocol("WM_DELETE_WINDOW", racine.destroy)

    def adapter_largeur(e):
        if e.widget is not racine:
            return
        largeur_fenetre["l"] = e.width
        placer_apercu()
    racine.bind("<Configure>", adapter_largeur, add="+")
    placer_apercu()
    try:                                           # à l'ouverture : devant tout (le réacteur peut être « toujours devant »)
        racine.update_idletasks()
        racine.lift()
        racine.attributes("-topmost", True)
        racine.after(400, lambda: racine.attributes("-topmost", False))
        racine.focus_force()
    except Exception:
        pass
    racine.mainloop()


# ---------- À la voix ----------

_OUVRIR = re.compile(r"\b(?:ouvre|ouvrir|affiche|montre)(?:-moi)?\s+(?:tes |les |mes |la fenêtre des |la fenêtre de )?"
                     r"(?:r[ée]glages|param[eè]tres)(?:\s+de jarvis|\s+du r[ée]acteur)?\b")



_CLAUDE_REGLAGE = re.compile(r"\b(?:accède|accéde|accede|acceder|accéder|accèder|installe|installer|connecte|connecter|ajoute|ajouter|"
                             r"configure|configurer|active|activer|relie|relier|relies|branche|brancher)(?:-moi|-toi)?[\s,]+(?:(?:à |a |au |aux |le |la |mon |ton |l'|de )){0,2}"
                             r"(?:compte )?(?:de )?claude\b")


_CLAUDE_COMPTE = re.compile(r"\b(?:d[ée]conn?ecte|d[ée]conn?ecter|d[ée]branche|d[ée]brancher|d[ée]lie|d[ée]lier)(?:-toi|-moi)?\b"
                            r".{0,25}\bclaude\b|\bchange[rz]?\b.{0,12}\bcompte\b.{0,10}\bclaude\b|"
                            r"\b(?:un )?autre compte claude\b|"
                            # « Claude » mal entendu (cloth, clothes…) ou « déconnecte » coupé en deux (« des connectes toi de »)
                            r"\b(?:d[ée]s?[- ]?)?conn?ect\w*(?:[- ]toi)?\s+(?:de|du)\s+(?:mon |ton |le )?"
                            r"(?:compte(?![- ](?:mail|gmail|google|agenda|outlook|icloud|microsoft|orange|free|yahoo))|claude)\b")


_ASSISTANTS = re.compile(r"\b(?:ouvre|ouvrir|affiche|montre)(?:-moi)?\s+(?:les |tes |mes |l'onglet (?:des )?|la page (?:des )?)?assistants\b|"
                         r"\b(?:branche|brancher|ajoute|ajouter|relie|relier|installe|installer|connecte|connecter)(?:-moi)?\s+"
                         r"(?:un |une )?(?:autre )?(?:assistant|ia|intelligence artificielle)(?: gratuite?)?\s*$")


def commande(t):
    t = t.replace("’", "'")
    if _CLAUDE_COMPTE.search(t):
        # « déconnecte-toi de mon Claude », « change de compte Claude » : jamais fait à la voix, on montre le bouton
        _fenetre["page"] = "Assistants"
        ouvrir()
        return ("J'ouvre mes réglages, page Assistants IA : Claude est dans la page. Clique sur Changer de compte "
                "pour te déconnecter ou relier un autre compte.")
    if _ASSISTANTS.search(t):
        _fenetre["page"] = "Assistants"
        ouvrir()
        return ("J'ouvre mes réglages, page Assistants IA. Gemini, gratuit, est tout en haut ; "
                "Gemini et Groq se branchent sans carte bancaire.")
    if _CLAUDE_REGLAGE.search(t):
        # « installe Claude », « connecte Claude » : mes réglages s'ouvrent directement sur l'onglet Assistants (Claude en haut)
        _fenetre["page"] = "Assistants"
        ouvrir()
        return ("J'ouvre mes réglages, page Assistants IA : Claude est dans la page. Clique sur Installer Claude, "
                "puis sur Connecter mon compte.")
    if not _OUVRIR.search(t):
        return None
    # « ouvre les paramètres » tout court peut viser Windows : seulement « réglages », ou « tes paramètres »
    if re.search(r"\bparam[eè]tres\b", t) and not re.search(r"\btes param|\bparam[eè]tres de jarvis|\bparam[eè]tres du r", t):
        return None
    ouvrir()
    return "J'ouvre mes réglages."
