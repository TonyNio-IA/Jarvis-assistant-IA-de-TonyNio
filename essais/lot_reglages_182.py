# -*- coding: utf-8 -*-
"""Lance, sur le bureau caché, tous les essais qui touchent aux Réglages ; résume la dernière ligne de chacun."""
import os, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "sortie", "lot_reglages")
os.makedirs(SORTIE, exist_ok=True)
ESSAIS = sys.argv[1:] or """essai_menus_reglages_182 essai_textes_coupes_reglages essai_reglages essai_reglages_clavier_170
essai_reglages_persistance essai_apparence_ui_178 essai_assistants_178 essai_categories_178 essai_petit_ecran_178
essai_theme_graphite_170 essai_fenetres_theme_170 essai_onglet_conversation essai_maj_bouton essai_fenetre_thread
essai_desinstaller_ui_170 essai_caractere_181""".split()
for nom in ESSAIS:
    out = os.path.join(SORTIE, nom + ".txt")
    t = time.time()
    try:
        p = subprocess.run([sys.executable, os.path.join(ICI, "lancer_cache.py"), out, os.path.join(ICI, nom + ".py")],
                           timeout=420, creationflags=0x08000000)
        code = p.returncode
    except subprocess.TimeoutExpired:
        code = "temps dépassé"
    try:
        lignes = [l.strip() for l in open(out, encoding="utf-8", errors="replace") if l.strip()]
    except OSError:
        lignes = []
    fin = next((l for l in reversed(lignes) if "réussi" in l or "/" in l and "essai" in l.lower()), lignes[-1] if lignes else "")
    print(f"{nom:<34} code {code} | {time.time() - t:5.0f} s | {fin[:110]}", flush=True)
