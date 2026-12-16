# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 3) : le carnet des incidents est-il vraiment écrit ?
- une écriture ratée (fichier occupé) n'est pas comptée comme faite : Jarvis réessaie tout seul ;
- une fermeture « brutale » de Jarvis (os._exit, utilisé par le réacteur et l'affichage) écrit d'abord le carnet :
  les incidents en attente ne sont plus perdus ;
- plus aucun os._exit direct dans le réacteur, l'affichage et le cerveau.
Dossier provisoire ; aucun vrai fichier de Jarvis n'est touché."""
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DONNEES = tempfile.mkdtemp(prefix="essai_incidents_ecriture_")
os.environ["JARVIS_DONNEES_ESSAI"] = DONNEES
sys.path.insert(0, RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_incidents as I

ok = total = 0


def verifier(cond, texte, detail=""):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK   " if cond else "RATÉ ") + texte + ("" if cond else f"  [{detail}]"))


def sur_disque():
    try:
        return json.load(open(I._chemin(), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


# ---- 1. l'écriture échoue deux fois (fichier occupé) : elle est retentée, l'incident finit sur le disque
I.ATTENTE_NOUVEL_ESSAI_S = 0.2
_vrai_replace = os.replace
echecs = [2]


def replace_capricieux(a, b):
    if echecs[0] > 0 and str(b).endswith("incidents.json"):
        echecs[0] -= 1
        raise PermissionError("fichier occupé (essai)")
    return _vrai_replace(a, b)


os.replace = replace_capricieux
I.noter("sauvegarde ratée", "essai.json", OSError("disque plein (essai)"), "Essai d'écriture retentée.", module="essai")
fin = time.time() + 5
while time.time() < fin and not any(k.startswith("essai|") for k in sur_disque()):
    time.sleep(0.1)
os.replace = _vrai_replace
verifier(any(k.startswith("essai|") for k in sur_disque()),
         "écriture ratée deux fois : retentée, l'incident est bien sur le disque", list(sur_disque()))

# ---- 2. fermeture brutale (os._exit) juste après un incident en attente : il est écrit quand même
script = os.path.join(DONNEES, "brutal.py")
open(script, "w", encoding="utf-8").write(textwrap.dedent(f"""
    import os, sys
    sys.path.insert(0, {RACINE!r})
    import jarvis_incidents as I
    I.noter("sauvegarde ratée", "brutal.json", "essai", module="brutal")   # écrit tout de suite (nouveau)
    I.noter("sauvegarde ratée", "brutal.json", "essai", module="brutal")   # en attente (30 s)
    I.noter("sauvegarde ratée", "brutal.json", "essai", module="brutal")
    I.sortir(0)                                                           # comme le réacteur qu'on ferme
"""))
env = dict(os.environ, JARVIS_DONNEES_ESSAI=DONNEES)
r = subprocess.run([sys.executable, script], capture_output=True, text=True, timeout=60, env=env)
I._incidents = None
fiche = sur_disque().get("brutal|sauvegarde ratée|brutal.json") or {}
verifier(r.returncode == 0 and fiche.get("nombre") == 3, "fermeture brutale : les 3 incidents sont sur le disque",
         (r.returncode, fiche.get("nombre"), r.stderr[-200:]))

# ---- 3. plus aucun os._exit direct là où Jarvis se ferme
for nom in ("jarvis_reacteur.py", "jarvis_affichage.py", "jarvis_claude.py"):
    source = open(os.path.join(RACINE, nom), encoding="utf-8").read()
    directs = [l.strip() for l in source.splitlines() if re.search(r"(?<![\w.])os\._exit\(", l) and not l.strip().startswith("#")]
    verifier(not directs, f"{nom} : plus d'os._exit direct (le carnet est écrit avant)", directs)

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
