# -*- coding: utf-8 -*-
"""Lance la recherche de textes coupés des Réglages pour plusieurs écrans et échelles Windows (hors écran)."""
import os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
CAS = [("1.0", "1366x768"), ("1.25", "1366x768"), ("1.25", "1920x1080"), ("1.5", "1920x1080"), ("1.75", "2560x1440"),
       ("2.0", "2560x1440"), ("1.0", "1280x720"), ("1.5", "1366x768")]
mauvais = 0
for ech, ecran in CAS:
    env = dict(os.environ, ESSAI_ECHELLE=ech, ESSAI_ECRAN=ecran, PYTHONIOENCODING="utf-8")
    p = subprocess.run([sys.executable, os.path.join(ICI, "essai_textes_coupes_reglages.py"), "normale"], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=400, creationflags=0x08000000)
    lignes = [l for l in p.stdout.splitlines() if l.startswith(("COUPÉ", "ERREUR", "pages")) or "coupé(s)" in l]
    print(f"--- échelle {ech}, écran {ecran}")
    print("\n".join(lignes) or p.stdout[-500:] + p.stderr[-500:])
    mauvais += p.returncode != 0
print(f"{len(CAS) - mauvais} / {len(CAS)} configurations sans texte coupé.")
