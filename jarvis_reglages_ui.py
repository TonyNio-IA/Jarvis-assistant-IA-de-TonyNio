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
        return _CACHE_IMG[cle]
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
    ("boutons_windows", "Système", "Lire et cliquer les boutons des fenêtres Windows (avec ton accord à chaque clic)", "bool",
     "jarvis_boutons", "ACTIF", None),
]
# Réglages gardés PAR PROFIL dans leur propre fichier (jamais dans preferences.json) : clé -> module qui a regler_actif/actif
PAR_PROFIL = {"routines_prog": "jarvis_routines_prog", "veille": "jarvis_veille"}
JAUGES_POSSIBLES = (("CPU", "Processeur"), ("RAM", "Mémoire"), ("GPU", "Carte graphique"), ("NET", "Réseau"), ("TMP", "Température"))

# Une courte phrase grise sous les réglages qui ne s'expliquent pas tout seuls
AIDES = {
    "conversation": "Jarvis dit sa réponse pendant que Claude l'écrit, et tu peux lui couper la parole "
                    "en parlant, sans dire « stop » ni « Jarvis ». Éteint, Jarvis fonctionne comme avant.",
    "conv_casque": "Avec des haut-parleurs, Jarvis ne prend jamais sa propre voix pour la tienne (la coupure est un peu "
                   "moins immédiate). Avec un casque, ta voix seule suffit.",
    "conv_session": "Après chaque réponse, la conversation reste ouverte ce temps-là : tu continues sans redire « Jarvis ».",
    "conv_sans_nom": "Jarvis répond aussi aux phrases dites sans « Jarvis » (pas quand le PC joue du son). "
                     "À éviter s'il y a du bruit de fond ou de la télé.",
    "cycle": "Plus le nombre est petit, plus les couleurs défilent vite.",
    "discret": "Quand Jarvis est au repos, le réacteur se réduit pour moins gêner sur le Bureau.",
    "delai_discret": "Temps de repos avant que le réacteur se réduise. À droite du curseur : il ne se réduit jamais.",
    "delai_suite": "Après une réponse, Jarvis écoute encore ce temps-là : tu peux enchaîner sans redire « Jarvis ». Plus c'est "
                   "long, plus la conversation est naturelle, mais Jarvis risque de prendre pour lui une phrase dite à quelqu'un "
                   "d'autre. Il n'écoute jamais de suite quand le PC joue du son.",
    "volume_fin": "Réglé en part du bip de réveil : tout à gauche, ce son est muet.",
    "routines_prog": "Une routine peut partir à une heure précise, au démarrage de Jarvis ou à ton retour. Jarvis annonce toujours ce "
                     "qu'il lance, même pendant les heures calmes. Propre à chaque profil, jamais en mode enfant ni invité. Éteint tant que tu ne l'as pas activé. "
                     "Programme à la voix : « programme la routine du matin à 7 h 30 tous les jours ».",
    "boutons_windows": "« Quels sont les boutons ? » : Jarvis lit ceux de la fenêtre au premier plan. « Clique sur Suivant » : il te "
                       "demande « oui » avant CHAQUE clic. Jamais Supprimer, Envoyer, Payer ni Installer, même si tu l'acceptes. "
                       "Rien en mode enfant ou invité. Activé par défaut.",
    "veille": "Jarvis regarde de temps en temps les actualités d'Internet sur tes sujets (« surveille les prix des PS5 pour moi ») et te dit "
              "le nouveau à ta prochaine demande : le titre et le journal, rien d'autre. Propre à chaque profil, jamais en mode enfant "
              "ni invité, jamais pendant les heures calmes. Éteinte tant que tu ne l'as pas activée.",
    "niveau_alertes": "« jaune » annonce tout, « rouge » seulement les alertes les plus graves.",
    "mode_jeu_auto": "Quand un jeu reste au premier plan une trentaine de secondes, Jarvis passe en mode jeu : il ne dit plus rien "
                     "de lui-même (sauf tes rappels, minuteurs, alarmes et alertes météo), n'écoute que son nom et son réacteur se "
                     "fait sobre. Il reprend une minute après la fermeture du jeu et te dit alors ce qu'il a gardé. Il ne touche ni "
                     "au jeu ni à Windows. À la voix, à tout moment : « active le mode jeu », « fin du mode jeu ». "
                     "Coupé tant que tu ne l'as pas activé.",
    "alertes_materiel": "Jarvis te dit quel programme ralentit le PC (processeur à fond depuis 5 minutes, mémoire presque pleine). "
                        "Au plus deux fois par jour, jamais la nuit. Coupé tant que tu ne l'as pas activé.",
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
    try:
        with open(FICHIER, encoding="utf-8") as f:
            donnees = json.load(f)
        return donnees if isinstance(donnees, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(donnees):
    provisoire = FICHIER + ".tmp"
    with open(provisoire, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
    os.replace(provisoire, FICHIER)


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
            m.micro_coupe = bool(val)
            if val:
                print("(Micro coupé : réglage retrouvé au démarrage.)")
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
        DEFAUTS.update(micro="normale", reveil="normale", nuit_auto="non", micro_coupe=False)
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
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom in FICHIERS_SAUVEGARDE:
            if os.path.isfile(jarvis_config.chemin(nom)):
                z.write(jarvis_config.chemin(nom), nom)
        for dossier in DOSSIERS_SAUVEGARDE:
            racine = jarvis_config.chemin(dossier)
            for base, _, fichiers in os.walk(racine):
                for f in fichiers:
                    complet = os.path.join(base, f)
                    z.write(complet, os.path.relpath(complet, jarvis_config.DOSSIER))
    return chemin


def restaurer(chemin):
    """Remet les fichiers d'une sauvegarde (seulement des fichiers personnels connus, jamais de programme)."""
    autorises = set(FICHIERS_SAUVEGARDE)
    remis = 0
    with zipfile.ZipFile(chemin) as z:
        for nom in z.namelist():
            propre = nom.replace("\\", "/")
            if ".." in propre or propre.startswith("/"):
                continue
            if propre in autorises or (propre.split("/")[0] in DOSSIERS_SAUVEGARDE and not propre.endswith(".py")):
                cible = jarvis_config.chemin(*propre.split("/"))
                os.makedirs(os.path.dirname(cible), exist_ok=True)
                with z.open(nom) as source, open(cible, "wb") as sortie:
                    sortie.write(source.read())
                remis += 1
    return remis


# ---------- Aide ----------

AIDE = [
    ("Nouveau (1.85)", "« appelle-toi Max »", "Un autre nom pour me réveiller, en plus de « Jarvis ». Jarvis apprend comment "
     "tu le dis, puis le teste. Aussi dans Réglages, rubrique Voix et son, partie Mot d'appel."),
    ("Nouveau (1.85)", "« quel est le prix de la PS5 ? », « compare la PS5 et la Xbox Series X »",
     "Une fourchette de prix et les différences, avec les sources. Le tableau s'affiche et reste dans le dossier des rapports."),
    ("Nouveau (1.85)", "« les actualités sur la PS5 »", "Les dernières nouvelles d'un sujet, avec leur date."),
    ("Nouveau (1.85)", "« surveille les prix de la PS5 pour moi »",
     "Jarvis regarde de temps en temps et te dit ce qui est nouveau (à allumer d'abord dans les Réglages)."),
    ("Nouveau (1.85)", "« programme la routine du matin à 7 h 30 tous les jours »",
     "Une routine part toute seule à l'heure dite (à allumer d'abord dans les Réglages)."),
    ("Nouveau (1.85)", "« quels sont les boutons ? », « clique sur Suivant »",
     "Jarvis lit les boutons de la fenêtre devant toi et clique après ton « oui »."),
    ("Nouveau (1.85)", "« note dans mes notes : … »", "Dans Obsidian, si les notes sont reliées (rubrique Mémoire)."),
    ("Nouveau (1.85)", "« change de micro », « état de la batterie », « tutoie-moi », « arrête de m'appeler Monsieur »", ""),
    ("Nouveau (1.85)", "« active le mode léger », « désactive le mode léger »",
     "Le mode léger garde l'ancien réacteur et répond plus vite aux commandes simples sur les PC peu puissants."),
    ("Bases", "« Jarvis », puis ta demande", "Un bip : Jarvis écoute. Un son léger : il a entendu."),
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
     "Jarvis répond « Oui, je t'écoute » : ta phrase suivante part au créateur de Jarvis. Sa réponse arrive dans Réglages, "
     "rubrique Aide (où tu peux aussi lui écrire), et Jarvis te la lit. « non, laisse tomber » annule."),
    ("Bases", "« réessaie les assistants »", "Remet en service les assistants mis en pause après une limite, ou dit pourquoi ils ne répondent pas."),
    ("Bases", "Suivre les nouveautés de Jarvis",
     "Sur la page GitHub du projet, clique sur « Watch », puis « Custom », puis coche « Releases » : GitHub te prévient à chaque nouvelle "
     "version. Tu peux aussi suivre le flux https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/releases.atom dans un lecteur RSS."),
    ("Windows", "« fais les mises à jour de Windows »", "Ouvre Windows Update (la mise à jour de Jarvis, c'est « mets-toi à jour »)."),
    ("Windows", "« ouvre le menu Démarrer », « prends une photo »", "Le menu Démarrer ; l'application Caméra de Windows."),
    ("Windows", "« ouvre le fichier lettre de motivation », « ouvre le PDF facture »",
     "Cherche dans le Bureau, les Documents, les Téléchargements et OneDrive, et ouvre le plus récent."),
    ("Heure et météo", "« quelle heure est-il ? », « quel jour sommes-nous ? »", ""),
    ("Heure et météo", "« quelle heure est-il à Tokyo ? »", "L'heure dans une autre ville."),
    ("Heure et météo", "« quel temps fait-il demain ? »", "La météo de ta ville (« ma ville est … » pour la changer)."),
    ("Heure et météo", "« y a-t-il une alerte météo ? »", "La vigilance de Météo-France pour ton département."),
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
    ("Navigateur", "« où j'en étais ? »", "Rouvre tes onglets (Chrome, Edge, Firefox, Brave...)."),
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
     "Jarvis cherche dans ce qu'il a retenu. Tout se voit et se corrige dans Réglages, rubrique Mémoire."),
    ("Modes", "« active le mode nuit »", "Réponses écrites, sans voix ni bip (les rappels sonnent)."),
    ("Modes", "« active le mode cinéma », « active le mode invité »", ""),
    ("Modes", "« mets le réacteur en bleu »", "Thèmes : Vice City, Iron Man, Océan, Forêt, Aurore, Galaxie, bleu, vert, rouge, violet, orange."),
    ("Voix", "« prends une voix de femme », « parle plus vite »", ""),
    ("Agenda", "« relie mon agenda »", "Google Agenda, Outlook, iCloud ou un autre : une fenêtre te guide."),
    ("Agenda", "« qu'est-ce que j'ai demain ? », « c'est quand le dentiste ? »", "Rappel la veille à 19 h."),
    ("Mails", "« relie mes mails »", "Gmail, Orange, Free, La Poste, Yahoo, iCloud ou une autre : une fenêtre te guide."),
    ("Mails", "« est-ce que j'ai des nouveaux mails ? », « lis-moi mes mails »", "Chaque profil a sa boîte mail."),
    ("Mails", "« envoie un mail à Marie pour lui dire que… », « envoie-moi un mail pour me rappeler de… »",
     "Lu et affiché, puis envoyé seulement après « oui ». Destinataire : quelqu'un à qui tu as déjà écrit "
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
     "Jarvis cherche dans tes rappels (par mot ou par jour) et dans ta dernière mission, sur ton PC, sans passer par Claude."),
    ("Jarvis", "Écrire au lieu de parler : clique dans la fenêtre au-dessus du réacteur, écris, puis Entrée",
     "Jarvis répond au même endroit, et à voix haute (sauf en mode nuit). Échap annule, Ctrl+V colle."),
    ("Jarvis", "« active la tablette », « montre le QR code de la tablette », « désactive la tablette »",
     "Jarvis sur une tablette de la maison : on vise le QR code, puis on ajoute la page à l'écran d'accueil. "
     "Il y parle comme en mode enfant et n'y fait aucune action sur le PC."),
    ("Jarvis", "« ouvre les réglages »", "Cette fenêtre."),
    ("Jarvis", "« cherche les mises à jour », « mets-toi à jour », « quelle est ta version ? »", ""),
    ("Jarvis", "« redémarre-toi »", ""),
    ("Jarvis", "Désinstaller Jarvis : onglet « À propos », bouton « Désinstaller Jarvis »",
     "Retire tout ce qui a été installé pour lui, après une dernière confirmation. Tu peux garder tes fichiers personnels."),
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
    try:
        with open(jarvis_config.chemin("jarvis.log"), encoding="utf-8", errors="replace") as f:
            lignes = f.readlines()[-4000:]
    except OSError:
        return []
    attentes = _phrases_d_attente()
    resultat, demande = [], None
    for ligne in lignes:
        ligne = ligne.rstrip("\n")
        if ligne.startswith("Demande :"):
            texte = ligne[len("Demande :"):].strip()
            m = re.match(r"«\s*(.*?)\s*»", texte)
            demande = m.group(1) if m else texte
        elif ligne.startswith("JARVIS :") and demande:
            reponse = ligne[len("JARVIS :"):].strip()
            if reponse in attentes:
                continue
            resultat.append((demande, reponse))
            demande = None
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


def fermer():
    """Ferme la fenêtre de réglages de Jarvis si elle est ouverte (« ferme tes réglages »). Vrai si elle l'était."""
    if not _fenetre.get("ouverte"):
        return False
    _fenetre["a_fermer"] = True
    return True


def _couleurs_theme():
    m = _module("reacteur")
    palette = getattr(m, "COULEURS_VEILLE", None) if m else None
    return list(palette) if palette else ["#ff2e97", "#ff8c42", "#9d4dff"]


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


def _fenetre_principale(jeton=None):
    try:
        _construire()
    except Exception as erreur:
        print("Fenêtre de réglages :", erreur)
    finally:
        # Tk n'aime pas qu'un autre fil libère ses objets (interpréteur « abandonné », images qui ne
        # se suppriment pas) : on vide tout ici, dans le fil de la fenêtre, avant qu'il se termine.
        try:
            _CACHE_IMG.clear()
            import gc
            gc.collect()
        except Exception:
            pass
        if jeton is None or _fenetre.get("jeton") is jeton:
            _fenetre["ouverte"] = False


def _construire():
    import tkinter as tk
    from tkinter import filedialog, messagebox

    import jarvis_extras
    import jarvis_profils

    if not _charge:
        charger()
    _CACHE_IMG.clear()
    theme_pose = {"nom": _nom_theme()}
    _poser_theme(theme_pose["nom"])
    racine = tk.Tk()
    racine.title("Jarvis - Réglages")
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
        entete.create_text(px(74), px(27), text="J A R V I S", anchor="w", fill=TEXTE, font=(HUD, 18), tags="fixe")
        entete.create_text(px(75), px(51), text="RÉGLAGES   ·   VERSION " + jarvis_claude.VERSION, anchor="w",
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

    def ajuster_lignes(racine_w=None):
        """Dans chaque carte, le texte de gauche cède la place aux boutons/curseurs/valeurs de droite : il passe à la
        ligne au lieu de les écraser (petits écrans, grandes échelles Windows). Ne change rien quand tout tient."""
        def enfants(w):
            for c_ in w.winfo_children():
                yield c_
                yield from enfants(c_)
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
        tk.Label(page, text=texte, bg=PANNEAU, fg=TEXTE, font=(HUD, 17)).pack(anchor="w", padx=22, pady=(18, 0))
        if sous:
            tk.Label(page, text=sous, bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(2, 8))

    def section(texte):
        fin_masque()
        if texte in AVANCEES and not mode_avance():
            masque["debut"] = len(page.winfo_children())      # tout ce qui suit, jusqu'à la section suivante, est effacé
            return
        ligne_s = tk.Frame(page, bg=PANNEAU)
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
        if not messagebox.askyesno("Jarvis", f"Supprimer ton thème « {nom.title()} » ?\n\nLe réacteur repasse en Vice City.", parent=racine):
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
            tk.Label(cadre, text="écris le nom ici →", bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9)).pack(side="right")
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

    def page_apparence():
        vider()
        titre("Apparence", "Tout s'applique en direct sur le réacteur, et dans l'aperçu à droite.")
        section("Thèmes")
        cadre = tk.Frame(page, bg=PANNEAU)
        cadre.pack(fill="x", padx=18, pady=4)
        actuel = jarvis_extras.theme_actuel()
        noms = jarvis_extras.themes_visibles()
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
        section("Ancien ou nouveau réacteur")
        tk.Label(page, text="C'est le mode léger qui décide : activé, l'ancien réacteur ; désactivé, le réacteur "
                            "holographique en 3D. Le même réglage est dans Mon PC, partie Vitesse.",
                 bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 4))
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
        vider()
        titre("Son", "Le bip, la voix et l'écoute.")
        section("Bips")
        for c in ("volume_bip", "volume_fin"):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Son")
        cadre = ligne()
        tk.Label(cadre, text="Écouter les sons", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)

        def essayer():
            import jarvis_voix

            def jouer():
                jarvis_voix.bip()
                time.sleep(0.6)
                jarvis_voix.bip_fin_ecoute()
            threading.Thread(target=jouer, daemon=True).start()
        bouton(cadre, "Essayer", essayer).pack(side="right", padx=12, pady=5)
        section("Voix")
        import jarvis_voix
        cadre = ligne()
        tk.Label(cadre, text="Voix de Jarvis", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        actuelle = "Denise (femme)" if jarvis_voix.VOIX == jarvis_voix.VOIXS["denise"] else "Henri (homme)"
        choix(cadre, actuelle, ["Henri (homme)", "Denise (femme)"],
              lambda n: jarvis_voix.regler_voix("denise" if n.startswith("Denise") else "henri")).pack(side="right", padx=12, pady=4)
        cadre = ligne()
        tk.Label(cadre, text="Vitesse de la voix", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        curseur(cadre, int(jarvis_voix.VITESSE.rstrip("%")), -30, 50, 1,
                lambda v: jarvis_voix.regler_voix(vitesse=int(v)), "%").pack(side="right", padx=12)
        for c in ("variation",):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Son")
        section("Micro")
        cadre = ligne()
        gauche = tk.Frame(cadre, bg=PANNEAU2)
        gauche.pack(side="left", padx=12, pady=9)
        try:
            import jarvis_rapports
            import sounddevice as sd
            nom_micro = str(jarvis_rapports._nom_complet_micro(sd))
        except Exception:
            nom_micro = "Aucun micro trouvé"
        tk.Label(gauche, text=nom_micro, bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 10), wraplength=px(300),
                 justify="left").pack(anchor="w")
        tk.Label(gauche, text="Le micro qu'utilise Jarvis en ce moment. Pour en choisir un autre que celui de Windows : "
                              "« Choix des appareils », juste en dessous.",
                 bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(300), justify="left").pack(anchor="w")
        bouton(cadre, "Changer dans Windows", lambda: os.startfile("ms-settings:sound")).pack(side="right", padx=12, pady=8)
        section("Choix des appareils")
        import jarvis_audio_choix as _ac
        WINDOWS_T, MEME_T = "Celui de Windows", "Comme la voix"
        etats = {}

        def _etat_texte():
            for cle_, lbl_ in list(etats.items()):
                try:
                    lbl_.configure(text=_ac.texte_etat(cle_))
                except tk.TclError:
                    etats.pop(cle_, None)

        def appareil(libelle, cle_, noms, premier):
            """Une ligne : le nom de l'appareil choisi et la liste des appareils branchés."""
            cadre_ = ligne()
            gauche_ = tk.Frame(cadre_, bg=PANNEAU2)
            gauche_.pack(side="left", padx=12, pady=9)
            tk.Label(gauche_, text=libelle, bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(anchor="w")
            etats[cle_] = tk.Label(gauche_, text=_ac.texte_etat(cle_), bg=PANNEAU2, fg=DISCRET, font=POLICE,
                                   wraplength=px(300), justify="left")
            etats[cle_].pack(anchor="w")
            valeur_ = _ac.choix(cle_)
            tous_ = list(noms)
            if valeur_ not in ("", _ac.MEME, _ac.WINDOWS) and valeur_ not in tous_:
                tous_.append(valeur_)                    # choisi mais plus branché : on le montre quand même
            court_ = {}                                  # le nom montré (court) -> le vrai nom
            for n_ in tous_:
                c_ = n_ if len(n_) <= 24 else n_[:23] + "…"
                while c_ in court_:
                    c_ += "'"
                court_[c_] = n_
            options_ = list(premier) + list(court_)
            if valeur_ in ("", _ac.MEME):
                courant_ = options_[0]
            elif valeur_ == _ac.WINDOWS:
                courant_ = WINDOWS_T
            else:
                courant_ = next(c_ for c_, n_ in court_.items() if n_ == valeur_)

            def change_(nom_):
                if nom_ == MEME_T:
                    _ac.regler(cle_, _ac.MEME)
                elif nom_ == WINDOWS_T:
                    _ac.regler(cle_, "" if cle_ != "sons" else _ac.WINDOWS)
                else:
                    _ac.regler(cle_, court_.get(nom_, nom_))
                _etat_texte()
                if cle_ == "voix":                       # le curseur de volume appartient au haut-parleur choisi
                    racine.after(80, page_son)
            choix(cadre_, courant_, options_, change_).pack(side="right", padx=12, pady=4)
            return cadre_

        try:
            micros_, parleurs_ = _ac.lister_micros(), _ac.lister_haut_parleurs()
        except Exception:
            micros_, parleurs_ = [], []

        # le micro : liste, bouton de test, barre de niveau
        cm_ = appareil("Micro", "micro", micros_, [WINDOWS_T])
        barre_ = tk.Canvas(page, height=1, bg=PANNEAU, highlightthickness=0)     # grandit au premier test (pas de vide avant)
        niveau_txt_ = tk.Label(page, text="", bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left")

        def tester_micro_():
            niveau_txt_.configure(text="Parle un peu : j'écoute le micro pendant deux secondes...")
            barre_.delete("all")

            def mesurer():
                n_ = _ac.niveau_micro(2.0)
                try:
                    racine.after(0, lambda: montrer_niveau_(n_))
                except Exception:
                    pass
            threading.Thread(target=mesurer, daemon=True).start()

        def montrer_niveau_(n_):
            try:
                barre_.delete("all")
                if n_ is None:
                    niveau_txt_.configure(text="Ce micro ne répond pas. Essaie un autre, ou vérifie qu'il est branché.")
                    return
                barre_.configure(height=px(12))
                largeur_ = max(px(120), barre_.winfo_width() - 4)
                barre_.create_rectangle(2, 2, largeur_, px(10), outline=DISCRET)
                barre_.create_rectangle(2, 2, 2 + int((largeur_ - 2) * n_ / 100), px(10), fill=accent["c"], outline="")
                niveau_txt_.configure(text=("Niveau du micro : %d %%. " % n_) + (
                    "Je ne t'entends presque pas : parle plus fort ou rapproche-toi." if n_ < 8 else
                    "C'est bon, je t'entends bien." if n_ < 85 else "Le son est très fort : éloigne-toi un peu."))
            except tk.TclError:
                pass
        bouton(cm_, "Tester", tester_micro_).pack(side="right", padx=4, pady=8)
        barre_.pack(anchor="w", fill="x", padx=22, pady=(2, 0))
        niveau_txt_.pack(anchor="w", padx=22, pady=(0, 2))

        # le haut-parleur de la voix : liste, test, volume de CE haut-parleur
        ch_ = appareil("Haut-parleur de la voix", "voix", parleurs_, [WINDOWS_T])
        retour_ = tk.Label(page, text="", bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left")
        barres_ = {}

        def montrer_sortie_(cle__, phrase_, n_):
            try:
                barre__, texte__ = barres_[cle__]
                barre__.delete("all")
                if n_ is None:
                    texte__.configure(text=phrase_ + " (Windows ne me dit pas le niveau de ce haut-parleur.)")
                    return
                barre__.configure(height=px(12))
                largeur_ = max(px(120), barre__.winfo_width() - 4)
                barre__.create_rectangle(2, 2, largeur_, px(10), outline=DISCRET)
                barre__.create_rectangle(2, 2, 2 + int((largeur_ - 2) * n_ / 100), px(10), fill=accent["c"], outline="")
                texte__.configure(text=phrase_ + (" Niveau du son sorti : %d %%. " % n_) + (
                    "Aucun son n'est sorti : vérifie que ce haut-parleur n'est pas coupé ou éteint." if n_ < 2 else
                    "Le son sort bien de ce haut-parleur."))
            except (tk.TclError, KeyError):
                pass

        def tester_sortie_(cle__):
            if cle__ in barres_:
                barres_[cle__][1].configure(text="Écoute bien : je joue un petit son...")

            def jouer_():
                phrase_, n_ = _ac.tester_sortie_niveau(cle__)
                try:
                    racine.after(0, lambda: montrer_sortie_(cle__, phrase_, n_))
                except Exception:
                    pass
            threading.Thread(target=jouer_, daemon=True).start()

        def barre_sortie_(cle__):
            barre__ = tk.Canvas(page, height=1, bg=PANNEAU, highlightthickness=0)
            texte__ = tk.Label(page, text="", bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left")
            barre__.pack(anchor="w", fill="x", padx=22, pady=(2, 0))
            texte__.pack(anchor="w", padx=22, pady=(0, 2))
            barres_[cle__] = (barre__, texte__)
        bouton(ch_, "Tester", lambda: tester_sortie_("voix")).pack(side="right", padx=4, pady=8)
        barre_sortie_("voix")
        cv_ = ligne()
        tk.Label(cv_, text="Volume de ce haut-parleur", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        curseur(cv_, _ac.volume_actuel() or 50, 0, 100, 1, lambda v: _ac.regler_volume(v), "%").pack(side="right", padx=12)

        # les bips et les alertes
        cs_ = appareil("Bips et alertes", "sons", parleurs_, [MEME_T, WINDOWS_T])
        bouton(cs_, "Tester", lambda: tester_sortie_("sons")).pack(side="right", padx=4, pady=8)
        barre_sortie_("sons")
        tk.Label(page, text="Le choix vaut pour tout le PC, tous les profils. Si l'appareil choisi n'est plus branché, "
                            "Jarvis reprend celui de Windows tout seul et te le dit ; il reprend le tien dès qu'il est rebranché.",
                 bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(2, 6))
        section("Écoute")
        for c in ("delai_suite",):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Son")
        cadre = ligne()
        tk.Label(cadre, text="Pièce (sensibilité du micro)", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        choix(cadre, choix_actuel("micro"), list(SENSIBILITE_MICRO), lambda n: regler("micro", n)).pack(side="right", padx=12, pady=4)
        cadre = ligne()
        tk.Label(cadre, text="Mot de réveil « Jarvis »", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
        choix(cadre, choix_actuel("reveil"), list(SENSIBILITE_REVEIL), lambda n: regler("reveil", n)).pack(side="right", padx=12, pady=4)
        tk.Label(page, text="« prudente » : il se réveille moins souvent par erreur quand on parle de lui ; "
                            "« sensible » : il répond plus facilement.", bg=PANNEAU, fg=DISCRET, font=POLICE,
                 wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=6)
        section("Mot d'appel")
        try:
            import jarvis_nom_appel
            import jarvis_enfant
            autre = jarvis_nom_appel.nom()

            def rafraichir_systeme():
                place = toile.yview()[0]
                (courant.get("f") or page_son)()          # toute la catégorie « Voix et son » est redessinée
                racine.update_idletasks()
                toile.yview_moveto(place)

            def bascule_nom(v):
                if v:
                    plies["nom_appel_ouvert"] = True
                elif jarvis_nom_appel.nom() and not messagebox.askyesno(
                        "Jarvis", f"Effacer ton nom d'appel « {jarvis_nom_appel.nom()} » ?\n\n"
                                  "Jarvis ne répondra plus qu'à « Jarvis » (qui reste toujours actif).", parent=racine):
                    pass
                else:
                    jarvis_nom_appel.effacer()
                    plies["nom_appel_ouvert"] = False
                rafraichir_systeme()

            cadre = ligne()
            nom_perso = tk.Label(cadre, text="Personnaliser le mot d'appel (en plus de « Jarvis »)", bg=PANNEAU2, fg=TEXTE,
                                 font=POLICE, justify="left", anchor="w")
            interrupteur(cadre, bool(autre) or plies.get("nom_appel_ouvert", False), bascule_nom).pack(side="right", padx=12)
            nom_perso.pack(side="left", padx=12, pady=9, fill="x", expand=True)
            if autre or plies.get("nom_appel_ouvert", False):
                cadre = ligne()
                tk.Label(cadre, text="Ton mot d'appel", bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", padx=12, pady=9)
                nom_var = tk.StringVar(value="")
                saisie = tk.Entry(cadre, textvariable=nom_var, width=18, bg=BORD, fg=TEXTE, insertbackground=TEXTE,
                                  relief="flat", font=POLICE, highlightthickness=1, highlightbackground=DISCRET,
                                  highlightcolor=ACCENT)
                saisie.pack(side="right", padx=12, pady=6, ipady=4)

                def valider_nom(*_):
                    ok, message = jarvis_nom_appel.demander_depuis_reglages(
                        nom_var.get(), jarvis_enfant.actif(), jarvis_extras.invite())
                    (messagebox.showinfo if ok else messagebox.showwarning)("Jarvis", message, parent=racine)

                saisie.bind("<Return>", valider_nom)
                cadre = tk.Frame(page, bg=PANNEAU)
                cadre.pack(fill="x", padx=18, pady=(4, 0))
                bouton(cadre, "Valider et lancer l'apprentissage", valider_nom, fort=True).pack(side="left", padx=(4, 6))
                if autre:
                    tk.Label(page, text=f"Nom actuel : {autre}. Pour le changer, écris un autre nom et valide.",
                             bg=PANNEAU, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(420), justify="left",
                             anchor="w").pack(fill="x", padx=22, pady=(4, 0))
        except Exception as erreur:
            print("Réglages (mot d'appel) :", erreur)
        remise_page("Son", ("micro", "reveil"), page_son)

    def page_conversation():
        vider()
        titre("Conversation vocale", "Parler à Jarvis comme à une personne.")
        tk.Label(page, text="Allumé, Jarvis dit sa réponse pendant que Claude l'écrit, et tu peux lui couper la parole "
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
                from tkinter import messagebox as _mb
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
                tk.Label(page, text="Le micro de Jarvis est coupé en ce moment : il n'écoute rien. Dis « Jarvis, rallume ton micro » "
                                    "ou utilise le menu du réacteur.", bg=PANNEAU, fg="#ffa53a", font=POLICE,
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
            tk.Label(cadre, text=" · ".join(infos), bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(330),
                     justify="right").pack(side="right", padx=12)
        tk.Label(page, text="À la voix : « crée un profil pour Marie », « crée un profil enfant pour Léo », « Jarvis, c'est "
                            "Marie », « apprends ma voix », « supprime le profil de Marie ».", bg=PANNEAU, fg=DISCRET,
                 font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=12)
        section("Mode enfant")
        for c in ("deux_voix", "francais"):
            r = next(x for x in REGLAGES if x[0] == c)
            reglage(c, r[2], r[3], r[6], "Profils")

    def page_aide():
        vider()
        titre("Aide", "Toutes les commandes, rangées par thème. Tape un mot pour chercher.")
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
        titre("Historique", "Tes dernières demandes et les réponses de Jarvis. Tout reste sur ce PC. "
                            "(Ce que Jarvis a retenu est dans la catégorie « Mémoire ».)")
        section("Dernières demandes")
        echanges = historique(30)          # (1.84 : les 30 dernières suffisent, la page s'ouvre plus vite)
        if not echanges:
            tk.Label(page, text="Rien pour l'instant.", bg=PANNEAU, fg=DISCRET, font=POLICE).pack(anchor="w", padx=22)
        for demande, reponse in echanges:
            cadre = ligne()
            tk.Label(cadre, text="Toi : " + demande, bg=PANNEAU2, fg=TEXTE, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=12, pady=(7, 0))
            tk.Label(cadre, text="Jarvis : " + reponse[:400], bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(520), justify="left").pack(anchor="w", padx=12, pady=(1, 7))

    def page_sante():
        vider()
        titre("Santé", "Vérifie que tout ce dont Jarvis a besoin fonctionne. "
                       "Tu peux aussi dire « Jarvis, fais un diagnostic ».")
        section("Diagnostic")
        couleurs = {"ok": "#3ddc84", "attention": "#ffb340", "erreur": "#ff5c5c", "inconnu": DISCRET}
        zone = tk.Frame(page, bg=PANNEAU)
        zone.pack(fill="x")
        cadre = ligne()
        etat = tk.Label(cadre, text="", bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(330), justify="left")
        etat.pack(side="left", padx=12, pady=9)

        def lancer():
            import jarvis_sante
            for w in zone.winfo_children():
                w.destroy()
            etat.configure(text="Vérification en cours…")
            resultat = {}
            threading.Thread(target=lambda: resultat.update(liste=jarvis_sante.diagnostic()), daemon=True).start()

            def attendre():
                if "liste" not in resultat:
                    racine.after(250, attendre)
                    return
                try:
                    if not zone.winfo_exists():
                        return
                except tk.TclError:
                    return
                for nom, e, detail in resultat["liste"]:
                    l = carte(zone)
                    tk.Label(l, text="●", bg=PANNEAU2, fg=couleurs.get(e, DISCRET), font=("Segoe UI", 12)).pack(side="left", padx=(12, 4), pady=7)
                    tk.Label(l, text=nom, bg=PANNEAU2, fg=TEXTE, font=POLICE).pack(side="left", pady=7)
                    aide = jarvis_sante.conseil(nom, e)
                    tk.Label(l, text=detail + (("\n" + aide) if aide else ""), bg=PANNEAU2, fg=DISCRET, font=POLICE,
                             wraplength=px(260), justify="right").pack(side="right", padx=12, pady=7)
                problemes = sum(1 for _, e, _ in resultat["liste"] if e in ("erreur", "attention"))
                etat.configure(text="Tout fonctionne." if not problemes else
                               f"{problemes} point{'s' if problemes > 1 else ''} à regarder.")
            attendre()
        bouton(cadre, "Relancer le diagnostic", lancer, fort=True).pack(side="right", padx=12, pady=5)
        lancer()

    def carte_mode_leger():
        """Mode léger (petits PC) : automatique, toujours ou jamais. Pris en compte au prochain démarrage."""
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
        actif = etat.get("choix") == "toujours" or (etat.get("choix") != "jamais" and etat.get("actif"))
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
            try:
                with open(fichier, encoding="utf-8") as f:
                    d = _json.load(f)
                d = d if isinstance(d, dict) else {}
            except (OSError, ValueError):
                d = {}
            d["choix"] = cle
            if cle == "jamais":
                d["actif"] = False
            try:
                with open(fichier, "w", encoding="utf-8") as f:
                    _json.dump(d, f, ensure_ascii=False)
                note.configure(text="Le réacteur change dans quelques secondes ; le reste au prochain démarrage de Jarvis "
                                    "(dis « Jarvis, redémarre »).")
            except OSError:
                note.configure(text="Je n'ai pas pu enregistrer ce choix.")
        choix(cadre, noms.get(etat.get("choix", "auto"), "Automatique"), list(noms.values()), changer).pack(
            side="right", padx=12, pady=4)

    def page_systeme():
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
            if not messagebox.askyesno("Jarvis", "Remettre cette sauvegarde ? Tes réglages, profils, mémoires, rappels et "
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
        vider()
        titre("À propos")
        for texte in (f"Jarvis, version {jarvis_claude.VERSION}", "Assistant vocal pour Windows, par TonyNio.",
                      "Licence PolyForm Strict 1.0.0.", "github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio"):
            tk.Label(page, text=texte, bg=PANNEAU, fg=TEXTE if texte.startswith("Jarvis") else DISCRET,
                     font=POLICE_TITRE if texte.startswith("Jarvis") else POLICE).pack(anchor="w", padx=22, pady=3)
        section("Mises à jour")
        cadre = ligne()
        etat = tk.Label(cadre, text="Vérifie s'il existe une version plus récente sur GitHub.", bg=PANNEAU2, fg=TEXTE,
                        font=POLICE, wraplength=px(330), justify="left")
        etat.pack(side="left", padx=12, pady=9)
        boites = tk.Frame(cadre, bg=PANNEAU2)
        boites.pack(side="right", padx=8)
        resultat = {}

        def installer():
            import jarvis_maj
            version = resultat.get("version", "")
            if not messagebox.askyesno("Jarvis", f"Installer la version {version} maintenant ?\n\nJarvis va se fermer "
                                                 "quelques instants puis redémarrer. Tes réglages, ta mémoire, tes rappels, "
                                                 "tes listes et tes profils sont gardés.", parent=racine):
                return
            etat.configure(text="Téléchargement de la mise à jour…")

            def travail():
                try:
                    resultat["installation"] = jarvis_maj.installer()
                except Exception as erreur:
                    resultat["installation"] = f"Mise à jour impossible : {erreur}"
            threading.Thread(target=travail, daemon=True).start()

            def attendre():
                if "installation" in resultat:
                    etat.configure(text=resultat["installation"])
                else:
                    racine.after(300, attendre)
            attendre()

        def verifier():
            import jarvis_maj
            etat.configure(text="Je regarde sur GitHub…")
            for w in boites.winfo_children():
                w.destroy()
            resultat.clear()

            def travail():
                try:
                    trouve = jarvis_maj.verifier()
                    resultat["version"] = trouve[0] if trouve else None
                    resultat["titre"] = trouve[1] if trouve else ""
                except Exception:
                    resultat["erreur"] = True
                resultat["fini"] = True
            threading.Thread(target=travail, daemon=True).start()

            def attendre():
                if not resultat.get("fini"):
                    racine.after(250, attendre)
                    return
                if resultat.get("erreur"):
                    etat.configure(text="Je n'arrive pas à joindre GitHub pour le moment. Réessaie plus tard.")
                    bouton(boites, "Réessayer", verifier).pack(side="right", padx=4, pady=5)
                elif resultat.get("version"):
                    etat.configure(text=f"La version {resultat['version']} est disponible"
                                        + (f" : {resultat['titre']}." if resultat.get("titre") else "."))
                    bouton(boites, "Installer", installer, fort=True).pack(side="right", padx=4, pady=5)
                else:
                    etat.configure(text=f"Jarvis est à jour : version {jarvis_maj.version_actuelle()}.")
                    bouton(boites, "Vérifier", verifier).pack(side="right", padx=4, pady=5)
            attendre()
        bouton(boites, "Vérifier les mises à jour", verifier, fort=True).pack(side="right", padx=4, pady=5)
        section("Désinstallation")
        cadre = ligne()
        tk.Label(cadre, text="Retirer Jarvis de ce PC, avec tout ce qui a été installé pour lui. Rien n'est supprimé "
                             "avant une dernière confirmation.", bg=PANNEAU2, fg=TEXTE, font=POLICE,
                 wraplength=px(330), justify="left").pack(side="left", padx=12, pady=9)

        def desinstaller():
            try:
                import jarvis_desinstaller
                jarvis_desinstaller.ouvrir(racine)
            except Exception as erreur:
                messagebox.showerror("Jarvis", f"La fenêtre de désinstallation n'a pas pu s'ouvrir : {erreur}", parent=racine)
        bouton(cadre, "Désinstaller Jarvis…", desinstaller).pack(side="right", padx=12, pady=5)

    def page_rapports():
        import json as _json
        import tempfile
        import jarvis_rapports
        import jarvis_rapports_ui
        vider()
        titre("Rapports", "Aider à améliorer Jarvis : ce que Jarvis envoie à son créateur, et quand. "
                          "Rien ne part sans votre accord, sauf un compteur anonyme que vous pouvez couper.")
        section("Ce que j'accepte d'envoyer")
        # (l'élément de droite est placé AVANT le texte : il garde toujours sa place, et le texte passe à la ligne)
        cadre = ligne()
        noms = list(jarvis_rapports.NIVEAUX.values())
        cles = list(jarvis_rapports.NIVEAUX)
        choix(cadre, jarvis_rapports.NIVEAUX[jarvis_rapports.niveau()], noms,
              lambda n: jarvis_rapports.choisir_niveau(cles[noms.index(n)])).pack(side="right", padx=12, pady=4)
        _texte_souple(tk.Label(cadre, text="Rapport toutes les heures, s'il y a du nouveau (technique : avec les réponses "
                                           "aux demandes confiées à Claude ou en erreur ; complet : toutes les conversations)",
                               wraplength=px(330), justify="left", anchor="w", bg=PANNEAU2, fg=TEXTE, font=POLICE))
        cadre = ligne()
        interrupteur(cadre, jarvis_rapports.valeur("compteur", True),
                     lambda v: jarvis_rapports.regler("compteur", bool(v))).pack(side="right", padx=12)
        _texte_souple(tk.Label(cadre, text="Compteur anonyme (combien de personnes utilisent Jarvis, sur quel "
                                           "type de PC, et si l'écoute Parakeet s'est bien installée)",
                               wraplength=px(400), justify="left", anchor="w", bg=PANNEAU2, fg=TEXTE, font=POLICE))
        cadre = ligne()
        interrupteur(cadre, jarvis_rapports.valeur("testeur", False),
                     lambda v: jarvis_rapports.regler("testeur", bool(v))).pack(side="right", padx=12)
        _texte_souple(tk.Label(cadre, text="Je veux tester les nouvelles versions en avance", wraplength=px(400),
                               justify="left", anchor="w", bg=PANNEAU2, fg=TEXTE, font=POLICE))
        cadre = ligne()
        interrupteur(cadre, jarvis_rapports.valeur("annonces", True),
                     lambda v: jarvis_rapports.regler("annonces", bool(v))).pack(side="right", padx=12)
        _texte_souple(tk.Label(cadre, text="Annonces de Jarvis : une courte phrase signée du créateur, dite une seule fois "
                                           "(rien n'est envoyé)",
                               wraplength=px(400), justify="left", anchor="w", bg=PANNEAU2, fg=TEXTE, font=POLICE))
        tk.Label(page, text="Pour signaler un problème ou proposer une amélioration : rubrique Aide.", bg=PANNEAU,
                 fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(6, 0))
        section("Mes données")

        def voir():
            rap, n = jarvis_rapports.construire_rapport()
            chemin = os.path.join(tempfile.gettempdir(), "Jarvis - prochain rapport.json")
            with open(chemin, "w", encoding="utf-8") as f:
                _json.dump(rap, f, ensure_ascii=False, indent=2)
            os.startfile(chemin)

        def effacer():
            if not messagebox.askyesno("Jarvis", "Effacer tout ce qui a été envoyé depuis ce PC, et le journal en "
                                                 "attente sur ce PC ?", parent=racine):
                return
            ok = jarvis_rapports.effacer_mes_donnees()
            messagebox.showinfo("Jarvis", "C'est fait : vos données sont effacées." if ok else
                                "Le journal de ce PC est vidé, mais le dépôt n'a pas répondu (Internet ?). "
                                "Réessayez plus tard.", parent=racine)
        cadre = ligne()
        bouton(cadre, "Voir ce qui partirait", voir).pack(side="left", padx=12, pady=8)
        bouton(cadre, "Effacer mes données", effacer).pack(side="left", pady=8)
        bouton(cadre, "Page d'information", jarvis_rapports_ui.ouvrir_page_info).pack(side="left", padx=12, pady=8)
        # Jarvis 2 : le détail (une vingtaine de lignes) se déplie d'un clic, au lieu de remplir la page
        bloc_detail = tk.Frame(page, bg=PANNEAU)
        bloc_detail.pack(anchor="w", fill="x", padx=22, pady=(8, 12))
        texte_detail = tk.Label(bloc_detail, text=jarvis_rapports_ui.DETAIL, bg=PANNEAU, fg=DISCRET, font=POLICE,
                                wraplength=px(520), justify="left")
        tete_detail = tk.Label(bloc_detail, text="▸  Ce que contient chaque rapport", bg=PANNEAU, fg=ACCENT,
                               font=POLICE, cursor="hand2", anchor="w")
        tete_detail.pack(anchor="w")

        detail_ouvert = {"oui": False}

        def basculer_detail(_e=None):
            if detail_ouvert["oui"]:
                texte_detail.pack_forget()
                tete_detail.configure(text="▸  Ce que contient chaque rapport")
            else:
                texte_detail.pack(anchor="w", pady=(6, 0))
                tete_detail.configure(text="▾  Ce que contient chaque rapport")
            detail_ouvert["oui"] = not detail_ouvert["oui"]
        tete_detail.bind("<Button-1>", basculer_detail)

        # Les dernières demandes dites à voix haute sont gardées sur ce PC (jamais envoyées) pour régler l'écoute
        section("Mes enregistrements de voix")
        dossier_sons = jarvis_config.chemin("enregistrements")

        def nombre_sons():
            try:
                return sum(1 for f in os.listdir(dossier_sons) if f.endswith(".wav"))
            except OSError:
                return 0

        texte_sons = tk.StringVar(racine)

        def maj_sons():
            n = nombre_sons()
            texte_sons.set(f"Jarvis garde sur ce PC le son de vos dernières demandes ({n} en ce moment), avec ce qu'il "
                           "a compris. Ils servent seulement à améliorer son écoute, ne quittent jamais ce PC, et les plus "
                           "anciens s'effacent tout seuls.")

        def effacer_sons():
            if not messagebox.askyesno("Jarvis", "Effacer tous les enregistrements de vos demandes gardés sur ce PC ?",
                                       parent=racine):
                return
            import shutil
            shutil.rmtree(dossier_sons, ignore_errors=True)
            try:
                os.remove(jarvis_config.chemin("derniere_demande.wav"))
            except OSError:
                pass
            maj_sons()
            messagebox.showinfo("Jarvis", "C'est fait : les enregistrements sont effacés." if not nombre_sons() else
                                "Une partie n'a pas pu être effacée (un fichier est en cours d'écriture). Réessayez.",
                                parent=racine)
        maj_sons()
        cadre = ligne()
        bouton(cadre, "Effacer mes enregistrements", effacer_sons).pack(side="right", padx=12, pady=8)
        tk.Label(cadre, textvariable=texte_sons, wraplength=px(300), justify="left", bg=PANNEAU2, fg=TEXTE,
                 font=POLICE).pack(side="left", padx=12, pady=9)

    def page_comptes():
        vider()
        try:
            qui = jarvis_profils.prenom_actif() or ""
        except Exception:
            qui = ""
        titre("Comptes" + (f" de {qui}" if qui else ""),
              "Chaque profil a sa boîte mail et son agenda, et ne voit que les siens : ici, ceux du profil en cours. "
              "Les liens et les mots de "
              "passe restent sur ce PC, dans le coffre de Windows.")
        try:
            import jarvis_enfant
            reserve = jarvis_enfant.actif() or jarvis_extras.invite()
        except Exception:
            reserve = False
        if reserve:
            tk.Label(page, text="Ces réglages sont réservés aux parents : ils ne s'ouvrent pas en mode enfant ni en "
                                "mode invité.", bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520),
                     justify="left").pack(anchor="w", padx=22, pady=12)
            return

        def carte(texte, sous, libelle, action, fort):
            cadre = ligne()
            gauche = tk.Frame(cadre, bg=PANNEAU2)
            gauche.pack(side="left", padx=12, pady=9)
            tk.Label(gauche, text=texte, bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 10), wraplength=px(300),
                     justify="left").pack(anchor="w")
            if sous:
                tk.Label(gauche, text=sous, bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(300),
                         justify="left").pack(anchor="w")
            bouton(cadre, libelle, action, fort=fort).pack(side="right", padx=12, pady=8)

        section("Agenda")
        try:
            import jarvis_agenda_ui
            relie = jarvis_agenda_ui.relie()
            service = jarvis_agenda_ui.nom_service(jarvis_agenda_ui.service_relie())
            foyer = jarvis_agenda_ui.agenda_du_foyer()
            carte(("✓ Agenda " + service + " relié." if service else "✓ Un agenda est relié.") if relie
                  else "Tu lis l'agenda du foyer." if foyer else "Aucun agenda relié.",
                  "« Qu'est-ce que j'ai demain ? », rappel la veille au soir." if relie else
                  "Tu peux relier le tien : Google Agenda, Outlook, iCloud ou un autre." if foyer else
                  "Google Agenda, Outlook, iCloud ou un autre.",
                  "Changer ou retirer" if relie else "Relier mon agenda", jarvis_agenda_ui.ouvrir, not relie)
        except Exception as erreur:
            print("Réglages (agenda) :", erreur)
        section("Boîte mail")
        try:
            import jarvis_mails
            import jarvis_mails_ui
            adresse = jarvis_mails_ui.compte_relie()
            nom = jarvis_mails.reglages(adresse)["nom"] if adresse else ""
            carte(("✓ " + adresse) if adresse else "Aucune boîte mail reliée.",
                  (("Autre messagerie" if nom == "ta messagerie" else "Boîte mail " + nom)
                   + " reliée. « Est-ce que j'ai des nouveaux mails ? »") if adresse else
                  "Gmail, Orange, Free, La Poste, Yahoo, iCloud ou une autre.",
                  "Changer ou retirer" if adresse else "Relier ma boîte mail", jarvis_mails_ui.ouvrir, not adresse)
        except Exception as erreur:
            print("Réglages (mails) :", erreur)
        section("Téléphone (Telegram)")
        try:
            import jarvis_telegram
            import jarvis_telegram_ui
            if jarvis_telegram_ui.deja_relie():
                robot = jarvis_telegram.reglages().get("robot")

                def deconnecter_telegram():
                    if messagebox.askyesno("Jarvis", "Déconnecter Telegram ?\n\nJarvis ne répondra plus à ton robot, et "
                                                     "la clé sera retirée du coffre de Windows.", parent=racine):
                        jarvis_telegram.oublier()
                        page_comptes()
                carte("✓ Telegram relié" + (f" (robot @{robot})" if robot else "") + ".",
                      "Écris ou envoie un vocal à ton robot, même loin de la maison : Jarvis te demande toujours de "
                      "confirmer, et répond par écrit. Pour tout ce PC.",
                      "Déconnecter", deconnecter_telegram, False)
            else:
                carte("Telegram n'est pas relié.",
                      "Parle à Jarvis depuis ton téléphone, même loin de la maison : par écrit ou en vocal. Gratuit.",
                      "Me guider pas à pas", jarvis_telegram_ui.ouvrir, True)
        except Exception as erreur:
            print("Réglages (Telegram) :", erreur)
        section("Navigateur")
        try:
            import jarvis_web
            nav = jarvis_web.navigateur_par_defaut()
            carte(nav["nom"], "C'est le navigateur choisi dans Windows. Jarvis l'utilise pour « ouvre le navigateur » "
                              "et « où j'en étais ? ».",
                  "Changer dans Windows", lambda: os.startfile("ms-settings:defaultapps"), False)
        except Exception as erreur:
            print("Réglages (navigateur) :", erreur)
        bas = tk.Frame(page, bg=PANNEAU)
        bas.pack(fill="x", padx=18, pady=(14, 4))
        bouton(bas, "Actualiser", page_comptes).pack(side="left")
        tk.Label(page, text="À la voix : « relie mon agenda », « relie mes mails », « connecte Telegram ».", bg=PANNEAU, fg=DISCRET,
                 font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=8)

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
                        "Jarvis", "La mémoire n'est pas encore dans Obsidian : relie d'abord ton coffre (bouton « Me guider "
                                  "pas à pas »).", parent=racine))
            except Exception as erreur:
                print("Réglages (ouvrir la mémoire) :", erreur)
        threading.Thread(target=tache, daemon=True).start()

    def bloc_obsidian():
        carte = carte_action
        try:
            import jarvis_enfant
            if jarvis_enfant.actif() or jarvis_extras.invite():
                section("Obsidian : le cerveau de Jarvis")
                tk.Label(page, text="Réservé aux parents : ne s'ouvre pas en mode enfant ni en mode invité.", bg=PANNEAU,
                         fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=6)
                return
        except Exception:
            pass
        section("Réglages d'Obsidian")
        try:
            import jarvis_obsidian
            ob = jarvis_obsidian.reglages()

            def choisir_dossier():
                depart = ob["dossier"] if os.path.isdir(ob["dossier"]) else os.path.join(os.path.expanduser("~"), "Documents")
                chemin = filedialog.askdirectory(parent=racine, title="Choisir le dossier de mes notes (coffre Obsidian)",
                                                 initialdir=depart if os.path.isdir(depart) else None, mustexist=True)
                if not chemin:
                    return False
                chemin = os.path.normpath(chemin)
                refus = jarvis_obsidian.dossier_refuse(chemin)
                if refus:
                    messagebox.showwarning("Jarvis", refus, parent=racine)
                    return False
                if not jarvis_obsidian.est_coffre(chemin) and not messagebox.askyesno(
                        "Jarvis", "Ce dossier n'est pas un coffre Obsidian (il n'a pas de dossier « .obsidian »).\n\n"
                                  "Jarvis peut quand même y écrire et y chercher des notes (fichiers .md). Le garder ?",
                        parent=racine):
                    return False
                jarvis_obsidian.regler(dossier=chemin)
                return True

            def revenir():
                """La page est refaite : on reste sur le réglage Obsidian (sinon elle remonte tout en haut)."""
                try:
                    aller("Mémoire", "Notes Obsidian : Jarvis écrit et cherche dans mes notes")
                except Exception:
                    page_memoire()

            def guide_obsidian():
                """Le guide pas à pas (fenêtre à part) ; quand il active les notes, la page se met à jour toute seule."""
                avant = jarvis_obsidian.reglages()
                __import__("jarvis_guide_obsidian").ouvrir()
                fin = time.time() + 1800

                def guetter():
                    try:
                        if not racine.winfo_exists():
                            return
                    except Exception:
                        return
                    if jarvis_obsidian.reglages() != avant:
                        revenir()
                    elif time.time() < fin:
                        racine.after(1500, guetter)
                racine.after(1500, guetter)

            def basculer_obsidian(v):
                if v and not os.path.isdir(jarvis_obsidian.reglages()["dossier"]):
                    guide_obsidian()                 # première fois : le guide explique tout, pas à pas
                    racine.after(10, revenir)        # l'interrupteur reste éteint tant que le guide n'a pas fini
                    return
                jarvis_obsidian.regler(actif=v)
                racine.after(10, revenir)

            def changer_dossier():
                if choisir_dossier():
                    racine.after(10, revenir)

            cadre = ligne()
            gauche = tk.Frame(cadre, bg=PANNEAU2)
            gauche.pack(side="left", padx=12, pady=9)
            tk.Label(gauche, text="Notes Obsidian : Jarvis écrit et cherche dans mes notes", bg=PANNEAU2, fg=TEXTE,
                     font=("Segoe UI Semibold", 10), wraplength=px(300), justify="left").pack(anchor="w")
            tk.Label(gauche, text=("« Note dans mes notes : … », « cherche dans mes notes … », « ouvre ma note du jour ». "
                                   "Jarvis ajoute seulement à la fin de la note du jour : il n'efface jamais rien."
                                   + (" Son cerveau est aussi dans le dossier « Mémoire de Jarvis » : une note par "
                                      "thème, reliées entre elles. Ce que tu y effaces, il l'oublie ; ce que tu y "
                                      "ajoutes, il le retient." if jarvis_obsidian.obsidian_installe()
                                      else ""))
                     if ob["actif"] else
                     "Éteint : « note dans mes notes » va dans les notes habituelles de Jarvis. Obsidian n'a pas besoin "
                     "d'être installé : un coffre est un simple dossier de notes.",
                     bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(300), justify="left").pack(anchor="w")
            interrupteur(cadre, ob["actif"], basculer_obsidian).pack(side="right", padx=12)
            carte("Besoin d'aide ?", "Le guide explique tout, pas à pas : installer Obsidian, créer ton coffre, "
                  "faire un essai.", "Me guider pas à pas", guide_obsidian, not ob["actif"])
            if ob["actif"] and os.path.isdir(ob["dossier"]):      # la configuration est finie : comment s'en servir
                carte("Comment utiliser Obsidian", "Tes notes, la mémoire de Jarvis, ses thèmes : comment les lire, les "
                      "modifier et les ranger.", "Comment ça marche", lambda: __import__("jarvis_aide_obsidian").ouvrir(),
                      True)
            if ob["dossier"]:
                present = os.path.isdir(ob["dossier"])
                carte("Dossier : " + (os.path.basename(ob["dossier"].rstrip("\\/")) or ob["dossier"]),
                      ob["dossier"] + ("" if present else "  (introuvable : disque débranché ?)"),
                      "Changer de dossier", changer_dossier, not present)
        except Exception as erreur:
            print("Réglages (Obsidian) :", erreur)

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
                tk.Label(page, text="Rien pour l'instant. Dis « Jarvis, retiens que… », ou écris-le dans la case.",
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
        titre("Mémoire de Jarvis", "Ce que Jarvis retient de toi et de ta famille. Avec Obsidian, sa mémoire devient un "
                                   "vrai cerveau de notes : tu peux la lire, la modifier, et voir en graphique comment "
                                   "tout est relié.")
        relie = obsidian_relie()
        vedette = carte_lumineuse("obsidian") if not relie else tk.Frame(ligne(), bg=PANNEAU2)
        if relie:
            vedette.pack(fill="x", padx=12, pady=9)
        tk.Label(vedette, text="Obsidian : le cerveau de Jarvis", bg=PANNEAU2, fg=TEXTE, font=(HUD, 14)).pack(anchor="w")
        tk.Label(vedette, text=("✓ Relié : sa mémoire est rangée dans ton coffre, une note par thème, une par personne ou "
                                "chose qu'il connaît, et un journal de ce qu'il apprend chaque jour."
                                if relie else
                                "Pas encore relié. Obsidian est gratuit : avec lui, tu vois tout ce que Jarvis sait, tu le "
                                "corriges en écrivant, et la vue graphique montre la toile de ses souvenirs."),
                 bg=PANNEAU2, fg="#5FBF7F" if relie else TEXTE, font=("Segoe UI Semibold", 10) if relie else POLICE,
                 wraplength=px(470), justify="left").pack(anchor="w", pady=(3, 0))
        rv = tk.Frame(vedette, bg=PANNEAU2)
        rv.pack(anchor="w", pady=(10, 0))
        if relie:
            bouton(rv, "Ouvrir sa mémoire dans Obsidian", ouvrir_memoire_obsidian, fort=True).pack(side="left", padx=(0, 8))
            bouton(rv, "Comment ça marche", lambda: __import__("jarvis_aide_obsidian").ouvrir()).pack(side="left")
        else:
            bouton(rv, "Me guider pas à pas", lambda: __import__("jarvis_guide_obsidian").ouvrir(), fort=True).pack(side="left")
        bloc_obsidian()
        bloc_retenu()

    def page_accueil():
        vider()
        try:
            qui = jarvis_profils.prenom_actif() or ""
        except Exception:
            qui = ""
        titre("Bonjour" + (" " + qui if qui else ""),
              "Tous les réglages de Jarvis, rangés par thème. Commence par les deux essentiels : son cerveau (les "
              "assistants IA) et sa mémoire.")
        try:
            import jarvis_enfant
            reserve = jarvis_enfant.actif() or jarvis_extras.invite()
        except Exception:
            reserve = False
        section("L'essentiel")
        try:
            import jarvis_assistants as ja_
            gemini_ok = any(c_.get("fournisseur") == "gemini" for c_ in ja_.charger().get("comptes", []))
        except Exception:
            gemini_ok = True
        claude_ok = _claude_relie()          # Jarvis 2 : Claude relié -> Gemini n'est qu'un secours, sans carte qui brille
        ca = (carte_lumineuse("gemini") if (not gemini_ok and not claude_ok and not reserve)
              else tk.Frame(ligne(), bg=PANNEAU2))
        if gemini_ok or claude_ok or reserve:
            ca.pack(fill="x", padx=12, pady=9)
        tk.Label(ca, text="Assistants IA : le cerveau de Jarvis", bg=PANNEAU2, fg=TEXTE, font=(HUD, 14)).pack(anchor="w")
        tk.Label(ca, text=("✓ Gemini est connecté. Claude, s'il est installé, reste le premier interrogé."
                           if gemini_ok else
                           "✓ Claude est relié : c'est lui qui répond. Gemini (gratuit) peut servir de secours "
                           "quand Claude atteint sa limite."
                           if claude_ok else
                           "Gemini n'est pas encore connecté : c'est gratuit, et je te guide pas à pas. Sans assistant "
                           "IA, Jarvis ne fait que les commandes simples."),
                 bg=PANNEAU2, fg="#5FBF7F" if (gemini_ok or claude_ok) else TEXTE,
                 font=("Segoe UI Semibold", 10) if (gemini_ok or claude_ok) else POLICE,
                 wraplength=px(470), justify="left").pack(anchor="w", pady=(3, 0))
        ra = tk.Frame(ca, bg=PANNEAU2)
        ra.pack(anchor="w", pady=(10, 0))
        if not gemini_ok and not reserve:
            bouton(ra, "Connecter Gemini", lambda: __import__("jarvis_guide_ia").ouvrir(),
                   fort=not claude_ok).pack(side="left", padx=(0, 8))
        bouton(ra, "Ouvrir Assistants IA", lambda: aller("Assistants"), fort=gemini_ok or claude_ok).pack(side="left")
        relie = obsidian_relie()
        # Jarvis 2 : la mémoire marche toute seule ; Obsidian est une option pour la voir en notes (sans carte qui brille)
        co = tk.Frame(ligne(), bg=PANNEAU2)
        co.pack(fill="x", padx=12, pady=9)
        tk.Label(co, text="Mémoire de Jarvis", bg=PANNEAU2, fg=TEXTE, font=(HUD, 14)).pack(anchor="w")
        tk.Label(co, text=("✓ Jarvis retient tout seul ce qui compte pour toi, et Obsidian est relié : tu lis et "
                           "corriges sa mémoire en notes." if relie else
                           "Jarvis retient tout seul ce qui compte pour toi. En option : relie Obsidian (gratuit) "
                           "pour lire, corriger et voir sa mémoire en graphique."),
                 bg=PANNEAU2, fg="#5FBF7F" if relie else TEXTE, font=("Segoe UI Semibold", 10) if relie else POLICE,
                 wraplength=px(470), justify="left").pack(anchor="w", pady=(3, 0))
        ro = tk.Frame(co, bg=PANNEAU2)
        ro.pack(anchor="w", pady=(10, 0))
        bouton(ro, "Ouvrir Mémoire", lambda: aller("Mémoire"), fort=True).pack(side="left", padx=(0, 8))
        if relie:
            bouton(ro, "Ouvrir dans Obsidian", ouvrir_memoire_obsidian).pack(side="left")
        elif not reserve:
            bouton(ro, "Relier Obsidian", lambda: __import__("jarvis_guide_obsidian").ouvrir()).pack(side="left")
        section("Tous les réglages")
        grille = tk.Frame(page, bg=PANNEAU)
        grille.pack(fill="x", padx=px(20), pady=(2, 10))
        for col_ in (0, 1):
            grille.columnconfigure(col_, weight=1, uniform="tuiles")
        RESUMES = (("Voix et son", "La voix de Jarvis, le micro, le mot d'appel, les bips, la conversation vocale."),
                   ("Apparence", "Le thème du réacteur, ses couleurs, sa taille, le mode nuit, l'ancien ou le nouveau réacteur."),
                   ("Personnes", "Les profils de la famille, le mode enfant, l'agenda et les mails."),
                   ("Vie privée", "L'historique des demandes, les rapports envoyés au créateur."),
                   ("Mon PC", "Le démarrage, les alertes et automatismes, la vitesse (Mode léger), la sauvegarde, la santé du PC."),
                   ("Aide", "Écrire au créateur, toutes les commandes vocales."),
                   ("À propos", "La version, les mises à jour, la désinstallation."))
        for i_, (cat_, resume) in enumerate(RESUMES):
            tuile = tk.Frame(grille, bg=PANNEAU2, highlightthickness=1, highlightbackground=_hex(_melange(_rgb(BORD), _rgb(accent["c"]), 0.25)),
                             cursor="hand2")
            tuile.grid(row=i_ // 2, column=i_ % 2, sticky="nsew", padx=px(4), pady=px(4))
            haut_t = tk.Frame(tuile, bg=PANNEAU2, cursor="hand2")
            haut_t.pack(fill="x", padx=12, pady=(10, 0))
            ic_t = tk.Label(haut_t, text=icones.get(cat_, ""), bg=PANNEAU2, fg=accent["c"], font=("Segoe MDL2 Assets", 13), cursor="hand2")
            ic_t.pack(side="left")
            nom_t = tk.Label(haut_t, text=LIBELLES.get(cat_, cat_), bg=PANNEAU2, fg=TEXTE, font=(HUD, 12), cursor="hand2")
            nom_t.pack(side="left", padx=(8, 0))
            fl_t = tk.Label(haut_t, text="›", bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 14), cursor="hand2")
            fl_t.pack(side="right")
            res_t = tk.Label(tuile, text=resume, bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9), justify="left", anchor="w",
                             cursor="hand2")
            res_t.pack(fill="x", padx=12, pady=(3, 11))
            res_t.bind("<Configure>", lambda e, l_=res_t: _plier(l_, max(px(80), e.width - 4)), add="+")
            for w_ in (tuile, haut_t, ic_t, nom_t, fl_t, res_t):
                w_.bind("<Button-1>", lambda e, c_=cat_: aller(c_))
                w_.bind("<Enter>", lambda e, tu_=tuile, f_=fl_t: (tu_.configure(highlightbackground=accent["c"]), f_.configure(fg=accent["c"])))
                w_.bind("<Leave>", lambda e, tu_=tuile, f_=fl_t: (tu_.configure(highlightbackground=_hex(_melange(_rgb(BORD), _rgb(accent["c"]), 0.25))),
                                                                  f_.configure(fg=DISCRET)))
        tk.Label(page, text="Astuce : tape un mot dans « Rechercher un réglage », en haut à gauche, pour aller tout droit au "
                            "bon endroit. Tout s'applique tout de suite, sauf mention « au prochain démarrage ».",
                 bg=PANNEAU, fg=DISCRET, font=("Segoe UI", 9), wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(4, 14))

    claude_en_cours = {"v": False}

    def page_claude():
        """(Ancien onglet « Claude » : désormais en haut de l'onglet Assistants. Gardé pour les anciens appels.)"""
        ouvrir_assistants()

    def bloc_claude():
        """Claude, l'assistant principal : état, installation, connexion du compte. En haut de l'onglet Assistants."""
        import webbrowser
        import jarvis_claude_reglages as cr
        section("Claude, l'assistant principal")
        tk.Label(page, text="Avec un abonnement Claude, Jarvis répond à n'importe quelle question et agit sur ton PC. "
                            "Ici, tu peux l'installer et relier ton compte, sans refaire l'installation.",
                 bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22,
                                                                                               pady=(0, 4))
        carte_etat = ligne()
        corps = tk.Frame(carte_etat, bg=PANNEAU2)
        corps.pack(fill="x", padx=12, pady=9)
        t_titre = tk.Label(corps, text="Je regarde où en est Claude…", bg=PANNEAU2, fg=TEXTE,
                           font=("Segoe UI Semibold", 10), wraplength=px(480), justify="left")
        t_titre.pack(anchor="w")
        t_sous = tk.Label(corps, text="", bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(480), justify="left")
        t_sous.pack(anchor="w", pady=(2, 0))
        t_message = tk.Label(corps, text="", bg=PANNEAU2, fg=accent["c"], font=POLICE, wraplength=px(480), justify="left")
        t_message.pack(anchor="w", pady=(6, 0))
        boutons = tk.Frame(page, bg=PANNEAU)
        boutons.pack(fill="x", padx=18, pady=(6, 2))

        def vivante():
            try:
                return t_titre.winfo_exists()
            except Exception:
                return False

        def dans_fenetre(f):
            try:
                racine.after(0, lambda: vivante() and f())
            except Exception:
                pass

        def afficher(etat_claude, message=""):
            if not vivante():
                return
            titre_txt, sous_txt = cr.TEXTES[etat_claude]
            t_titre.configure(text=titre_txt)
            t_sous.configure(text=sous_txt)
            t_message.configure(text=message)
            for w in boutons.winfo_children():
                w.destroy()
            if claude_en_cours["v"]:
                return
            if etat_claude == "absent":
                bouton(boutons, "Installer Claude", installer_claude, fort=True).pack(side="left", padx=2)
                bouton(boutons, "Prendre un abonnement", lambda: webbrowser.open(cr.ADRESSE_ABONNEMENT)).pack(
                    side="left", padx=8)
            elif etat_claude == "deconnecte":
                bouton(boutons, "Connecter mon compte", connecter_claude, fort=True).pack(side="left", padx=2)
                bouton(boutons, "Prendre un abonnement", lambda: webbrowser.open(cr.ADRESSE_ABONNEMENT)).pack(
                    side="left", padx=8)
            else:
                bouton(boutons, "Changer de compte", changer_compte).pack(side="left", padx=2)
            bouton(boutons, "Actualiser", verifier).pack(side="left", padx=8)

        def verifier(message=""):
            t_titre.configure(text="Je regarde où en est Claude…")
            t_sous.configure(text="")

            def travail():
                e = cr.etat()
                dans_fenetre(lambda: afficher(e, message))
            threading.Thread(target=travail, daemon=True).start()

        def occupe(texte):
            claude_en_cours["v"] = True
            try:
                for w in boutons.winfo_children():
                    w.destroy()
                t_message.configure(text=texte)
            except tk.TclError:        # 14/12/2026 (PC b66ec1) : la page a été refermée entre-temps
                pass

        def fini(ok, message, redemarrer=False):
            claude_en_cours["v"] = False
            if ok and redemarrer:
                def relancer():
                    if messagebox.askyesno("Jarvis", message + "\n\nJarvis doit redémarrer pour utiliser Claude. "
                                                      "Redémarrer maintenant ?", parent=racine):
                        racine.destroy()
                        jarvis_claude.redemarrer()
                    else:
                        verifier(message)
                dans_fenetre(relancer)
            else:
                dans_fenetre(lambda: verifier(message))

        def accord_claude():
            """1.86 : l'accord au moment de brancher Claude (plus de carte « Étape 1 » à part)."""
            return messagebox.askyesno(
                "Jarvis", "Brancher Claude ?\n\nQuand Jarvis lui pose une question, le texte de ta question est envoyé "
                          "par Internet à Anthropic. Quand tu lui demandes d'agir sur ton PC (ouvrir, chercher, ranger), "
                          "Claude n'utilise que ce qu'il faut pour le faire.\n\nTu es d'accord ?", parent=racine)

        def installer_claude():
            if not accord_claude():
                return
            if not messagebox.askyesno("Jarvis", "Installer Claude Code (le programme officiel d'Anthropic, environ "
                                                 "370 Mo) ? Cela prend plusieurs minutes.\n\nIl faut un abonnement "
                                                 "Claude (Pro ou supérieur) pour l'utiliser.", parent=racine):
                return
            occupe("Installation de Claude en cours, plusieurs minutes… Tu peux continuer à utiliser Jarvis.")

            def travail():
                ok, message = cr.installer()
                if not ok:
                    return fini(False, message)
                dans_fenetre(lambda: t_message.configure(text="Claude est installé. Connexion de ton compte…"))
                ok2, message2 = cr.connecter()
                fini(ok2, message2 if ok2 else message + " " + message2, redemarrer=ok2)
            threading.Thread(target=travail, daemon=True).start()

        def connecter_claude():
            if not accord_claude():
                return
            occupe("Ton navigateur s'ouvre sur la page de connexion de Claude : connecte-toi puis accepte "
                   "l'autorisation. J'attends (5 minutes au plus)…")

            def travail():
                ok, message = cr.connecter()
                fini(ok, message, redemarrer=ok)
            threading.Thread(target=travail, daemon=True).start()

        def changer_compte():
            if not messagebox.askyesno("Jarvis", "Délier le compte Claude de ce PC, puis en connecter un autre ?",
                                       parent=racine):
                return
            occupe("Changement de compte…")

            def travail():
                cr.deconnecter()
                ok, message = cr.connecter()
                fini(ok, message, redemarrer=ok)
            threading.Thread(target=travail, daemon=True).start()

        if claude_en_cours["v"]:
            afficher("absent" if not cr.installe() else "deconnecte", "Une opération est déjà en cours…")
            for w in boutons.winfo_children():
                w.destroy()
        else:
            verifier()
        tk.Label(page, text="À la voix : « premiers pas » rappelle ce que Claude apporte.", bg=PANNEAU, fg=DISCRET,
                 font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=8)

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
        section("IA locale : une IA sur ton PC")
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
        texte(cl, "Elle marche sans Internet, gratuitement et sans limite, et rien ne sort de ton PC. En échange, elle "
                  "utilise la mémoire et la puissance de ton PC quand elle répond, et elle ne peut pas chercher sur "
                  "Internet (pas d'actualités). Le guide t'explique tout avant d'installer quoi que ce soit.", haut=4)
        a = ia_locale_pc["analyse"]
        if a is None:
            texte(cl, "Je regarde ce que ton PC permet…", haut=8)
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
        """Connecter d'autres assistants IA (secours quand Claude n'est pas là ou a atteint sa limite)."""
        import webbrowser
        import time as _t
        import jarvis_assistants as ja
        vider()
        vue_autres = assistants_etat.get("vue_autres", False)
        if vue_autres:
            titre("Autres assistants IA", "Des assistants en ligne, gratuits ou payants, qui prennent le relais quand "
                                          "Claude, Gemini ou ton IA locale ne sont pas là.")
            bouton(page, "← Retour aux assistants",
                   lambda: (assistants_etat.update(vue_autres=False, fournisseur=None, message="", aller=True),
                            page_assistants())).pack(anchor="w", padx=22, pady=(0, 6))
        else:
          titre("Assistants IA",
              "Pas de Claude ? Branche Gemini : c'est un assistant IA gratuit mais limité, et je te guide pas à pas. "
              "Si tu as Claude (abonnement Pro), il reste le premier ; les autres prennent le relais quand il n'est "
              "pas disponible.")
        if assistants_etat["message"]:               # résultat de la dernière action, bien visible tout en haut
            tk.Label(page, text=assistants_etat["message"], bg=PANNEAU2, fg=accent["c"],
                     font=("Segoe UI Semibold", 10), wraplength=px(500), justify="left", padx=12, pady=8
                     ).pack(anchor="w", padx=22, pady=(4, 6))
        try:
            import jarvis_enfant
            if jarvis_enfant.actif() or jarvis_extras.invite():
                tk.Label(page, text="Ces réglages sont réservés aux parents : ils ne s'ouvrent pas en mode enfant ni "
                                    "en mode invité.", bg=PANNEAU, fg=DISCRET, font=POLICE, wraplength=px(520),
                         justify="left").pack(anchor="w", padx=22, pady=12)
                return
        except Exception:
            pass

        def texte(parent, contenu, fort=False, couleur=None, haut=0):
            tk.Label(parent, text=contenu, bg=PANNEAU2, fg=couleur or (TEXTE if fort else DISCRET),
                     font=("Segoe UI Semibold", 10) if fort else POLICE, wraplength=px(480),
                     justify="left").pack(anchor="w", pady=(haut, 0))

        def maj():
            """Redessine la page, seulement si on est encore dessus."""
            try:
                if courant.get("nom") == "Assistants":
                    page_assistants()
            except Exception:
                pass

        def plus_tard(f):
            try:
                racine.after(0, f)
            except Exception:
                pass

        d = ja.charger()

        if not vue_autres:
            gemini_ok = any(c.get("fournisseur") == "gemini" for c in d.get("comptes", []))
            lueur["gemini_absent"] = not gemini_ok
            section("Gemini : l'assistant gratuit pour commencer")
            if gemini_ok:
                cg = tk.Frame(ligne(), bg=PANNEAU2)
                cg.pack(fill="x", padx=12, pady=9)
            else:
                cg = carte_lumineuse()
            tk.Label(cg, text="Gemini (Google)", bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 14)).pack(anchor="w")
            if gemini_ok:
                texte(cg, "✓ Connecté", fort=True, couleur="#5FBF7F", haut=2)
            else:
                texte(cg, "Pas encore connecté : c'est le plus simple pour donner un cerveau à Jarvis.", fort=True, haut=2)
            texte(cg, "Gratuit, mais limité : Google fixe un nombre de questions par minute et par jour (cela peut "
                      "changer). Quand la limite est atteinte, Jarvis continue avec ce qu'il sait faire tout seul (heure, "
                      "météo, minuteurs, musique, applications) et réessaie plus tard.", haut=4)
            rg = tk.Frame(cg, bg=PANNEAU2)
            rg.pack(anchor="w", pady=(10, 0))
            bouton(rg, "Me guider pas à pas", lambda: __import__("jarvis_guide_ia").ouvrir(), fort=True
                   ).pack(side="left", padx=(0, 8))

            def ajouter_gemini():
                assistants_etat.update(fournisseur="gemini", message="", cle="", nom="", adresse="", modele="",
                                       avance=False, vers_etape2=True)
                maj()
            bouton(rg, "Ajouter un autre compte Gemini" if gemini_ok else "J'ai déjà ma clé : l'ajouter",
                   ajouter_gemini).pack(side="left")

            try:                                         # Claude en second (ancien onglet « Claude », rangé ici)
                bloc_claude()
            except Exception as erreur:
                print("Réglages (Claude) :", erreur)
            tk.Label(page, text="Pour profiter de tout le potentiel de Claude, il faut l'abonnement Claude Pro. Jarvis a "
                                "été développé à la base pour Claude.", bg=PANNEAU, fg=DISCRET, font=POLICE,
                     wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(2, 8))

            # --- 1.86 (demandé par TonyNio) : l'IA locale a sa propre carte, juste sous Claude
            carte_ia_locale(texte, maj, plus_tard)

            # --- 1.86 : les autres assistants s'ouvrent sur une page à eux (sans Gemini ni Claude)
            autres_ids = [f for f in ja.FOURNISSEURS if f["id"] not in ("gemini", "ollama")]
            branches_autres = sum(1 for f in autres_ids for c in d.get("comptes", []) if c.get("fournisseur") == f["id"])
            section("Autres assistants IA")
            ca = tk.Frame(ligne(), bg=PANNEAU2)
            ca.pack(fill="x", padx=12, pady=9)
            texte(ca, "Groq, Mistral, OpenRouter, Nova, ChatGPT (payant à l'usage) et d'autres, gratuits ou payants selon "
                      "l'assistant." + (f" {branches_autres} déjà ajouté(s) chez toi." if branches_autres else ""))
            bouton(ca, "Voir les autres assistants IA",
                   lambda: (assistants_etat.update(vue_autres=True, fournisseur=None, message="", aller=True), maj()),
                   fort=True).pack(anchor="w", pady=(6, 0))

            section("Comment ça marche")
            cc = tk.Frame(ligne(), bg=PANNEAU2)
            cc.pack(fill="x", padx=12, pady=9)
            texte(cc, "Claude reste l'assistant principal : Jarvis lui pose toujours la question en premier.")
            texte(cc, "Si Claude n'est pas installé, pas connecté, ou a atteint sa limite d'utilisation, Jarvis pose la "
                      "question au premier assistant de ta liste. S'il est lui aussi à court, il passe au suivant.",
                  haut=4)
            texte(cc, "Ces assistants répondent par du texte. Ils ne peuvent pas agir sur ton PC (ouvrir, modifier, "
                      "chercher sur ton ordinateur) : cela reste réservé à Claude.", haut=4)
            texte(cc, "Ils ne se connectent pas avec ton mot de passe, mais avec une « clé » que tu crées toi-même sur "
                      "le site de l'assistant : c'est expliqué quand tu l'ajoutes.", haut=4)
            texte(cc, "Ton accord est demandé au moment de brancher un assistant.", haut=4)

        # --- ajouter un assistant (Gemini, avec sa clé)
        if assistants_etat["fournisseur"]:
            section("Ajouter un assistant")
        marqueur = tk.Frame(page, bg=PANNEAU, height=1)
        marqueur.pack(fill="x")
        if assistants_etat.pop("aller", False):      # après un ajout : retour en haut de la page Assistants
            def _aller_haut():
                try:
                    page.update_idletasks()
                    toile.yview_moveto(0)
                except Exception:
                    pass
            racine.after(60, _aller_haut)
            racine.after(300, _aller_haut)
        if assistants_etat.pop("vers_etape2", False):    # on vient de choisir : on descend jusqu'au formulaire
            def _vers_form():
                try:
                    page.update_idletasks()
                    toile.yview_moveto(max(0.0, (marqueur.winfo_y() - px(30)) / max(1, page.winfo_reqheight())))
                except Exception:
                    pass
            racine.after(60, _vers_form)
            racine.after(300, _vers_form)
        f_choisi = ja.PAR_ID.get(assistants_etat["fournisseur"])
        def liste_autres():
            """Tous les autres assistants (Groq, Mistral, OpenRouter, Nova, Ollama, payants…) : repliés, tout en bas."""
            autres = [f for f in ja.FOURNISSEURS if f["id"] not in ("gemini", "ollama")]
            payants = [f for f in autres if f.get("groupe") == "payant"]
            gratuits = [f for f in autres if f.get("groupe") == "gratuit"]
            ouverts = assistants_etat.get("payants_ouverts", False)
            ouv = True
            branches = sum(1 for f in autres for c in d.get("comptes", []) if c.get("fournisseur") == f["id"])
            section("Autres assistants")
            c2 = tk.Frame(ligne(), bg=PANNEAU2)
            c2.pack(fill="x", padx=12, pady=9)
            texte(c2, "Choisis un assistant, puis suis les étapes : tu crées une clé sur son site, tu la colles "
                      "ici, Jarvis l'essaie." + (f" {branches} déjà ajouté(s) chez toi." if branches else ""))
            if not ouv:
                return
            texte(c2, "Les mentions « gratuit » et « payant » viennent des services eux-mêmes et peuvent changer : "
                      "vérifie sur leur site avant de donner une carte bancaire.", haut=6)
            for f in autres:
                if f.get("groupe") == "gratuit" and f is gratuits[0]:
                    section("Gratuits")
                if f.get("groupe") == "payant" and f is payants[0]:
                    connectes = sum(1 for p in payants for c in d.get("comptes", []) if c.get("fournisseur") == p["id"])
                    section("Payants (crédit ou abonnement nécessaire)")
                    cp = tk.Frame(ligne(), bg=PANNEAU2)
                    cp.pack(fill="x", padx=12, pady=9)
                    texte(cp, f"{len(payants)} assistants qui demandent de payer pour marcher"
                              + (f", dont {connectes} déjà ajouté(s) chez toi" if connectes else "") + ".")
                    bouton(cp, "Masquer" if ouverts else "Voir les assistants payants",
                           lambda: (assistants_etat.update(payants_ouverts=not ouverts), maj())).pack(anchor="w", pady=(6, 0))
                if f.get("groupe") == "autre" and (not payants or f is autres[-1]):
                    section("Autre service")
                if f.get("groupe") == "payant" and not ouverts:
                    continue
                cadre = ligne()
                g = tk.Frame(cadre, bg=PANNEAU2)
                g.pack(side="left", padx=12, pady=8)
                tk.Label(g, text=f["nom"], bg=PANNEAU2, fg=TEXTE, font=("Segoe UI Semibold", 10),
                         wraplength=px(290), justify="left").pack(anchor="w")
                tk.Label(g, text=f["gratuit"], bg=PANNEAU2, fg=DISCRET, font=POLICE, wraplength=px(290),
                         justify="left").pack(anchor="w")
                deja = [c for c in d.get("comptes", []) if c.get("fournisseur") == f["id"]]
                if deja:
                    prets = sum(1 for c in deja if c.get("actif", True))
                    tk.Label(g, text=("✓ Connecté" if len(deja) == 1 else f"✓ Connecté ({len(deja)} comptes)")
                             + ("" if prets == len(deja) else " (à vérifier dans la liste)"),
                             bg=PANNEAU2, fg="#5FBF7F", font=("Segoe UI Semibold", 10)).pack(anchor="w", pady=(2, 0))

                def choisir(i=f["id"]):
                    assistants_etat.update(fournisseur=i, message="", cle="", nom="", adresse="", modele="",
                                           avance=(i == "autre"), vers_etape2=True)
                    maj()
                bouton(cadre, "Ajouter un autre compte" if deja else "Choisir", choisir).pack(side="right", padx=12, pady=8)
        if f_choisi:
            c2 = tk.Frame(ligne(), bg=PANNEAU2)
            c2.pack(fill="x", padx=12, pady=9)
            texte(c2, "Assistant choisi : " + f_choisi["nom"], fort=True)
            bouton(c2, "Changer d'assistant",
                   lambda: (assistants_etat.update(fournisseur=None, message=""), maj())).pack(anchor="w", pady=(6, 0))

            sans_cle = bool(f_choisi.get("sans_cle"))
            c3 = tk.Frame(ligne(), bg=PANNEAU2)
            c3.pack(fill="x", padx=12, pady=9)
            if sans_cle:
                texte(c3, "B. Prépare Ollama sur ce PC.", fort=True)
                texte(c3, f_choisi["aide"], haut=2)
                texte(c3, "Ollama n'a pas besoin de clé. Quand c'est prêt, passe à l'étape D.", haut=4)
            else:
                texte(c3, "B. Crée ta clé sur le site de l'assistant.", fort=True)
                texte(c3, "Une « clé API » est une longue suite de lettres et de chiffres, comme un mot de passe "
                          "spécial réservé aux programmes. Tu la crées toi-même, gratuitement, dans ton compte sur "
                          "le site de l'assistant. Ton vrai mot de passe ne sert qu'à te connecter là-bas : "
                          "Jarvis ne le demande jamais.", haut=2)
                texte(c3, f_choisi["aide"], haut=4)
                texte(c3, "Garde la clé secrète : ne la montre à personne. Le site ne te la montre souvent qu'une "
                          "seule fois, copie-la tout de suite.", haut=4)
            if f_choisi.get("cle_url"):
                bouton(c3, "Ouvrir le site de " + f_choisi["nom"].split(" (")[0],
                       lambda: webbrowser.open(f_choisi["cle_url"])).pack(anchor="w", pady=(8, 0))

            v_cle = tk.StringVar(value=assistants_etat["cle"])
            v_nom = tk.StringVar(value=assistants_etat["nom"])
            v_adr = tk.StringVar(value=assistants_etat["adresse"] or f_choisi["adresse"])
            v_mod = tk.StringVar(value=assistants_etat["modele"] or f_choisi["modele"])
            for var, cle_etat in ((v_cle, "cle"), (v_nom, "nom"), (v_adr, "adresse"), (v_mod, "modele")):
                var.trace_add("write", lambda *a, v=var, k=cle_etat: assistants_etat.__setitem__(k, v.get()))

            def champ(parent, var, secret=False):
                e = tk.Entry(parent, textvariable=var, bg=BORD, fg=TEXTE, insertbackground=TEXTE, relief="flat",
                             font=POLICE, width=44, show="•" if secret and not assistants_etat["cle_visible"] else "")
                e.pack(anchor="w", pady=(4, 0), ipady=4)
                return e

            if not sans_cle:
                c4 = tk.Frame(ligne(), bg=PANNEAU2)
                c4.pack(fill="x", padx=12, pady=9)
                texte(c4, "C. Colle ta clé ici.", fort=True)
                texte(c4, "Dans ton navigateur, copie la clé (Ctrl+C), puis clique sur « Coller » ci-dessous.", haut=2)
                e_cle = champ(c4, v_cle, secret=True)
                rang = tk.Frame(c4, bg=PANNEAU2)
                rang.pack(anchor="w", pady=(6, 0))

                def coller():
                    try:
                        v_cle.set(racine.clipboard_get().strip())
                    except Exception:
                        assistants_etat["message"] = "Je ne trouve rien à coller : copie d'abord la clé (Ctrl+C)."
                        maj()
                bouton(rang, "Coller", coller, fort=True).pack(side="left", padx=(0, 8))
                bouton(rang, "Masquer" if assistants_etat["cle_visible"] else "Afficher",
                       lambda: (assistants_etat.update(cle_visible=not assistants_etat["cle_visible"]), maj())
                       ).pack(side="left")

            c5 = tk.Frame(ligne(), bg=PANNEAU2)
            c5.pack(fill="x", padx=12, pady=9)
            texte(c5, "Réglages avancés (facultatif)", fort=True)
            texte(c5, "Tu peux ignorer cette partie : Jarvis choisit tout seul le bon modèle.", haut=2)
            if assistants_etat["avance"]:
                texte(c5, "Nom pour t'y retrouver (par exemple « compte perso ») :", haut=6)
                champ(c5, v_nom)
                texte(c5, "Adresse du service :", haut=6)
                champ(c5, v_adr)
                texte(c5, "Modèle (laisse vide pour un choix automatique) :", haut=6)
                champ(c5, v_mod)
                bouton(c5, "Masquer les réglages avancés",
                       lambda: (assistants_etat.update(avance=False), maj())).pack(anchor="w", pady=(8, 0))
            else:
                bouton(c5, "Afficher les réglages avancés",
                       lambda: (assistants_etat.update(avance=True), maj())).pack(anchor="w", pady=(6, 0))

            def ajouter():
                if assistants_etat["occupe"]:
                    return
                if not ja.charger().get("consentement"):        # 1.86 : l'accord, au moment de brancher
                    if not accord_en_ligne(f_choisi["nom"].split(" (")[0]):
                        return
                    ja.accepter_consentement(True)
                ok, msg, cid = ja.ajouter_compte(f_choisi["id"], v_cle.get(), v_mod.get(), v_adr.get(), v_nom.get())
                if not ok:
                    assistants_etat["message"] = msg
                    assistants_etat["aller"] = True
                    return maj()
                assistants_etat.update(occupe=True, message="Je teste ton assistant, quelques secondes…")

                def travail():
                    try:
                        ok2, m2, genre = ja.tester_detail(cid)
                        if ok2:
                            assistants_etat.update(fournisseur=None, cle="", nom="", adresse="", modele="")
                            m2 += " Il est dans ta liste, tout en bas. Tu peux en ajouter un autre juste ci-dessous."
                        elif genre in ("cle", "adresse", "modele", "autre"):
                            ja.supprimer_compte(cid)
                            m2 += " Je n'ai pas gardé ce compte : corrige puis réessaie."
                        else:
                            assistants_etat.update(fournisseur=None, cle="", nom="", adresse="", modele="")
                            m2 += " Je garde le compte : réessaie plus tard avec « Tester »."
                    except Exception as erreur:
                        m2 = f"Le test a échoué ({erreur})."
                    assistants_etat.update(occupe=False, message=m2, aller=True)
                    plus_tard(maj)
                threading.Thread(target=travail, daemon=True).start()
                assistants_etat["aller"] = True
                maj()

            c6 = tk.Frame(ligne(), bg=PANNEAU2)
            c6.pack(fill="x", padx=12, pady=9)
            texte(c6, "D. Ajoute et teste." if not sans_cle else "D. Ajoute et teste Ollama.", fort=True)
            texte(c6, "Jarvis enregistre ta clé (chiffrée par Windows, elle ne quitte pas ce PC) puis fait un petit "
                      "essai pour vérifier que tout fonctionne. Ton accord t'est demandé juste avant.", haut=2)
            bouton(c6, "Ajouter et tester", ajouter, fort=True).pack(anchor="w", pady=(8, 0))

        # (le message est affiché juste sous le titre de l'étape 2, voir plus haut)

        if not vue_autres:
            # --- la liste
            section("Mes assistants (dans l'ordre d'essai)")
            comptes = d.get("comptes", [])
            if not comptes:
                tk.Label(page, text="Aucun assistant ajouté pour l'instant.", bg=PANNEAU, fg=DISCRET, font=POLICE
                         ).pack(anchor="w", padx=22, pady=4)
            for rang_c, c in enumerate(comptes, 1):
                cc = tk.Frame(ligne(), bg=PANNEAU2)
                cc.pack(fill="x", padx=12, pady=9)
                texte(cc, f"{rang_c}. {ja.nom_affiche(c)}", fort=True)
                cle_claire = ja.dechiffrer_cle(c.get("cle", "")) if c.get("cle") else ""
                texte(cc, ("Clé " + ja.masquer(cle_claire) if cle_claire else "Sans clé") + " · modèle : "
                      + (c.get("modele") or "choisi automatiquement"), haut=2)
                if not c.get("actif", True):
                    etat_txt, coul = "✖ Mis de côté" + (" : " + c["derniere_erreur"] if c.get("derniere_erreur") else ""), "#E06060"
                elif c.get("pause_jusqua", 0) > _t.time():
                    etat_txt, coul = ("⏸ En pause (limite atteinte ou service en panne), reprise vers "
                                      + _t.strftime("%H:%M", _t.localtime(c["pause_jusqua"]))), "#E8A33D"
                else:
                    etat_txt, coul = "✓ Prêt", "#5FBF7F"
                texte(cc, etat_txt, haut=2, couleur=coul)

                def tester_c(cid=c["id"]):
                    if assistants_etat["occupe"]:
                        return
                    assistants_etat.update(occupe=True, message="Je teste cet assistant, quelques secondes…")

                    def travail():
                        try:
                            ok2, m2 = ja.tester(cid)
                        except Exception as erreur:
                            m2 = f"Le test a échoué ({erreur})."
                        assistants_etat.update(occupe=False, message=m2)
                        plus_tard(maj)
                    threading.Thread(target=travail, daemon=True).start()
                    maj()

                def basculer(cid=c["id"], actif_now=c.get("actif", True)):
                    ja.modifier_compte(cid, actif=not actif_now, pause_jusqua=0)
                    maj()

                def retirer(cid=c["id"], nom=ja.nom_affiche(c)):
                    if messagebox.askyesno("Jarvis", f"Retirer {nom} de la liste ? La clé enregistrée sur ce PC sera "
                                                     "effacée. (Tu pourras la rajouter plus tard.)", parent=racine):
                        ja.supprimer_compte(cid)
                        maj()

                def deplacer(cid=c["id"], sens=0):
                    ja.deplacer_compte(cid, sens)
                    maj()
                r1 = tk.Frame(cc, bg=PANNEAU2)
                r1.pack(anchor="w", pady=(8, 0))
                bouton(r1, "Tester", tester_c).pack(side="left", padx=(0, 8))
                bouton(r1, "Remettre en service" if not c.get("actif", True) else "Mettre de côté", basculer
                       ).pack(side="left", padx=(0, 8))
                bouton(r1, "Retirer", retirer).pack(side="left")
                if len(comptes) > 1:
                    r2 = tk.Frame(cc, bg=PANNEAU2)
                    r2.pack(anchor="w", pady=(6, 0))
                    if rang_c > 1:
                        bouton(r2, "Monter", lambda cid=c["id"]: deplacer(cid, -1)).pack(side="left", padx=(0, 8))
                    if rang_c < len(comptes):
                        bouton(r2, "Descendre", lambda cid=c["id"]: deplacer(cid, 1)).pack(side="left")

            # --- l'aide
            section("En cas de problème")
            ch = tk.Frame(ligne(), bg=PANNEAU2)
            ch.pack(fill="x", padx=12, pady=9)
            texte(ch, "« La clé est refusée » : la clé est mal copiée, ou elle a expiré. Retire l'assistant, recrée "
                      "une clé sur le site et recommence. Copie-la en entier, sans espace.")
            texte(ch, "« Limite atteinte » : tu as utilisé tout ton quota (ou ton crédit) chez cet assistant. Jarvis le "
                      "met de côté une heure et passe au suivant.", haut=4)
            texte(ch, "« Impossible de joindre le service » : vérifie ta connexion Internet. Pour l'IA locale (Ollama), "
                      "vérifie qu'Ollama est bien ouvert sur ce PC (son icône près de l'horloge).", haut=4)
            texte(ch, "Tes clés sont chiffrées par Windows et restent sur ce PC : elles ne sont jamais envoyées sur "
                      "GitHub, ni dans les rapports de Jarvis.", haut=4)
            texte(ch, "Les prix et les offres gratuites sont ceux des entreprises : ils peuvent changer. Regarde "
                      "toujours sur leur site avant de donner une carte bancaire.", haut=4)
        if vue_autres and not f_choisi:
            liste_autres()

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
                                "de vous répondre ici, sans savoir qui vous êtes.", bg=PANNEAU, fg=DISCRET, font=POLICE,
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
        """Tout en bas de l'onglet Assistance : la conversation avec le créateur, et une zone pour lui écrire."""
        import jarvis_chat
        section("Discuter avec le créateur")
        tk.Label(page, text="Ne pas spammer, sinon vous serez bloqué et vous ne pourrez plus communiquer.", bg=PANNEAU,
                 fg="#ff1a1a", font=("Segoe UI Semibold", 10), wraplength=px(520), justify="left").pack(
            anchor="w", padx=22, pady=(0, 4))
        if not jarvis_chat.actif():
            tk.Label(page, text="Pas disponible en mode enfant ni en mode invité.", bg=PANNEAU, fg=DISCRET, font=POLICE,
                     wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=8)
            return
        tk.Label(page, text="Vos messages sont lus par le créateur de Jarvis, qui vous répond ici (en général dans la "
                            "journée). N'écrivez ni mot de passe ni information personnelle. Vous pouvez aussi dire : "
                            "« Jarvis, envoie un message à ton créateur ».", bg=PANNEAU, fg=DISCRET, font=POLICE,
                 wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=(0, 6))
        cadre = tk.Frame(ligne(), bg=PANNEAU2)
        cadre.pack(fill="both", expand=True, padx=12, pady=8)
        fil = tk.Text(cadre, height=9, wrap="word", bg=PANNEAU2, fg=TEXTE, relief="flat", font=POLICE, bd=0,
                      highlightthickness=0, padx=4, pady=4, cursor="arrow")
        fil.pack(fill="both", expand=True)
        fil.tag_configure("date", foreground=DISCRET, font=("Segoe UI", 8))
        fil.tag_configure("moi", foreground=TEXTE, lmargin1=px(70), lmargin2=px(70))
        fil.tag_configure("lui", foreground=accent["c"], lmargin1=px(4), lmargin2=px(4), rmargin=px(60))
        fil.tag_configure("vide", foreground=DISCRET)
        fil.tag_configure("droite", justify="right")
        saisie = tk.Text(cadre, height=3, wrap="word", bg=BORD, fg=TEXTE, insertbackground=TEXTE, relief="flat",
                         font=POLICE, highlightthickness=1, highlightbackground=SURVOL, highlightcolor=accent["c"], padx=6, pady=4)
        saisie.pack(fill="x", pady=(8, 0))
        rang = tk.Frame(cadre, bg=PANNEAU2)
        rang.pack(fill="x", pady=(6, 0))
        etat = tk.Label(rang, text="", bg=PANNEAU2, fg=DISCRET, font=POLICE, anchor="w", justify="left")

        def remplir():
            try:
                if not fil.winfo_exists():
                    return
            except tk.TclError:
                return
            fil.config(state="normal")
            fil.delete("1.0", "end")
            liste = jarvis_chat.messages()
            if not liste:
                fil.insert("end", "Aucun message pour l'instant. Écrivez ci-dessous, puis appuyez sur Envoyer.", "vide")
            for m in liste:
                qui = "Vous" if m["sens"] == "u" else "Le créateur de Jarvis"
                quand = time.strftime("%d/%m/%Y %H:%M", time.localtime(m.get("date") or 0))
                if m.get("attente"):
                    quand += "  (pas encore parti : pas d'Internet)"
                cote = "moi" if m["sens"] == "u" else "lui"
                fil.insert("end", f"{qui}, {quand}\n", ("date", cote))
                fil.insert("end", m["texte"].strip() + "\n\n", (cote,))
            fil.config(state="disabled")
            fil.see("end")
            jarvis_chat.marquer_lu()

        def plus_tard():                 # appelé depuis le fil du tchat : on repasse par la boucle de la fenêtre
            try:
                racine.after(0, remplir)
            except Exception:
                pass

        def envoyer_(*_):
            texte = saisie.get("1.0", "end").strip()
            if not texte:
                etat.config(text="Écrivez d'abord votre message.")
                return "break"
            if bouton_envoi_etat["occupe"]:          # un double clic n'envoie pas deux fois
                return "break"
            bouton_envoi_etat["occupe"] = True
            etat.config(text="Envoi en cours...")

            def tache():
                resultat, _ = jarvis_chat.envoyer(texte)

                def fin():
                    bouton_envoi_etat["occupe"] = False
                    try:
                        if resultat in ("envoye", "attente"):
                            saisie.delete("1.0", "end")
                        etat.config(text={"envoye": "Message envoyé. La réponse s'affichera ici.",
                                          "attente": "Pas d'Internet : le message partira tout seul plus tard.",
                                          "trop": "Trop de messages aujourd'hui. Réessayez demain.",
                                          "bloque": "Vous avez été bloqué : vos messages ne sont plus transmis.",
                                          "vide": "Le message est vide."}.get(resultat, "L'envoi n'a pas marché. Réessayez plus tard."))
                        remplir()
                    except tk.TclError:
                        pass
                racine.after(0, fin)
            threading.Thread(target=tache, daemon=True).start()
            return "break"

        bouton_envoi_etat = {"occupe": False}

        def effacer_conv():
            if not jarvis_chat.messages():
                return
            if messagebox.askyesno("Jarvis", "Effacer toute votre conversation avec le créateur, sur ce PC et chez lui ?",
                                   parent=racine):
                def tache():
                    ok = jarvis_chat.effacer()
                    racine.after(0, lambda: (etat.config(text="Conversation effacée." if ok else
                                                         "Effacée sur ce PC. Pas d'Internet : effacez-la de nouveau plus tard."),
                                             remplir()))
                threading.Thread(target=tache, daemon=True).start()

        bouton(rang, "Envoyer", envoyer_, fort=True).pack(side="right")
        bouton(rang, "Effacer ma conversation", effacer_conv).pack(side="right", padx=(0, 8))
        etat.pack(side="left", fill="x", expand=True)
        saisie.bind("<Control-Return>", envoyer_)
        remplir()
        jarvis_chat.ecouter(plus_tard)
        jarvis_chat.onglet_ouvert(True)

        def fermeture(_e):
            jarvis_chat.oublier(plus_tard)
            jarvis_chat.onglet_ouvert(False)
        fil.bind("<Destroy>", fermeture, add="+")

    # 1.78 : 8 catégories, chacune réunit d'anciennes pages (leurs noms restent valables pour ouvrir un réglage)
    # 1.84 : 10 catégories rangées en 4 familles ; une page d'accueil ; Assistants IA et Mémoire en tête
    originales = {"Accueil": page_accueil, "Mémoire": page_memoire, "Son": page_son,
                  "Conversation vocale": page_conversation, "Profils": page_profils,
                  "Comptes": page_comptes, "Historique": page_historique, "Rapports": page_rapports,
                  "Apparence": page_apparence, "Alertes": page_alertes, "Système": page_systeme, "Santé": page_sante,
                  "Aide": page_aide, "Assistance": page_assistance, "À propos": page_a_propos}
    GROUPES = [("Accueil", ("Accueil",)), ("Assistants", ("Assistants",)), ("Mémoire", ("Mémoire",)),
               ("Voix et son", ("Son", "Conversation vocale")), ("Apparence", ("Apparence",)),
               ("Personnes", ("Profils", "Comptes")), ("Vie privée", ("Rapports", "Historique")),
               ("Mon PC", ("Système", "Alertes", "Santé")), ("Aide", ("Assistance", "Aide")), ("À propos", ("À propos",))]
    CAT_DE = {sous: cat for cat, subs in GROUPES for sous in subs}
    CAT_DE.update({"Claude": "Assistants", "Réacteur": "Apparence", "Conversation vocale bêta": "Voix et son",
                   "Obsidian": "Mémoire"})
    LIBELLES = {"Assistants": "Assistants IA"}         # le nom montré dans le menu (le nom interne ne change pas)
    marques = {}                                   # début de chaque ancienne page dans la page de sa catégorie

    def fabrique(subs):
        def f():
            fusion["dans"] = True
            try:
                for i, s in enumerate(subs):
                    fin_masque()
                    fusion["saute"] = i > 0
                    marques[s] = len(page.winfo_children())
                    originales[s]()
            finally:
                fusion["dans"] = fusion["saute"] = False
        return f
    categories = {cat: fabrique(subs) for cat, subs in GROUPES if cat != "Assistants"}
    categories["Assistants"] = ouvrir_assistants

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
    pages = [(cat, categories[cat]) for cat, _ in GROUPES]
    FAMILLES = {"Assistants": "L'ESSENTIEL", "Voix et son": "PERSONNALISER", "Personnes": "LE FOYER",
                "Mon PC": "SYSTÈME ET AIDE"}
    DEBUTS_FAMILLE = tuple(FAMILLES)
    onglets = {}

    # une icône Windows (police Segoe MDL2 Assets) devant chaque rubrique
    icones = {"Apparence": "", "Son": "", "Alertes": "", "Profils": "", "Aide": "",
              "Historique": "", "Santé": "", "Système": "", "À propos": "", "Rapports": "\ue939",
              "Comptes": "\ue715", "Assistance": "\ue8f2", "Claude": "\ue8bd", "Assistants": "\ue774", "Conversation vocale": "\ue720"}

    icones["Réacteur"] = ""
    icones.update({"Voix et son": icones["Son"], "Personnes": icones["Profils"], "Vie privée": icones["Historique"],
                   "Mon PC": icones["Système"]})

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

    def style_ligne(n, actif, survole=False):
        ligne_menu, _, ic, lib = onglets[n]
        w, h = max(ligne_menu.winfo_width(), px(168)), max(ligne_menu.winfo_height(), HL)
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
            img = _image_aa(w, h, FOND, dessin, ("pilule3", w, h, actif, fond, FOND, accent["c"]))
            ligne_menu.create_image(0, 0, anchor="nw", image=img, tags="pilule")
            ligne_menu.tag_lower("pilule")
        ic.configure(bg=fond)
        lib.configure(bg=fond, fg=TEXTE if actif else DISCRET)
        if getattr(lib, "_pastille", None) is not None:       # le « (bêta) » rouge suit le fond de la ligne
            lib._pastille.configure(bg=fond)
        if n == "Claude":
            dessin_claude(ic, fond)
        else:
            ic.configure(fg=accent["c"] if actif else DISCRET)

    def voir_onglet(nom):
        """Si la colonne défile, l'onglet choisi est ramené dans la partie visible."""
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
        return (date(FICHIER), date(jarvis_config.chemin("config.json")), theme_pose["nom"], mode_avance()) + autres

    def montrer(nom, fonction):
        nonlocal page
        ancien = courant["nom"]
        courant.update(nom=nom, f=fonction)
        placer_apercu()
        for n in onglets:
            style_ligne(n, n == nom)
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
            racine.update()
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
            y = cible.winfo_rooty() - page.winfo_rooty()
            toile.yview_moveto(min(1.0, max(0.0, (y - px(70)) / max(1, page.winfo_height()))))
            clignoter(cible)
            return True
        except Exception:
            return False

    def aller(sous, texte=None):
        """Ouvre la catégorie d'un réglage (ancien nom de page accepté) et descend jusqu'à lui."""
        cat = CAT_DE.get(sous, sous)
        if cat not in categories:
            return

        def descendre():
            if texte and cibler(texte):
                return
            if marques.get(sous):
                defiler_vers(marques[sous])
        montrer(cat, categories[cat])
        racine.after(60, descendre)

    # --- Recherche : un mot (ou plusieurs) et on trouve où le réglage se cache ---
    def _sans_accents(t):
        import unicodedata
        return "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")

    EXTRAS = (("Démarrage avec Windows : lancer Jarvis quand le PC démarre", "Système"),
              ("Sauvegarde et restauration de mes données", "Système"),
              ("Paramètres par défaut : tout remettre comme à l'installation, réinitialiser", "Système"),
              ("Vitesse et performance de Jarvis", "Système"),
              ("Mises à jour de Jarvis, version, nouveautés", "À propos"),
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
              ("Conversation vocale : parler à Jarvis comme à une personne", "Conversation vocale"))

    def index_recherche():
        for e in REGLAGES:
            yield e[2], e[1]
        for texte, sous in EXTRAS:
            yield texte, sous
        for groupe_a, commande, detail in AIDE:
            yield (commande + " " + detail).strip(), "Aide"

    def page_recherche(requete):
        vider()
        titre("Recherche", "Résultats pour « " + requete + " »")
        mots = _sans_accents(requete).split()
        vus, trouves = set(), []
        for texte, sous in index_recherche():
            if texte in vus:
                continue
            if all(m in _sans_accents(texte) for m in mots):
                vus.add(texte)
                trouves.append((texte, sous))
        if not trouves:
            tk.Label(page, text="Rien trouvé. Essaie un autre mot : micro, thème, mail, mise à jour, rapport…", bg=PANNEAU,
                     fg=DISCRET, font=POLICE, wraplength=px(520), justify="left").pack(anchor="w", padx=22, pady=10)
            return
        for texte, sous in trouves[:30]:
            cadre = ligne()
            tk.Label(cadre, text=texte if len(texte) < 120 else texte[:117] + "…", bg=PANNEAU2, fg=TEXTE, font=POLICE,
                     wraplength=px(330), justify="left", anchor="w").pack(side="left", padx=12, pady=8)
            bouton(cadre, "Ouvrir", lambda s=sous, x=texte: aller(s, x)).pack(side="right", padx=10, pady=4)
            tk.Label(cadre, text=CAT_DE.get(sous, sous), bg=PANNEAU2, fg=DISCRET, font=("Segoe UI", 9)).pack(side="right", padx=6)
        if len(trouves) > 30:
            tk.Label(page, text="… et %d autres : précise ta recherche." % (len(trouves) - 30), bg=PANNEAU, fg=DISCRET,
                     font=POLICE).pack(anchor="w", padx=22, pady=6)

    MARQUE_RECHERCHE = "Rechercher un réglage…"
    recherche_var = tk.StringVar(racine, value=MARQUE_RECHERCHE)
    avant_recherche = {"nom": None, "id": None}
    cadre_recherche = tk.Frame(menu, bg=FOND)
    cadre_recherche.pack(fill="x", padx=px(6), pady=(px(4), px(8)))
    champ_recherche = tk.Entry(cadre_recherche, textvariable=recherche_var, bg=PANNEAU2, fg=DISCRET, insertbackground=TEXTE,
                               relief="flat", font=("Segoe UI", 9), highlightthickness=1, highlightbackground=BORD,
                               highlightcolor=ACCENT)
    champ_recherche.pack(fill="x", ipady=px(5))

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

    # petit écran : les lignes du menu sont plus basses, pour que « Mode : Essentiel / Avancé » reste visible sans défiler
    PETIT = int(racine.winfo_screenheight() * 0.82) < px(640)
    HL = px(29) if PETIT else px(36)       # (1.84 : petit écran : lignes basses et pas de titres de familles)
    YL = HL // 2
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
            hauteur_nom = px(34)
        else:
            lib = tk.Label(ligne_menu, text=LIBELLES.get(nom, nom), anchor="w", bg=FOND, fg=DISCRET, font=("Segoe UI", 11), width=11)
            hauteur_nom = px(24)
        ligne_menu.create_window(px(30), YL, window=ic)
        ligne_menu.create_window(px(52), YL, window=lib, anchor="w", width=px(108), height=min(hauteur_nom, HL - px(2)))
        for w in (ligne_menu, ic, lib):
            w.bind("<Button-1>", lambda e, n=nom, f=fonction: montrer(n, f))
            w.bind("<Enter>", lambda e, n=nom: courant["nom"] != n and style_ligne(n, False, True))
            w.bind("<Leave>", lambda e, n=nom: courant["nom"] != n and style_ligne(n, False, False))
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
            aide_mode.configure(text="Tous les réglages sont affichés. Clique pour simplifier.")
        else:
            etiquette_mode.configure(text="Mode : Essentiel")
            aide_mode.configure(text="Seuls les réglages utiles sont affichés. Clique pour tout voir.")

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

        def ajuster(_e=None):
            try:
                w = max(px(200), cv.winfo_width())
                inner.update_idletasks()
                h = inner.winfo_reqheight() + px(10)
                cv.itemconfigure(fen, width=w - px(10))
                cv.configure(height=h)
                refaire(w, h)
            except Exception:
                pass
        cv.bind("<Configure>", ajuster)
        inner.bind("<Configure>", ajuster)
        return inner

    def gemini_absent_maintenant():
        try:
            import jarvis_assistants as ja_
            if any(c.get("fournisseur") == "gemini" for c in ja_.charger().get("comptes", [])):
                return False
            if _claude_relie():               # Jarvis 2 : Claude répond déjà ; Gemini n'est qu'un secours, sans clignoter
                return False
            import jarvis_enfant
            if jarvis_enfant.actif() or jarvis_extras.invite():
                return False
            return True
        except Exception:
            return False

    def anneau_menu(lm, t, actif):
        """Deux lumières qui tournent autour de l'entrée « Assistants » du menu (tant que Gemini n'est pas branché)."""
        segs = lueur.setdefault("menu_segs", [])
        if not actif:
            if segs:
                lm.delete("lueurm")
                lueur["menu_segs"] = []
            return
        w, h = max(lm.winfo_width(), px(168)), max(lm.winfo_height(), HL)
        if not segs or lueur.get("menu_dim") != (w, h):
            lm.delete("lueurm")
            segs = lueur["menu_segs"] = []
            lueur["menu_dim"] = (w, h)
            x0, y0, x1, y1 = 4, 4, w - 5, h - 5
            cote = [x1 - x0, y1 - y0, x1 - x0, y1 - y0]
            per = float(sum(cote))

            def pt(s):
                s = s % per
                for k, c_ in enumerate(cote):
                    if s < c_:
                        return ((x0 + s, y0), (x1, y0 + s), (x1 - s, y1), (x0, y1 - s))[k]
                    s -= c_
                return x0, y0
            n = 56
            for i in range(n):
                p_, q_ = pt(i * per / n), pt((i + 1) * per / n)
                segs.append(lm.create_line(p_[0], p_[1], q_[0], q_[1], width=2, fill=FOND, capstyle="round", tags="lueurm"))
        acc = _rgb(accent["c"])
        blanc = _melange((255, 255, 255), acc, 0.2)
        n = len(segs)
        for i, s in enumerate(segs):
            pos = i / max(1, n)
            col = _melange(_rgb(FOND), acc, 0.18 + 0.10 * math.sin(t * 3.0))
            d1 = ((t / 2.2) % 1.0 - pos) % 1.0
            col = _melange(col, _melange(acc, (255, 255, 255), 0.4), max(0.0, 1.0 - d1 / 0.28) ** 1.5)
            d2 = (pos - (-t / 3.4) % 1.0) % 1.0
            col = _melange(col, blanc, max(0.0, 1.0 - d2 / 0.2) ** 1.5)
            lm.itemconfigure(s, fill=_hex(col))

    def lueur_tick(t):
        """Tant que Gemini n'est pas branché : la carte Gemini et l'entrée « Assistants » du menu brillent doucement."""
        if tic["n"] % 20 == 1:
            lueur["gemini_absent"] = gemini_absent_maintenant()
        absent = lueur["gemini_absent"]
        entree = onglets.get("Assistants")
        if entree is not None:
            lm, _, ic_, lib_ = entree
            if absent and courant.get("nom") != "Assistants":
                k_ = 0.5 + 0.5 * math.sin(t * 3.0)
                vif = _hex(_melange(_rgb(FOND), _rgb(accent["c"]), 0.2 + 0.75 * k_))
                lm.configure(highlightbackground=vif)
                ic_.configure(fg=vif)
                clignote = max(0.0, min(1.0, 0.5 + 1.1 * math.sin(t * 7.5)))      # le texte « Assistants » clignote nettement
                eteint = _melange(_rgb(DISCRET), _rgb(FOND), 0.45)
                allume = _melange(_rgb(accent["c"]), (255, 255, 255), 0.55)
                lib_.configure(fg=_hex(_melange(eteint, allume, clignote)))
                anneau_menu(lm, t, True)
                lueur["menu"] = True
            elif lueur["menu"]:
                anneau_menu(lm, t, False)
                lm.configure(highlightbackground=FOND)
                if courant.get("nom") != "Assistants":
                    ic_.configure(fg=DISCRET)
                    lib_.configure(fg=DISCRET)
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
                        col = _melange(col, cc, max(0.0, 1.0 - d_ / larg) ** 1.5)
                    cv.itemconfigure(s, fill=_hex(col))
            elif not allume and etat.get("eteint") is not True:      # c'est fait : le contour redevient calme
                for s in etat["segs"]:
                    cv.itemconfigure(s, fill=_hex(_melange(_rgb(PANNEAU), _rgb(accent["c"]), 0.35)))
            etat["eteint"] = not allume
        lueur["cartes"] = vivantes
        if lueur["etait"] and not absent and courant.get("nom") == "Assistants" \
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

    def prochaine_image():
        return max(66, int(calme["cout"] * 1000 * 4))

    def _animer():
        _fenetre["pouls"] = time.time()
        if _fenetre.pop("a_fermer", False):        # « ferme tes réglages » (1.74)
            racine.destroy()
            return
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
                    print("Réglages (changement d'onglet) :", erreur)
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
        palette = survol["p"] or (plies["edition"] and plies["edition"]["couleurs"]) or _couleurs_theme()
        m = _module("reacteur")
        cycle = max(1.0, float(getattr(m, "CYCLE_VEILLE", 12) if m else 12))
        couleur = _degrade(palette, t / cycle)
        # en-tête : le petit réacteur (dessiné de nouveau seulement si la couleur ou le thème change), une ligne fine
        # et un reflet qui la parcourt
        cle_entete = (tuple(int(v_ / 24) for v_ in couleur), FOND, TEXTE)
        if tic.get("cle_entete") != cle_entete:
            tic["cle_entete"] = cle_entete
            entete_fixe(tuple(int(v_) for v_ in couleur))
        largeur = max(10, entete.winfo_width())
        entete.delete("anim")
        bas = px(70)
        entete.create_line(24, bas, largeur - 24, bas, fill=_hex(_melange(_rgb(FOND), couleur, 0.45)), tags="anim")
        a = _module("jarvis_affichage")
        vitesse = float(getattr(a, "VITESSE_REFLET", 174)) if a else 174.0
        longueur = float(getattr(a, "LONGUEUR_REFLET", 160)) if a else 160.0
        x = 24 + (t * vitesse) % (largeur - 48)
        entete.create_line(max(24, x - longueur), bas, x, bas, fill=_hex(_melange(couleur, (255, 255, 255), 0.4)), width=2, tags="anim")
        # aperçu du réacteur
        apercu.delete("all")
        cx, cy, r = px(115), px(140), px(78)
        apercu.create_text(px(115), px(18), text="APERÇU", fill=DISCRET, font=("Segoe UI Semibold", 9))
        aff_actuel = getattr(a, "actuel", None) if a else None
        holo = bool(aff_actuel._holo_actif()) if aff_actuel is not None else not bool(getattr(a, "HOLO", True) is False)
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
            for k in range(49):
                ang = k * math.pi / 24
                rr = base * (1 + 0.035 * math.sin(3 * ang + t * (0.8 + 0.15 * i) + i)
                             + 0.025 * math.sin(5 * ang - t * (0.6 + 0.1 * i) + 2 * i))
                pts += [cx + rr * math.cos(ang), cy + rr * math.sin(ang)]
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
        if holo:                                   # un anneau qui gravite devant le réacteur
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
