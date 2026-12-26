# -*- coding: utf-8 -*-
"""2.23, lot 35 (n° 259) : heure, date, météo, MIC, VOX et « Micro coupé » lisibles devant une fenêtre blanche.
Le vrai dessin du réacteur, avec une météo fictive ; la forme des cadrans et le reste du réacteur ne changent pas."""
import os, socket, sys, tempfile, time
import numpy as np
RACINE = os.environ.get("JARVIS_BAC_SOURCE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE); os.chdir(RACINE); sys.stdout.reconfigure(encoding="utf-8")
socket.socket.bind = lambda *a, **k: None; socket.socket.listen = lambda *a, **k: None
import jarvis_rapports as _rap; _rap.FICHIER = os.path.join(tempfile.mkdtemp(), "rapports.json")      # jamais le vrai fichier des rapports (il était créé sur un PC neuf)
import jarvis_reacteur as r, jarvis_affichage as A, jarvis_claude, pygame
r.FICHIER_POSITION = os.path.join(tempfile.mkdtemp(), "position.txt")
open(r.FICHIER_POSITION, "w").write("200,300,2")
ok = []
def v(cond, quoi, detail=""):
    ok.append(bool(cond)); print("  ok  " if cond else "  NON ", quoi, detail, flush=True)
aff = A.Affichage(r); zones = []; vraie = aff._montrer
def montrer():
    zones[:] = list(aff.__dict__.get("_fonds_lisibles") or []); vraie()
def tourner(sec):
    fin = time.time() + sec
    while time.time() < fin:
        aff._evenements(); aff.meteo = (17, 3); aff.image(); montrer(); time.sleep(1 / 60)
def lum(c): return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]
def contraste(zone):
    """Écart de lumière entre le texte (les points les plus clairs) et son fond, devant une fenêtre blanche."""
    fs = aff._compo.derniere_surface; x0, y0, x1, y1 = zone
    rgb = pygame.surfarray.array3d(fs)[x0:x1, y0:y1].astype(float); a = pygame.surfarray.array_alpha(fs)[x0:x1, y0:y1].astype(float)[..., None] / 255
    img = lum(rgb + 243 * (1 - a)); plein = a[..., 0] > 0.85
    return (np.percentile(img[plein], 97) - np.percentile(img[plein], 30)) if plein.sum() > 50 else 0.0, plein.mean()
jarvis_claude.micro_coupe = jarvis_claude.micro_total = False; r.etat_actuel = "veille"; tourner(3.0)
if not aff._douce or not getattr(aff, "_holo_doux", False):
    print("réacteur simple sur ce PC : son fond est déjà plein, rien à vérifier"); os._exit(0)
v(len(zones) == 6, "deux cadrans, deux étiquettes, MIC et VOX ont leur fond", len(zones))
for i, z in enumerate(zones):
    c, part = contraste(z); v(c > 45 and part > 0.55, f"zone {i + 1} lisible sur du blanc", f"écart {c:.0f}, partie pleine {part:.2f}")
rond = max(zones, key=lambda z: (z[3] - z[1]) * (z[2] - z[0]))
coin = pygame.surfarray.array_alpha(aff._compo.derniere_surface)[rond[0]:rond[0] + 6, rond[3] - 6:rond[3]]
v(coin.max() < 200, "le cadran reste rond : ses coins ne sont pas remplis", int(coin.max()))
jarvis_claude.micro_coupe = jarvis_claude.micro_total = True; tourner(1.5)
v(len(zones) == 8, "« Micro coupé » et sa pastille aussi", len(zones))
bandeau = max(zones, key=lambda z: z[2] - z[0]); c, part = contraste(bandeau); v(c > 90 and part > 0.9, "« Micro coupé » bien lisible", f"écart {c:.0f}, {part:.2f}")
jarvis_claude.micro_coupe = jarvis_claude.micro_total = False; tourner(0.8)
v(len(zones) == 6, "les fonds repartent avec les textes", len(zones))
print(sum(ok), "/", len(ok)); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
