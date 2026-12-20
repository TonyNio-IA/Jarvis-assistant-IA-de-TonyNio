# -*- coding: utf-8 -*-
"""2.17 : « mets la vidéo / YouTube / Netflix en plein écran » (jarvis_demandes1412) passe par le traitement sécurisé de
jarvis_fenetres : une cible sûre, mise devant et constatée, jamais de touche si la vidéo est déjà en plein écran, résultat
contrôlé. De bout en bout par commande_instantanee. Fenêtres, touches et état FICTIFS : aucune fenêtre réelle n'est lue ni
touchée, aucune touche n'est envoyée ; données dans un dossier provisoire."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_plein_ecran_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
os.environ.setdefault("JARVIS_STYLE_ESSAI", "naturel")
racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, racine)
sys.path.insert(0, os.path.join(racine, "tests"))
import bac_a_sable as bac
import jarvis_fenetres as F
import jarvis_demandes1412 as D
c = bac.c
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

FEN, DEVANT, PLEIN, BASCULE, REFUS = {"v": []}, {"v": 0}, {"v": set()}, {"v": True}, {"v": False}
touches, devant, agrandies = [], [], []
def touche_fenetres(*codes):
    touches.append(codes)
    if codes == (0x46,) and BASCULE["v"]:
        PLEIN["v"] ^= {DEVANT["v"]}
def mettre_devant(hwnd):
    devant.append(hwnd)
    if not REFUS["v"]:
        DEVANT["v"] = hwnd
F.fenetres = lambda: list(FEN["v"])
F._touche = touche_fenetres
F.premier_plan = mettre_devant
F.agrandir = lambda hwnd: agrandies.append(hwnd)
F.active = lambda: DEVANT["v"] or None
F._texte = lambda hwnd: next((t for h, t, p in FEN["v"] if h == hwnd), "")
F._constate = lambda verifie, attente=1.5: bool(verifie())
F._couvre_ecran = lambda hwnd: hwnd in PLEIN["v"]
F.user32 = type("U", (), {"GetForegroundWindow": staticmethod(lambda: DEVANT["v"])})
anciennes = []
D._touche = lambda code: anciennes.append(code)        # l'ancien envoi direct : ne doit plus jamais servir
D._titre_devant = lambda: F._texte(DEVANT["v"])

YT = (1, "Mon clip - YouTube - Google Chrome", "chrome")
NETFLIX = (2, "Netflix - Microsoft Edge", "msedge")
BLOC = (3, "Sans titre - Bloc-notes", "notepad")
ACCUEIL = (4, "YouTube - Google Chrome", "chrome")
VLC = (5, "film.mkv - Lecteur multimédia VLC", "vlc")
JEU = (6, "YouTube Simulator", "jeu")

def dire(phrase, fen, dev, plein=(), bascule=True, refus=False):
    FEN["v"], DEVANT["v"], PLEIN["v"], BASCULE["v"], REFUS["v"] = list(fen), dev, set(plein), bascule, refus
    del touches[:], devant[:], agrandies[:], anciennes[:]
    return str(c.commande_instantanee([phrase]) or "")

# ------------------------------------------------------------------ 1. cible sûre : touche F, résultat constaté
for phrase, fen, dev, cible in (("mets la vidéo en plein écran", [YT, BLOC], 1, 1),
                                ("mets la vidéo en plein écran", [BLOC, YT], 3, 1),          # la seule vidéo, derrière
                                ("mets youtube en plein écran", [BLOC, YT, NETFLIX], 3, 1),
                                ("mets netflix en plein écran", [BLOC, YT, NETFLIX], 3, 2),
                                ("tu peux mettre la vidéo en grand ?", [YT, NETFLIX], 2, 2),   # deux vidéos : celle de devant
                                ("mets le film en plein écran", [BLOC, VLC], 5, 5),
                                ("passe la série sur grand écran s'il te plaît", [NETFLIX, BLOC], 2, 2)):
    r = dire(phrase, fen, dev)
    verifier(touches == [(0x46,)] and not anciennes and PLEIN["v"] == {cible} and DEVANT["v"] == cible
             and "est en plein écran" in r and not agrandies,
             f"« {phrase} » (devant : {dev}) : touche F vers la fenêtre {cible}, plein écran constaté",
             f"{touches} {anciennes} {PLEIN['v']} {r[:150]}")

# ------------------------------------------------------------------ 2. aucune touche
r = dire("mets la vidéo en plein écran", [YT, BLOC], 1, plein={1})
verifier(not touches and not anciennes and "déjà en plein écran" in r, "déjà en plein écran : aucune touche (F en ferait sortir)", f"{touches} {r[:150]}")
for phrase, fen, dev, mot in (("mets la vidéo en plein écran", [BLOC], 3, "Je ne vois pas de vidéo devant"),
                              ("mets la vidéo en plein écran", [BLOC, JEU], 6, "Je ne vois pas de vidéo devant"),
                              ("mets la vidéo en plein écran", [BLOC, ACCUEIL], 4, "Je ne vois pas de vidéo devant"),
                              ("mets la vidéo en plein écran", [BLOC, YT, NETFLIX], 3, "plusieurs vidéos"),
                              ("mets youtube en plein écran", [BLOC, NETFLIX], 2, "Je ne vois pas de vidéo YouTube"),
                              ("mets youtube en plein écran", [BLOC, ACCUEIL], 4, "n'est pas une vidéo"),
                              ("mets netflix en plein écran", [YT, BLOC], 1, "Je ne vois pas de vidéo Netflix")):
    r = dire(phrase, fen, dev)
    verifier(not touches and not anciennes and not devant and not agrandies and mot in r and "aucune touche" in r,
             f"« {phrase} » sans cible sûre ({mot}) : rien envoyé, limite dite", f"{touches} {anciennes} {devant} {r[:170]}")
r = dire("mets youtube en plein écran", [BLOC, YT], 3, refus=True)
verifier(not touches and not anciennes and "aucune touche" in r, "fenêtre impossible à mettre devant : aucune touche", f"{touches} {r[:150]}")
r = dire("mets la vidéo en plein écran", [YT, BLOC], 1, bascule=False)
verifier(touches == [(0x46,)] and "n'est pas passée en plein écran" in r, "touche sans effet : l'échec est dit, une seule touche", f"{touches} {r[:150]}")
F.fenetres = lambda: (_ for _ in ()).throw(OSError("Windows ne répond pas"))
r = dire("mets la vidéo en plein écran", [YT], 1)
verifier(not touches and not anciennes and "aucune touche" in r, "fenêtres illisibles : aucune touche, c'est dit", f"{touches} {r[:150]}")
F.fenetres = lambda: list(FEN["v"])

# ------------------------------------------------------------------ 3. ce qui ne change pas
r = dire("agrandis le bloc-notes", [YT, BLOC], 1)
verifier(agrandies == [3] and not touches, "« agrandis le bloc-notes » : une fenêtre agrandie, aucune touche", f"{agrandies} {touches} {r[:120]}")
r = dire("mets la musique en pause", [YT, BLOC], 1)
verifier((0x46,) not in touches and 0x46 not in anciennes, "une autre demande n'envoie jamais F")
verifier(D.plein_ecran("quel temps fait il") is None and D.plein_ecran("mets la video en pause") is None,
         "le plein écran vidéo ne prend pas d'autres phrases")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
