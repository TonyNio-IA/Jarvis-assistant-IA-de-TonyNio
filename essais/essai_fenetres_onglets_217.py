# -*- coding: utf-8 -*-
"""2.17, retours des rapports 2.15/2.16 : fermeture des onglets (jamais toutes les applications), onglet nommé, « tous les
programmes en cours », plein écran d'un site ou d'un navigateur. Fenêtres FICTIVES : aucune fenêtre réelle n'est lue,
fermée ni agrandie, aucune touche n'est envoyée ; données dans un dossier provisoire."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_onglets_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
os.environ.setdefault("JARVIS_STYLE_ESSAI", "naturel")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_fenetres as F
import jarvis_extras as E
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

FEN = {"v": []}
fermees, touches, agrandies, devant = [], [], [], []
F.fenetres = lambda: list(FEN["v"])
F.fermer = lambda hwnd: fermees.append(hwnd)
F._touche = lambda *codes: touches.append(codes)
F.premier_plan = lambda hwnd: devant.append(hwnd)
F.agrandir = lambda hwnd: agrandies.append(hwnd)
F._constate = lambda verifie, attente=1.5: True
F._texte = lambda hwnd: next((t for h, t, p in FEN["v"] if h == hwnd), "")
F.active = lambda: FEN["v"][0][0] if FEN["v"] else None
F._CONTROLES.clear()
DEVANT = {"v": 0}
class _User32:
    GetForegroundWindow = staticmethod(lambda: DEVANT["v"])
F.user32 = _User32
def vide():
    del fermees[:], touches[:], agrandies[:], devant[:]

CHROME_YT = (1, "Chat qui danse - YouTube - Google Chrome", "chrome")
FIREFOX = (2, "Recette de crêpes — Mozilla Firefox", "firefox")
BLOC = (3, "Sans titre - Bloc-notes", "notepad")
WORD = (4, "Rapport.docx - Word", "winword")
EXPLO = (5, "Documents", "explorer")

# ------------------------------------------------------------------ 1. « ferme tous les onglets » : seulement les navigateurs
attentes = []
confirmer = lambda action: attentes.append(action)
FEN["v"] = [CHROME_YT, FIREFOX, BLOC, WORD, EXPLO]
for p in ("ferme tous les onglets", "ferme toutes mes pages", "ferme toutes les pages internet", "tu peux fermer tous les onglets de chrome",
          "ferme tous les onglets du navigateur s'il te plaît", "ferme tous mes sites ouverts"):
    vide(); del attentes[:]
    r = E.commande_ferme_tout(p, confirmer) or ""
    verifier(len(attentes) == 1 and not fermees and "onglets" in r and "oui" in r.lower(),
             f"« {p} » : confirmation demandée, rien fermé avant le oui", r)
    verifier(attentes and attentes[0] is not E._fermer_tout, f"« {p} » : ce n'est PAS la fermeture de toutes les applications")
    suite = attentes[0]() if attentes else ""
    verifier(sorted(fermees) == [1, 2] and "restent ouvertes" in suite,
             f"« {p} » après le oui : seuls les navigateurs sont fermés", f"{fermees} {suite}")
FEN["v"] = [BLOC, WORD]
vide(); del attentes[:]
r = E.commande_ferme_tout("ferme tous les onglets", confirmer) or ""
verifier(not attentes and not fermees and "Aucun navigateur" in r, "aucun navigateur ouvert : dit, sans confirmation ni fermeture", r)

# ------------------------------------------------------------------ 2. fermeture générale : formulations ajoutées, confirmation gardée
FEN["v"] = [CHROME_YT, BLOC]
for p in ("ferme toutes les fenêtres", "ferme tous les programmes en cours", "ferme toutes les applications en cours d'utilisation",
          "ferme tous les programmes ouverts", "ferme tous les logiciels qui tournent"):
    vide(); del attentes[:]
    r = E.commande_ferme_tout(p, confirmer) or ""
    verifier(attentes == [E._fermer_tout] and not fermees and "oui" in r.lower(), f"« {p} » : confirmation avant de tout fermer", r)
for p in ("ferme l'onglet", "ferme la page", "ferme tous les volets", "ferme toutes les lumières", "ferme tous les onglets et éteins le pc",
          "ne ferme pas tous les onglets", "ferme le programme en cours"):
    vide(); del attentes[:]
    r = E.commande_ferme_tout(p, confirmer)
    verifier(r is None and not attentes and not fermees, f"« {p} » : pas pris ici", str(r))

# ------------------------------------------------------------------ 3. « ferme la page YouTube » : l'onglet affiché, pas la fenêtre
FEN["v"] = [CHROME_YT, FIREFOX, BLOC]
for p in ("ferme la page youtube", "ferme l'onglet youtube", "ferme le site youtube s'il te plaît", "ferme la page de youtube"):
    vide()
    r = F.commande(p) or ""
    verifier(touches == [(0x11, 0x57)] and devant == [1] and not fermees and "onglet" in r,
             f"« {p} » : Ctrl+W sur l'onglet affiché, aucune fenêtre fermée", f"{touches} {devant} {fermees} {r}")
for p in ("ferme la page publicitaire", "ferme l'onglet facebook"):
    vide()
    r = F.commande(p) or ""
    verifier(not touches and not fermees and "rien fermé" in r, f"« {p} » sans onglet de ce nom : rien fermé, dit", f"{touches} {fermees} {r}")
FEN["v"] = [(7, "YouTube notes.txt - Bloc-notes", "notepad"), WORD]
vide()
r = F.commande("ferme la page youtube") or ""
verifier(not touches and not fermees and "rien fermé" in r, "un fichier nommé YouTube dans le bloc-notes n'est pas un onglet", f"{touches} {fermees} {r}")
FEN["v"] = [CHROME_YT, (8, "Musique - YouTube - Mozilla Firefox", "firefox")]
vide()
r = F.commande("ferme la page youtube") or ""
verifier(not touches and not fermees, "deux onglets YouTube possibles : on ne devine pas, rien fermé", f"{touches} {fermees} {r}")
DEVANT["v"] = 8
vide()
r = F.commande("ferme la page youtube") or ""
verifier(touches == [(0x11, 0x57)] and devant == [8] and not fermees, "deux onglets YouTube, l'un est devant : c'est celui-là", f"{touches} {devant} {r}")
DEVANT["v"] = 0
FEN["v"] = [CHROME_YT, BLOC]
for p in ("ferme la page en cours", "ferme la page"):
    vide()
    r = F.commande(p)
    verifier(not touches and not fermees, f"« {p} » : laissé au raccourci habituel, rien fait ici", f"{touches} {fermees} {r}")
vide()
F.commande("ferme toutes les pages youtube")
verifier(not touches and not fermees, "« toutes les pages … » n'est jamais traité comme un onglet nommé", f"{touches} {fermees}")

# ------------------------------------------------------------------ 4. agrandir une fenêtre n'est pas le plein écran vidéo
PLEIN = {"v": set()}                                   # fenêtres fictives qui recouvrent tout leur écran
F._couvre_ecran = lambda hwnd: hwnd in PLEIN["v"]
def touche_fictive(*codes):
    touches.append(codes)
    if codes == (0x46,) and BASCULE["v"]:
        PLEIN["v"] ^= {DEVANT["v"]}
    if codes == (0x1B,):
        PLEIN["v"].discard(DEVANT["v"])
BASCULE = {"v": True}
F._touche = touche_fictive
def devant_fictif(hwnd):
    devant.append(hwnd)
    DEVANT["v"] = hwnd
F.premier_plan = devant_fictif
F._constate = lambda verifie, attente=1.5: bool(verifie())   # l'état fictif est réellement contrôlé
F._CONTROLES[F.agrandir] = lambda h: h in agrandies
CHROME_ACCUEIL = (6, "(3) YouTube - Google Chrome", "chrome")
CHROME_NETFLIX = (7, "Netflix - Google Chrome", "chrome")
EDGE_YT = (8, "Concert complet - YouTube - Microsoft Edge", "msedge")
JEU = (9, "YouTube Simulator", "jeu")

# 4a. une fenêtre : agrandie, jamais de touche
FEN["v"] = [BLOC, CHROME_YT]
for p, attendu in (("mets la page chrome en plein écran", [1]), ("mets chrome en plein écran", [1]), ("agrandis youtube", [1]),
                   ("mets la fenêtre youtube en plein écran", [1]), ("mets le bloc-notes en plein écran", [3])):
    vide(); PLEIN["v"] = set()
    r = F.commande(p) or ""
    verifier(agrandies == attendu and not touches and not fermees, f"« {p} » : fenêtre agrandie, aucune touche", f"{agrandies} {touches} {r}")
FEN["v"] = [BLOC, WORD]
vide()
r = F.commande("mets la page chrome en plein écran") or ""
verifier(not agrandies and not touches and "rien agrandi" in r, "navigateur nommé sans fenêtre : dit, rien agrandi", r)

# 4b. la vidéo d'un service : touche F vers l'onglet affiché, mis devant et constaté
FEN["v"] = [BLOC, CHROME_YT]
for p in ("youtube en plein écran", "active le mode plein écran de youtube", "je voudrais youtube en plein écran",
          "la page youtube en plein écran"):
    vide(); PLEIN["v"] = set(); DEVANT["v"] = 3
    r = F.commande(p) or ""
    verifier(touches == [(0x46,)] and devant == [1] and not agrandies and "est en plein écran" in r and "Échap" in r,
             f"« {p} » : YouTube mis devant, touche F, plein écran constaté", f"{touches} {devant} {agrandies} {r}")
vide(); PLEIN["v"] = {1}; DEVANT["v"] = 1
r = F.commande("youtube en plein écran") or ""
verifier(not touches and "déjà en plein écran" in r, "déjà en plein écran : aucune touche (F en ferait sortir)", f"{touches} {r}")
vide(); PLEIN["v"] = set(); DEVANT["v"] = 3; BASCULE["v"] = False
r = F.commande("youtube en plein écran") or ""
verifier(touches == [(0x46,)] and "n'est pas passée en plein écran" in r, "touche sans effet : l'échec est dit, pas de seconde touche", f"{touches} {r}")
BASCULE["v"] = True
FEN["v"] = [BLOC, CHROME_NETFLIX]
vide(); PLEIN["v"] = set(); DEVANT["v"] = 3
r = F.commande("active le mode plein écran de netflix") or ""
verifier(touches == [(0x46,)] and devant == [7] and "Netflix" in r, "Netflix affiché : touche F vers sa fenêtre", f"{touches} {devant} {r}")

# 4c. aucune cible sûre : aucune touche, la limite est expliquée
for fen, p, mot in (([BLOC, WORD], "youtube en plein écran", "aucune touche"),
                    ([BLOC, FIREFOX], "active le mode plein écran de netflix", "aucune touche"),
                    ([BLOC, CHROME_ACCUEIL], "youtube en plein écran", "n'est pas une vidéo"),
                    ([BLOC, JEU], "youtube en plein écran", "aucune touche"),
                    ([BLOC, CHROME_YT, EDGE_YT], "youtube en plein écran", "plusieurs")):
    FEN["v"] = fen
    vide(); PLEIN["v"] = set(); DEVANT["v"] = 3
    r = F.commande(p) or ""
    verifier(not touches and not agrandies and not devant and mot in r and "aucune touche" in r,
             f"« {p} » sans cible sûre ({mot}) : rien envoyé, limite dite", f"{touches} {agrandies} {devant} {r}")
FEN["v"] = [BLOC, CHROME_YT, EDGE_YT]
vide(); PLEIN["v"] = set(); DEVANT["v"] = 8
r = F.commande("youtube en plein écran") or ""
verifier(touches == [(0x46,)] and 8 in PLEIN["v"] and 1 not in PLEIN["v"], "deux vidéos, l'une devant : c'est celle-là", f"{touches} {r}")
FEN["v"] = [BLOC, CHROME_YT]
vide(); PLEIN["v"] = set(); DEVANT["v"] = 3
F.premier_plan = lambda hwnd: devant.append(hwnd)      # Windows refuse de mettre la fenêtre devant
r = F.commande("youtube en plein écran") or ""
verifier(not touches and "aucune touche" in r, "fenêtre impossible à mettre devant : aucune touche", f"{touches} {r}")
F.premier_plan = devant_fictif

# 4d. sortir du plein écran : Échap seulement vers un navigateur vraiment en plein écran devant
FEN["v"] = [BLOC, CHROME_YT, JEU]
for p in ("quitte le plein écran", "sors du plein écran", "enlève le mode plein écran"):
    vide(); PLEIN["v"] = {1}; DEVANT["v"] = 1
    r = F.commande(p) or ""
    verifier(touches == [(0x1B,)] and "n'est plus en plein écran" in r, f"« {p} » : Échap vers la vidéo en plein écran", f"{touches} {r}")
for etat, dev, quoi in ((set(), 1, "navigateur devant mais pas en plein écran"), ({9}, 9, "jeu en plein écran devant"),
                        ({1}, 3, "plein écran derrière une autre fenêtre")):
    vide(); PLEIN["v"] = set(etat); DEVANT["v"] = dev
    r = F.commande("quitte le plein écran") or ""
    verifier(not touches and "aucune touche" in r, f"sortie refusée ({quoi}) : aucune touche", f"{touches} {r}")

# 4e. ce qui ne regarde pas les fenêtres
FEN["v"] = [BLOC, WORD]
for p in ("mets la vidéo en plein écran", "le match en plein écran", "c'est quoi le mode plein écran", "monte le son"):
    vide()
    r = F.commande(p)
    verifier(r is None and not agrandies and not touches, f"« {p} » : pas pris par les fenêtres", f"{agrandies} {touches} {r}")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
