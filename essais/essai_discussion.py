# -*- coding: utf-8 -*-
"""Essai de la fenêtre de discussion (au-dessus du réacteur) : affichage, frappe au clavier, envoi,
disparition en veille. Ouvre un réacteur d'essai quelques secondes, sans toucher au Jarvis qui tourne
ni à sa position. Images dans tests\\rendus\\discussion_*.png."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os
import socket
import sys
import tempfile
import time

sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
socket.socket.bind = lambda *a, **k: None            # ne pas gêner le Jarvis qui tourne
socket.socket.listen = lambda *a, **k: None
import jarvis_reacteur as r
import jarvis_affichage
import jarvis_claude
import jarvis_voix
import pygame

erreurs = 0


def verifier(nom, condition, detail=""):
    global erreurs
    print(("OK    " if condition else "ECHEC ") + nom + (f" ({detail})" if detail else ""), flush=True)
    if not condition:
        erreurs += 1


dossier = tempfile.mkdtemp()
r.FICHIER_POSITION = os.path.join(dossier, "position.txt")
with open(r.FICHIER_POSITION, "w") as f:               # une position d'avant la fenêtre de discussion
    f.write("300,400")
aff = jarvis_affichage.Affichage(r)
jarvis_claude.afficher_texte = r.changer_texte
jarvis_voix.afficher = lambda texte: jarvis_claude.sous_titre(texte, reponse=True)
os.makedirs(os.path.join(_RACINE, "tests", "rendus"), exist_ok=True)


def tourner(secondes, nom=None):
    fin = time.time() + secondes
    while time.time() < fin:
        aff._evenements()
        aff.image()
        pygame.display.flip()
        time.sleep(1 / 60)
    if nom:
        pygame.image.save(aff.ecran, os.path.join(_RACINE, "tests", "rendus", f"discussion_{nom}.png"))


# --- Position : le réacteur ne bouge pas, la fenêtre a grandi vers le haut
x, y = aff._position()
# Même ancrage si le panneau tient, sinon le bord visible le plus proche.
largeur = jarvis_affichage.user32.GetSystemMetrics(0)
hauteur = jarvis_affichage.user32.GetSystemMetrics(1)
attendu = (min(300, max(0, largeur - aff.w)), min(max(0, 400 - aff.haut), max(0, hauteur - aff.h)))
verifier("position reprise : ancrage dans les bornes de l'écran", (x, y) == attendu, f"{x},{y} attendu {attendu}")
verifier("panneau entièrement visible sur un écran suffisant",
         0 <= x and 0 <= y and x + min(aff.w, largeur) <= largeur and y + min(aff.h, hauteur) <= hauteur)
verifier("position réécrite au nouveau format", open(r.FICHIER_POSITION).read() == "%d,%d,2" % (x, y))
aff2_valeurs = [int(v) for v in open(r.FICHIER_POSITION).read().split(",")]
verifier("format relu sans nouveau décalage", len(aff2_valeurs) == 3)

# --- Au repos : l'invitation à écrire
r.etat_actuel = "veille"
tourner(3.0, "1_repos")          # (le réacteur met DUREE_NAISSANCE = 2,4 s à se former au lancement)
verifier("zone de discussion présente quand le réacteur est déployé", aff._zone_discussion is not None)
zone = aff._zone_discussion
verifier("la discussion est au-dessus du réacteur", zone.bottom <= aff.yr)
# le panneau du bas = les jauges système (66, ou 30 sans elles) + les deux marges : mesuré sur la vraie formule
import jarvis_reacteur as _rr
verifier("le panneau du bas garde la taille prévue (jauges : 66 + marges)",
         aff.h - (aff.yr + aff.d) - aff.socle <= int((66 if _rr.AFFICHER_SYSTEME else 30) * aff.s) + 2 * aff.m + 1)
# Mode Holo : le devant de la table (socle) se place entre le réacteur et le panneau
verifier("Mode Holo : le panneau commence sous le devant de la table", aff.yp == aff.yr + aff.d + aff.socle)

# --- La demande dite : écrite au fil de l'eau, puis entière
r.etat_actuel = "ecoute"
jarvis_claude.sous_titre("quel temps fera-t-il", en_direct=True)
tourner(0.6, "2_ecoute")
r.etat_actuel = "traitement"
jarvis_claude.sous_titre("Quel temps fera-t-il demain ?")
tourner(0.6, "3_demande")
verifier("la demande est affichée", r.texte_actuel == "Quel temps fera-t-il demain ?" and not r.texte_reponse)

# --- La réponse la remplace (et un long texte n'est plus coupé à 44 caractères)
longue = ("Demain, le temps sera plutôt ensoleillé le matin, avec quelques nuages en début d'après-midi. "
          "Les températures iront de 6 degrés au lever du jour à 15 degrés dans l'après-midi. Le vent sera "
          "faible, de secteur ouest. Aucune pluie n'est attendue avant la soirée, où quelques averses pourront "
          "arriver par l'ouest. Pense quand même à prendre une veste si tu sors tôt.")
r.etat_actuel = "reponse"
jarvis_voix._garde_affichage = 0
jarvis_voix.afficher(longue)
tourner(0.6, "4_reponse_debut")
verifier("la réponse a remplacé la demande, en entier", r.texte_actuel == longue and r.texte_reponse)
lignes = aff._mettre_en_lignes(longue, zone.width - 22 * aff.s)
verifier("le long texte tient sur plusieurs lignes", len(lignes) > jarvis_affichage.LIGNES_DISCUSSION, str(len(lignes)))
largeur = max(aff.police_discussion.size(l)[0] for l in lignes)
verifier("aucune ligne ne dépasse de la fenêtre", largeur <= zone.width - 22 * aff.s, f"{largeur} / {zone.width}")
r.texte_depuis -= 14                                    # 14 secondes plus tard : le texte a défilé
tourner(0.4, "5_reponse_suite")
verifier("le texte reste tant que Jarvis parle", bool(r.texte_actuel))

# --- Écrire : un clic dans la discussion, la frappe, Entrée
while not jarvis_claude.demandes_ecrites.empty():
    jarvis_claude.demandes_ecrites.get()
pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=zone.center))
tourner(0.2)
verifier("un clic dans la discussion ouvre la saisie", aff._saisie == "")
for lettre in "Quelle heure est-il à Tokyoo":
    pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text=lettre))
pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE, mod=0, unicode=""))
pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text=" ?"))
tourner(0.5, "6_saisie")
verifier("la frappe s'écrit (accents compris), Retour arrière efface", aff._saisie == "Quelle heure est-il à Tokyo ?",
         repr(aff._saisie))
pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0, unicode="\r"))
tourner(0.3, "7_envoyee")
verifier("Entrée envoie la demande à Jarvis", not jarvis_claude.demandes_ecrites.empty()
         and jarvis_claude.demandes_ecrites.get() == "Quelle heure est-il à Tokyo ?")
verifier("la phrase envoyée reste affichée", r.texte_actuel == "Quelle heure est-il à Tokyo ?")
verifier("la saisie est vidée, prête pour la suite", aff._saisie == "")
pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN, mod=0, unicode="\r"))
tourner(0.2)
verifier("Entrée sans rien écrire n'envoie rien", jarvis_claude.demandes_ecrites.empty())
pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text="brouillon"))
pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode=""))
tourner(0.2)
verifier("Échap annule la saisie", aff._saisie is None)
pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, text="x"))
tourner(0.2)
verifier("hors saisie, le clavier n'écrit rien", aff._saisie is None)

# --- Un texte à garder (code du Wi-Fi invité) n'est pas remplacé par la phrase dite ensuite
jarvis_voix.montrer("Wi-Fi invité : abcd-efgh-jkmn")
jarvis_voix.afficher and None
import jarvis_voix as v
garde = v._garde_affichage > time.time() + 10
verifier("un texte montré sans être dit est gardé à l'écran", garde and r.texte_actuel.startswith("Wi-Fi invité"))
v._garde_affichage = 0

# --- En veille : le réacteur rétrécit et la discussion disparaît ; la souris la fait revenir
r.etat_actuel = "veille"
r.texte_actuel = ""
aff._fin_active = 0
jarvis_affichage.DELAI_DISCRET = 0.001      # (0 veut dire « jamais » depuis l'ajout du réglage)
aff._dernier_eveil = 0
aff._survol = lambda: False
tourner(3.0, "8_veille")
verifier("en veille, le réacteur est rétréci", aff._forme < 0.1, f"{aff._forme:.2f}")
verifier("en veille, la discussion a disparu", aff._zone_discussion is None)
haut = pygame.surfarray.array3d(aff.ecran)[:, :aff.haut, :]
verifier("en veille, rien n'est dessiné en haut de la fenêtre",
         bool((haut == jarvis_affichage.CLE).all()))
verifier("en veille, les jauges restent (petit panneau)", aff._zone_compacte is not None)
aff._survol = lambda: True                              # la souris passe sur le réacteur
tourner(1.5, "9_survol")
verifier("au survol, la discussion revient", aff._zone_discussion is not None)
aff._survol = lambda: False
r.etat_actuel = "ecoute"                                # Jarvis est sollicité
tourner(0.1)
r.etat_actuel = "veille"
tourner(2.5)
aff._dernier_eveil = 0
tourner(2.5)
r.etat_actuel = "ecoute"
tourner(1.5)
verifier("quand Jarvis est sollicité, la discussion revient", aff._zone_discussion is not None)

print("erreurs :", erreurs, flush=True)
os._exit(1 if erreurs else 0)
