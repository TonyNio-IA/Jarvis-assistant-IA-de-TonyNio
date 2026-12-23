# -*- coding: utf-8 -*-
"""2.22 : les modules Python ont tous une version exacte et une empreinte. Lecture seule et dossier provisoire, aucun réseau."""
import os
import re
import shutil
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_appliquer_maj as A
import jarvis_modules_verrou as V

ok = []


def verifier(nom, cond, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


for quoi, texte in (("modules", V.MODULES), ("ps5", V.PS5)):
    lignes = texte.split("\n")[:-1]
    verifier(f"{quoi} : chaque ligne a sa version et son empreinte", lignes and all(re.fullmatch(r"[a-z0-9-]+==[\w.+!]+ --hash=sha256:[0-9a-f]{64}", l) for l in lignes), [l for l in lignes if "sha256" not in l])
    demandes = V._noms((RACINE / V.FICHIERS[quoi]).read_text("utf-8"))
    connus = V._noms(texte)
    verifier(f"{quoi} : tout ce que Jarvis demande est dans la liste, à la même version", demandes and all(connus.get(n) == v for n, v in demandes.items()), {n: v for n, v in demandes.items() if connus.get(n) != v})
verifier("les dépendances sont là aussi, pas seulement les modules demandés", len(V._noms(V.MODULES)) > 2 * len(V._noms((RACINE / "requirements.txt").read_text("utf-8"))))
with tempfile.TemporaryDirectory() as d, patch.object(V, "adapte", lambda: True):
    for f in V.FICHIERS.values():
        shutil.copy2(RACINE / f, d)
    verifier("liste à jour : utilisée", V.liste("modules", d) == V.MODULES and V.liste("ps5", d) == V.PS5)
    p = Path(d, "requirements.txt")
    p.write_text(p.read_text("utf-8").replace("segno==", "segno==9"), "utf-8")
    verifier("requirements.txt a changé sans la liste : elle n'est pas utilisée", V.liste("modules", d) is None)
    p.unlink()
    verifier("requirements.txt absent : pas d'erreur", V.liste("modules", d) is None)
with patch.object(V, "adapte", lambda: False):
    verifier("autre Python ou autre Windows : pas utilisée", V.liste("modules") is None)

# la mise à jour s'en sert, et retombe sur l'ancienne façon si la liste ne convient pas
for convient, code in ((True, 0), (False, 0), (True, 1)):
    with tempfile.TemporaryDirectory() as d:
        appels = []
        faux = types.SimpleNamespace(dossier=d, chemin=lambda *x: os.path.join(d, *x), noter=lambda *a: None, sauvegarde=d)

        def pip(arguments, quoi, delai=3600):
            appels.append((arguments, Path(arguments[-1]).read_text("ascii") if arguments[-1].endswith("_empreintes.txt") else ""))
            return code
        faux.pip = pip
        with patch.object(A.subprocess, "run", lambda cmd, **k: (Path(cmd[-1]).write_text(V.MODULES, "ascii"), types.SimpleNamespace(returncode=0))[1] if convient else types.SimpleNamespace(returncode=3)):
            shutil.copy2(RACINE / "jarvis_modules_verrou.py", d)
            r = A.Application.installer_modules(faux, "modules", "requirements.txt", [], "Modules")
        if convient:
            verifier(f"mise à jour : pip exige les empreintes, code {code} rendu tel quel, sans second essai plus permissif", r == code and len(appels) == 1 and "--require-hashes" in appels[0][0] and appels[0][1] == V.MODULES, (r, appels))
            verifier("le fichier provisoire est retiré", not [n for n in os.listdir(d) if n.endswith("_empreintes.txt")])
        else:
            verifier("liste qui ne convient pas : installation comme avant", r == 0 and appels[0][0][-1].endswith("requirements.txt") and "--require-hashes" not in appels[0][0], appels)
corps = (RACINE / "installateur" / "corps.ps1")
if corps.exists():
    t = corps.read_text("utf-8-sig")
    verifier("installateur : modules et PS5 passent par la liste avec empreintes", t.count("Arguments-Modules $dossier $env_py") == 2 and "--require-hashes" in t)
print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} raté(s).")
sys.exit(0 if all(ok) else 1)
