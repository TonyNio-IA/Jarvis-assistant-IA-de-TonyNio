# -*- coding: utf-8 -*-
"""Lance la recherche de textes coupés des Réglages pour plusieurs écrans et échelles Windows (hors écran)."""
import os, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
CAS = [("1.0", "1366x768"), ("1.25", "1366x768"), ("1.25", "1920x1080"), ("1.5", "1920x1080"), ("1.75", "2560x1440"),
       ("2.0", "2560x1440"), ("1.0", "1280x720"), ("1.5", "1366x768"), ("1.0", "1024x768")]
mauvais = 0
for ech, ecran in CAS:
    # Le bac des anciens essais simule le lancement de programmes. Il faut ici
    # ouvrir les vraies fenêtres hors écran et mesurer les libellés de chaque page.
    with tempfile.TemporaryDirectory(prefix="jarvis-taille-") as espace:
        env = dict(os.environ, ESSAI_ECHELLE=ech, ESSAI_ECRAN=ecran, PYTHONIOENCODING="utf-8",
                   JARVIS_DONNEES_ESSAI=espace, JARVIS_ESSAI_DONNEES_VIERGES="1", JARVIS_SANS_COFFRE="1",
                   TEMP=espace, TMP=espace, TMPDIR=espace)
        p = subprocess.run([sys.executable, os.path.join(ICI, "essai_textes_coupes_reglages.py"), "normale"], env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=400, creationflags=0x08000000)
    lignes = [l for l in p.stdout.splitlines() if l.startswith(("COUPÉ", "ERREUR", "pages")) or "coupé(s)" in l]
    print(f"--- échelle {ech}, écran {ecran}")
    print("\n".join(lignes) or p.stdout[-500:] + p.stderr[-500:])
    complet = (any(l.startswith("pages vues : 8 |") for l in lignes)
               and "0 texte(s) coupé(s)." in lignes and not any(l.startswith(("COUPÉ", "ERREUR")) for l in lignes))
    if p.returncode != 0 or not complet:
        print(f"NON affichage {ecran} à l'échelle {ech} (code {p.returncode}, complet : {complet})")
        mauvais += 1
print(f"{len(CAS) - mauvais} / {len(CAS)} configurations sans texte coupé.")
sys.exit(1 if mauvais else 0)
