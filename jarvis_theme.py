# -*- coding: utf-8 -*-
"""JARVIS 2 - les couleurs des fenêtres de Jarvis (nouveau module de la refonte, 02/12/2026).

Une seule source pour toutes les fenêtres (réglages, QR code, rappels, IA locale, guides…) : la teinte du thème choisi
pour le réacteur (apparence.json), déclinée en douze couleurs. Avant, les petites fenêtres chargeaient le module des
réglages entier (4 500 lignes, pygame…) juste pour connaître ces couleurs.
Aucun état caché : couleurs() renvoie un dictionnaire neuf à chaque appel.
"""
import colorsys
import re

import jarvis_config
import jarvis_donnees

NOMS = ("FOND", "PANNEAU", "PANNEAU2", "BORD", "SURVOL", "ASCENS", "OFF", "CREUX", "ENCRE", "ACCENT", "TEXTE", "DISCRET")
# palette violette d'origine : repli si quelque chose manque (une fenêtre ne s'ouvre jamais en erreur à cause du thème)
DEFAUT = {"FOND": "#0f0b1a", "PANNEAU": "#171126", "PANNEAU2": "#211a35", "BORD": "#30264b", "SURVOL": "#41346a",
          "ASCENS": "#54458a", "OFF": "#3d3358", "CREUX": "#2d2447", "ENCRE": "#1a1030", "ACCENT": "#a98bff",
          "TEXTE": "#efe9fb", "DISCRET": "#a094c0"}
# la teinte de chaque thème du réacteur (Vice City par défaut : violet doux)
TEINTES = {"vice city": "#9d4dff", "bleu": "#2f9bff", "vert": "#2bff88", "rouge": "#ff3b3b", "violet": "#9d4dff",
           "orange": "#ff8c42", "iron man": "#ff3b2f", "océan": "#00b4d8", "forêt": "#3ddc84", "aurore": "#00b4d8",
           "galaxie": "#7b5cff", "graphite": "#22d3ee"}
# Graphite : les couleurs exactes de la direction visuelle (fond graphite, un seul accent cyan), pas calculées
GRAPHITE = {"FOND": "#0b0f14", "PANNEAU": "#121821", "PANNEAU2": "#18212c", "BORD": "#243142", "SURVOL": "#2c3b4f",
            "ASCENS": "#3a4d66", "OFF": "#2a3646", "CREUX": "#1a2330", "ENCRE": "#0e141b", "ACCENT": "#22d3ee",
            "TEXTE": "#e6edf5", "DISCRET": "#9aa8b8"}


_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")


def _apparence():
    d = jarvis_donnees.lire_json(jarvis_config.chemin("apparence.json"), {}, signaler=False)
    return d if isinstance(d, dict) else {}


def nom_theme():
    """Le thème choisi pour le réacteur (apparence.json, « vice city » par défaut)."""
    return str(_apparence().get("couleur", "vice city")).lower()


def _teinte(nom):
    t = TEINTES.get(nom)
    if t is not None:
        return t
    # thème de la personne (« Mes thèmes », gardés dans apparence.json) : sa première couleur. Lu ici directement :
    # avant, il fallait charger jarvis_extras (et Internet : 0,2 s) juste pour cette couleur.
    perso = _apparence().get("themes")
    couleurs = perso.get(nom) if isinstance(perso, dict) else None
    if isinstance(couleurs, (list, tuple)) and 2 <= len(couleurs) <= 5 and all(_HEX6.match(str(c)) for c in couleurs):
        return str(couleurs[0])
    try:                                            # ancien thème connu seulement de jarvis_extras
        import jarvis_extras
        return jarvis_extras.palette(nom)[0]
    except Exception:
        return TEINTES["vice city"]


def couleurs(nom=None):
    """Les douze couleurs (FOND, PANNEAU, … TEXTE, DISCRET) du thème donné, ou de celui du réacteur."""
    nom = (nom or nom_theme()).lower()
    if nom == "graphite":
        return dict(GRAPHITE)
    try:
        tint = _teinte(nom)
        r, g, b = (int(tint[i:i + 2], 16) / 255 for i in (1, 3, 5))
    except Exception:
        return dict(DEFAUT)
    h, sat, _ = colorsys.rgb_to_hsv(r, g, b)
    sb = min(0.58, 0.25 + sat * 0.4)

    def c(s_, v_):
        return "#%02x%02x%02x" % tuple(int(x * 255) for x in colorsys.hsv_to_rgb(h, s_, v_))
    # 1.84 : verre holographique, en accord avec le réacteur : fond très profond, cartes de verre sombre aux bords
    # teintés par la couleur du thème, accent lumineux
    return {"FOND": c(sb, .065), "PANNEAU": c(sb, .095), "PANNEAU2": c(sb * 0.95, .145),
            "BORD": c(min(0.75, sb + 0.12), .30), "SURVOL": c(sb, .36), "ASCENS": c(sb * .8, .52),
            "OFF": c(sb * .6, .27), "CREUX": c(sb, .20), "ENCRE": c(sb, .085),
            "ACCENT": c(min(0.6, 0.2 + sat * 0.5), 1.0), "TEXTE": c(0.05, .98), "DISCRET": c(0.18, .76)}
