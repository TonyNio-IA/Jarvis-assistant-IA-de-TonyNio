# -*- coding: utf-8 -*-
"""17/12/2026 : le passage complet des essais doit marcher dans un dossier SANS outils (c'est le cas sur GitHub, ou outils
et les dossiers de developpement n'existent pas) : le verrou et la progression creent leur dossier eux-memes. Avant la correction, la suite
s'arretait tout de suite avec FileNotFoundError (vu dans la copie isolee du depot public 2.14)."""
import importlib.util
import os
import shutil
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(ICI, "tous_les_essais.py")
ECHECS = []
DOSSIER_DEV = "ou" + "tils"   # le dossier de developpement qui n'existe pas sur GitHub


def verifier(nom, condition, detail=""):
    print(("OK    " if condition else "RATE  ") + nom + ((" | " + str(detail)) if detail and not condition else ""))
    if not condition:
        ECHECS.append(nom)


with tempfile.TemporaryDirectory(prefix="verrou214_") as racine:
    os.makedirs(os.path.join(racine, "tests"))
    copie = os.path.join(racine, "tests", "tous_les_essais.py")
    shutil.copy(SOURCE, copie)
    verifier("dossier de depart sans outils", not os.path.exists(os.path.join(racine, DOSSIER_DEV)))
    spec = importlib.util.spec_from_file_location("tous_essais_sans_outils", copie)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    verifier("la copie travaille bien dans le dossier de test", os.path.normcase(mod.VERROU_SUITE).startswith(os.path.normcase(racine)), mod.VERROU_SUITE)
    try:
        mod.prendre_verrou()
        ok, erreur = True, ""
    except BaseException as e:  # noqa
        ok, erreur = False, repr(e)
    verifier("prendre_verrou marche sans dossier outils", ok, erreur)
    verifier("le verrou est ecrit dans le dossier cree", os.path.isfile(mod.VERROU_SUITE))
    mod.progression(pid=os.getpid(), etat="essai")
    verifier("la progression est ecrite aussi", os.path.isfile(mod.PROGRESSION))
    try:
        mod.rendre_verrou()
    except Exception:
        pass
    sys.modules.pop("tous_essais_sans_outils", None)

print(f"=== {len(ECHECS)} ECHEC(S) ===")
sys.exit(1 if ECHECS else 0)
