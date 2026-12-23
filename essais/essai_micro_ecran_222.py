"""2.22 : rallumer le micro après une coupure entière ne fait plus redémarrer Jarvis ; le réacteur reste sur son écran quand
l'animation change de mode. Vrai code pris dans les fichiers : ni micro, ni fenêtre, ni réseau."""
import os, sys
import tempfile
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="microecran222_")      # jamais les vraies données
import ast
import collections
import ctypes
import ctypes.wintypes
import types
import numpy as np

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
echecs = 0


def verifier(nom, ok):
    global echecs
    echecs += not ok
    print(("OK    " if ok else "ECHEC ") + nom)


def arbre(nom):
    return ast.parse(open(os.path.join(RACINE, nom), encoding="utf-8-sig").read())


# 1. la boucle d'écoute : tout ce qui suit la partie « micro coupé », jusqu'à la mesure du son, joué avec un bloc vide
principal = next(f for f in arbre("jarvis_claude.py").body if getattr(f, "name", "") == "main")
boucle = next(n for n in ast.walk(principal) if isinstance(n, ast.While)
              and any("_battement_micro_ferme" in ast.dump(x) for x in n.body))
corps = boucle.body
coupe = next(i for i, x in enumerate(corps) if isinstance(x, ast.If) and isinstance(x.test, ast.Name) and x.test.id == "micro_coupe")
mesure = next(i for i, x in enumerate(corps) if isinstance(x, ast.If) and isinstance(x.test, ast.Name) and x.test.id == "ECONOMIE_SILENCE")
verifier("la boucle d'écoute est bien celle attendue", coupe < mesure)
garde = corps[coupe + 1]
son = ast.Module([ast.For(ast.Name("data", ast.Store()), ast.Name("blocs", ast.Load()), [garde, corps[mesure].body[0]], [])], [])
ast.fix_missing_locations(son)
code = compile(son, "boucle", "exec")
espace = {"np": np, "blocs": [b"", np.full(1600, 8192, np.int16).tobytes(), b""]}
try:
    exec(code, espace)
    verifier("bloc vide après la coupure : ignoré, sans erreur", True)
except ValueError as erreur:
    verifier(f"bloc vide après la coupure : ignoré, sans erreur ({erreur})", False)
verifier("un vrai son est toujours mesuré", abs(espace.get("crete", 0) - 0.25) < 1e-6)
sans = ast.Module([ast.For(ast.Name("data", ast.Store()), ast.Name("blocs", ast.Load()), [corps[mesure].body[0]], [])], [])
ast.fix_missing_locations(sans)
try:
    exec(compile(sans, "avant", "exec"), {"np": np, "blocs": [b""]})
    verifier("sans la correction, la panne est bien reproduite", False)
except ValueError:
    verifier("sans la correction, la panne est bien reproduite", True)

# 2. le réacteur reste sur son écran
classe = next(c for c in arbre("jarvis_affichage.py").body if getattr(c, "name", "") == "Affichage")
info = next(c for c in arbre("jarvis_affichage.py").body if getattr(c, "name", "") == "_INFO_ECRAN")
fonctions = [f for f in classe.body if getattr(f, "name", "") in ("_bornes_ecran", "_place_dans_ecran")]
ECRAN = {"zone": (2560, 0, 5120, 1440), "ok": 1}


class FauxEcrans:
    def MonitorFromWindow(self, fenetre, drapeau):
        return 1

    def GetMonitorInfoW(self, ecran, pointeur):
        if ECRAN["ok"]:
            m = pointeur._obj.rcMonitor
            m.left, m.top, m.right, m.bottom = ECRAN["zone"]
        return ECRAN["ok"]


e2 = {"ctypes": ctypes, "_ecrans": FauxEcrans(), "user32": types.SimpleNamespace(GetSystemMetrics=lambda i: (2560, 1440)[i])}
exec(compile(ast.Module([info] + fonctions, []), "affichage", "exec"), e2)
r = types.SimpleNamespace(hwnd=1, w=400, h=600)
bornes = lambda: e2["_bornes_ecran"](r)
place = lambda centre, bas: e2["_place_dans_ecran"](r, centre, bas, bornes())
verifier("écran 2 à droite : il y reste, au même endroit", place(4000, 1200) == (3800, 600))
verifier("collé au bord de l'écran 2 : il ne déborde pas", place(5100, 1440) == (4720, 840))
ECRAN["zone"] = (-1920, 0, 0, 1080)
verifier("écran 2 à gauche (positions négatives) : il y reste", place(-900, 900) == (-1100, 300))
ECRAN["zone"] = (0, 0, 2560, 1440)
verifier("un seul écran : comme avant", place(2500, 1500) == (2160, 840))
ECRAN["ok"] = 0
verifier("Windows ne répond pas : écran principal, comme avant", bornes() == (0, 0, 2560, 1440))
changer = next(f for f in classe.body if getattr(f, "name", "") == "_changer_echelle")
verifier("le changement de mode s'en sert", "_bornes_ecran" in ast.dump(changer) and "_place_dans_ecran" in ast.dump(changer)
         and "GetSystemMetrics" not in ast.dump(changer))
print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
