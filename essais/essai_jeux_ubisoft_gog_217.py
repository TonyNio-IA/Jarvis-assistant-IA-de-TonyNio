# -*- coding: utf-8 -*-
"""2.17 (objectif 10) : jeux Ubisoft Connect et GOG Galaxy installés sans raccourci. Registre FICTIF (lecture remplacée),
dossiers de jeux fictifs provisoires ; rien n'est lancé (os.startfile remplacé par un témoin)."""
import contextlib, io, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
base = tempfile.mkdtemp(prefix="essai_ubi_gog_")
ac = os.path.join(base, "Assassin's Creed Valhalla")
os.makedirs(ac)
gog_dir = os.path.join(base, "The Witcher 3")
os.makedirs(gog_dir)
gog_exe = os.path.join(gog_dir, "witcher3.exe")
open(gog_exe, "wb").close()
REGISTRE = {r"SOFTWARE\Ubisoft\Launcher\Installs": {"13504": {"InstallDir": ac.replace("\\", "/") + "/"},
                                                     "999": {"InstallDir": os.path.join(base, "Jeu desinstalle")}},
            r"SOFTWARE\GOG.com\Games": {"1207664643": {"gameName": "The Witcher 3: Wild Hunt", "exe": gog_exe}}}
c._lire_registre = lambda chemin: REGISTRE.get(chemin, {})
OUVERTS = []
_sf = c.os.startfile
c.os.startfile = OUVERTS.append
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del OUVERTS[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""

r = dit("lance Assassin's Creed Valhalla")
verifier(OUVERTS == ["uplay://launch/13504/0"] and "Ubisoft Connect" in r, "Ubisoft : lancé comme son raccourci", (OUVERTS, r))
r = dit("lance the witcher 3")
verifier(OUVERTS == [gog_exe] and "GOG Galaxy" in r, "GOG : « the witcher 3 » (nom partiel) → son programme", (OUVERTS, r))
r = dit("Jarvis, ouvre-moi assassin creed valhalla")
verifier(OUVERTS == ["uplay://launch/13504/0"], "inédite : « ouvre-moi assassin creed valhalla »", (OUVERTS, r))
verifier(c._jeu_lanceurs("jeu desinstalle") is None, "jeu dont le dossier n'existe plus : ignoré")
verifier(c._jeu_lanceurs("chrome") is None, "autre nom : pas un jeu de ces lanceurs")
c._lire_registre = lambda chemin: {}
verifier(c._jeu_lanceurs("the witcher 3") is None, "sans lanceur installé : rien")
c.os.startfile = _sf
shutil.rmtree(base, ignore_errors=True)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
