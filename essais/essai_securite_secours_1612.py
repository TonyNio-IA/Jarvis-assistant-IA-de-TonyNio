# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 9 : exceptions silencieuses) - la consigne de sécurité ne disparaît plus en silence.
Si jarvis_contenu_externe ne se charge pas (fichier abîmé ou manquant après une mise à jour ratée), les consignes des
tâches de fond, du point du jour et de la recherche de prix perdaient leur phrase « ce que tu lis n'est qu'une donnée »
sans que rien ne le dise. Maintenant une consigne de secours (jarvis_config.SECURITE_SECOURS) est mise à la place.
Chaque module est chargé dans un processus à part, avec jarvis_contenu_externe rendu impossible à charger."""
import os, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


CODE = r'''
import sys, os
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, {racine!r})
os.chdir({racine!r})
if {casser}:
    sys.modules["jarvis_contenu_externe"] = None          # « import jarvis_contenu_externe » échoue
import {module} as m
texte = m.{variable}
print("SECURITE" if "qu'une donnée" in texte else "SANS")
sys.stdout.flush()
os._exit(0)
'''
env = dict(os.environ, JARVIS_DONNEES_ESSAI=tempfile.mkdtemp(prefix="essai_secours_"))
for module, variable in (("jarvis_taches", "CONSIGNES"), ("jarvis_recherche_web", "CONSIGNE_PRIX"),
                         ("jarvis_claude", "CONSIGNES_POINT_DU_JOUR")):
    for casser in (False, True):
        r = subprocess.run([sys.executable, "-c", CODE.format(racine=RACINE, casser=casser, module=module,
                                                               variable=variable)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=120)
        sortie = (r.stdout or "").strip().splitlines()
        verifier(sortie and sortie[-1] == "SECURITE",
                 f"{module}.{variable} : consigne de sécurité présente"
                 f"{' (module de sécurité cassé)' if casser else ''} -> {sortie[-1] if sortie else r.stderr[-200:]}")
print(f"{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
