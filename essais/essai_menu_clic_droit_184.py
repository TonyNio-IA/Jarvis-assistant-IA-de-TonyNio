# -*- coding: utf-8 -*-
"""1.84 : le menu du clic droit du réacteur. Chaque entrée fait bien ce qu'elle dit (rien n'est réellement lancé :
les fenêtres et l'arrêt sont remplacés par des témoins), le menu tient dans la fenêtre (Holo, ancien réacteur,
discussion), Gemini et Obsidian mis en avant quand ils manquent, et des images du menu.
Usage : python tests\\lancer_cache.py sortie.txt C:\\Jarvis\\essais\\essai_menu_clic_droit_184.py [dossier des images]"""
import os
import socket
import sys
import tempfile
import time

import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
sys.stdout.reconfigure(encoding="utf-8")
socket.socket.bind = lambda *a, **k: None
socket.socket.listen = lambda *a, **k: None
import jarvis_reacteur as r
import jarvis_affichage as A
import jarvis_claude
import jarvis_reglages_ui
import jarvis_rapports_ui
import pygame

dossier = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp()
os.makedirs(dossier, exist_ok=True)
r.FICHIER_POSITION = os.path.join(tempfile.mkdtemp(), "position.txt")
with open(r.FICHIER_POSITION, "w") as f:
    f.write("200,300,2")
aff = A.Affichage(r)
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "", flush=True)


# témoins : rien ne s'ouvre et rien ne s'arrête pour de vrai
appels = []
jarvis_reglages_ui.ouvrir = lambda: appels.append(("reglages", jarvis_reglages_ui._fenetre.pop("page", None)))
jarvis_rapports_ui.ouvrir_message = lambda genre: appels.append(("message", genre))
jarvis_claude.oublier_conversation = lambda: appels.append(("nouvelle",))
jarvis_claude.regler_micro = lambda coupe, total=False: appels.append(("micro", coupe))   # 2.20 : le menu demande la coupure entière
jarvis_claude.remonter_son = lambda: None
aff.fermer = lambda code=0, quitter=True: appels.append(("arret", code))
souris = {"pos": (0, 0)}
pygame.mouse.get_pos = lambda: souris["pos"]
A.user32.GetForegroundWindow = lambda: aff.hwnd          # le menu ne se referme pas tout seul pendant l'essai


def tourner(secondes):
    fin = time.time() + secondes
    while time.time() < fin:
        aff._evenements(); aff.image(); aff._montrer(); time.sleep(1 / 60)


def photo(nom):
    w, h = aff.w, aff.h
    yy, xx = np.mgrid[0:h, 0:w]
    fond = np.zeros((h, w, 3), np.float32)
    fond[..., 0] = 40 + 120 * (xx / w)
    fond[..., 1] = 70 + 90 * (yy / h)
    fond[..., 2] = 110 + 100 * (1 - xx / w)
    if aff._douce and getattr(aff._compo, "derniere_surface", None) is not None:
        fs = aff._compo.derniere_surface
        rgb = pygame.surfarray.array3d(fs).swapaxes(0, 1).astype(np.float32)
        a = pygame.surfarray.array_alpha(fs).swapaxes(0, 1).astype(np.float32)[..., None] / 255.0
        img = rgb + fond * (1 - a)
    else:
        brut = pygame.surfarray.array3d(aff.ecran).swapaxes(0, 1).astype(np.float32)
        cle = np.all(brut == np.array(A.CLE, np.float32), axis=2, keepdims=True)
        img = np.where(cle, fond, brut)
    surf = pygame.surfarray.make_surface(np.clip(img, 0, 255).astype(np.uint8).swapaxes(0, 1))
    pygame.image.save(surf, os.path.join(dossier, nom + ".png"))


def zone_de(choix):
    return next((z for c, z in (aff._menu_ouvert or {}).get("zones", []) if c == choix), None)


ATTENDU = {4: ("micro", True), 3: ("reglages", None), 8: ("reglages", "Assistants"),
           9: ("reglages", "Mémoire"), 10: ("reglages", "Apparence"), 7: ("reglages", "Assistance"),
           5: ("message", "probleme"), 6: ("message", "idee"), 2: ("arret", 0)}
ok = True
try:
    r.etat_actuel = "veille"
    aff._survol = lambda: True
    tourner(2.5)
    for mode_holo in (True, False):
        A.HOLO = mode_holo
        tourner(1.5)
        nom_mode = "Holo" if mode_holo else "ancien réacteur"
        aff._ouvrir_menu((int(aff.w * 0.55), int(aff.h * 0.25)))
        tourner(0.5)
        menu = aff._menu_ouvert
        verifier(f"{nom_mode} : le menu s'ouvre", menu is not None)
        fen = pygame.Rect(0, 0, aff.w, aff.h)
        verifier(f"{nom_mode} : le menu tient dans la fenêtre", fen.contains(menu["rect"]), (menu["rect"], fen))
        libelles = [l for c, _, l in aff._entrees_menu() if c]
        verifier(f"{nom_mode} : 9 entrées, Arrêter en dernier", len(libelles) == 9 and libelles[-1] == "Arrêter Jarvis", libelles)
        zones = menu["zones"]
        verifier(f"{nom_mode} : chaque entrée a sa zone de clic", sorted(c for c, _ in zones) == sorted(ATTENDU), [c for c, _ in zones])
        verifier(f"{nom_mode} : les zones ne se chevauchent pas",
                 all(not a.colliderect(b) for i, (_, a) in enumerate(zones) for _, b in zones[i + 1:]))
        verifier(f"{nom_mode} : toutes les zones sont dans le menu", all(menu["rect"].contains(z) for _, z in zones))
        z = zone_de(8)
        souris["pos"] = z.center
        tourner(0.4)
        photo("menu_" + ("holo" if mode_holo else "ancien") + "_survol")
        # chaque entrée, une à une : ouvrir le menu, cliquer au centre de sa zone, vérifier ce qui a été appelé
        for choix, attendu in ATTENDU.items():
            jarvis_claude.micro_coupe = False
            aff._ouvrir_menu((int(aff.w * 0.55), int(aff.h * 0.25)))
            tourner(0.3)
            z = zone_de(choix)
            del appels[:]
            aff._clic_menu(z.center)
            verifier(f"{nom_mode} : « {dict((c, l) for c, _, l in aff._entrees_menu() if c).get(choix)} » -> {attendu}",
                     appels[:1] == [attendu], appels)
            verifier(f"{nom_mode} : le menu se referme après le choix {choix}", aff._menu_ouvert is None)
        # un clic à côté referme le menu sans rien faire
        aff._ouvrir_menu((int(aff.w * 0.55), int(aff.h * 0.25)))
        tourner(0.3)
        del appels[:]
        aff._clic_menu((1, 1))
        verifier(f"{nom_mode} : clic à côté : fermé, rien de lancé", aff._menu_ouvert is None and not appels, appels)
        # micro coupé : l'entrée propose de le rallumer
        jarvis_claude.micro_coupe = True
        verifier(f"{nom_mode} : micro coupé -> « Rallumer le micro »",
                 any(l == "Rallumer le micro" for _, _, l in aff._entrees_menu("")))
        jarvis_claude.micro_coupe = False
    # mise en avant : Gemini et Obsidian absents
    A.HOLO = True
    tourner(1.0)
    aff._vedettes = (time.time(), {8: "GRATUIT", 9: "NOUVEAU"})
    aff._ouvrir_menu((int(aff.w * 0.5), int(aff.h * 0.22)))
    souris["pos"] = (0, 0)
    tourner(0.6)
    photo("menu_holo_mis_en_avant")
    verifier("mise en avant : dessin sans erreur", aff._menu_ouvert is not None)
    aff._menu_ouvert = None
    # menu de la fenêtre de discussion (copier / coller)
    aff._ouvrir_menu((int(aff.w * 0.4), int(aff.h * 0.1)), mode="edition")
    tourner(0.4)
    m = aff._menu_ouvert
    verifier("discussion : menu Coller/Copier/Couper", [l for c, _, l in aff._entrees_menu() if c][:3] == ["Coller", "Copier", "Couper"])
    verifier("discussion : il tient dans la fenêtre", pygame.Rect(0, 0, aff.w, aff.h).contains(m["rect"]))
    photo("menu_discussion")
    aff._clic_menu(zone_de(24).center)
    tourner(0.3)
    verifier("discussion : « Menu de Jarvis… » ouvre le grand menu", aff._menu_ouvert is not None and aff._menu_ouvert.get("mode") == "")
    # Échap referme
    ev = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="")
    pygame.event.post(ev)
    tourner(0.2)
    verifier("Échap referme le menu", aff._menu_ouvert is None)
    # lisible en Mode Holo : le menu est une zone « lisible » (verre presque opaque)
    aff._ouvrir_menu((int(aff.w * 0.5), int(aff.h * 0.22)))
    tourner(0.4)
    zones_l = aff._compo.zones_lisibles or []
    mr = aff._menu_ouvert["rect"]
    verifier("Mode Holo : le menu est dans les zones lisibles", any(x0 <= mr.left and x1 >= mr.right for x0, y0, x1, y1 in zones_l), zones_l)
except Exception:
    import traceback
    traceback.print_exc()
    ok = False
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés. Images : {dossier}", flush=True)
os._exit(0 if ok and not RATES else 1)
