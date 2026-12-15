# -*- coding: utf-8 -*-
"""Gardien 1.67 avec de VRAIS processus (un faux Jarvis de 3 lignes), dans un dossier provisoire (mkdtemp) :
un processus figé est arrêté pour de bon, un code de sortie est rendu tel quel. Rien ne touche le vrai Jarvis."""
import io, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_gardien as g
sys.stdout.reconfigure(encoding="utf-8")
d = tempfile.mkdtemp()
g.DOSSIER = d
ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


faux = os.path.join(d, "faux_jarvis.py")
io.open(faux, "w", encoding="utf-8").write(
    "import time\nopen(r'%s', 'w').write('x')\ntime.sleep(120)\n" % os.path.join(d, g.BATTEMENT))
g.FIGE_APRES, g.PAS = 3, 1
t0 = time.time()
vrai = subprocess.Popen([sys.executable, faux], creationflags=0x08000000)
bl = []
resultat = g.surveiller(vrai, t0, bl)
duree = time.time() - t0
verifier(resultat == "blocage" and vrai.poll() is not None and 3 <= duree < 30 and len(bl) == 1,
         f"vrai processus figé : arrêté par le gardien au bout de {duree:.0f} s (seuil d'essai : 3 s)")
verifier("figé" in io.open(os.path.join(d, "jarvis.log"), encoding="utf-8").read(), "le journal dit que Jarvis était figé")

# un processus qui bat régulièrement n'est jamais arrêté
io.open(faux, "w", encoding="utf-8").write(
    "import time\nfor i in range(8):\n    open(r'%s', 'w').write('x')\n    time.sleep(1)\n" % os.path.join(d, g.BATTEMENT))
t0 = time.time()
vivant = subprocess.Popen([sys.executable, faux], creationflags=0x08000000)
verifier(g.surveiller(vivant, t0, []) == 0 and time.time() - t0 >= 7, "vrai processus qui bat chaque seconde : laissé tranquille jusqu'au bout")
g.FIGE_APRES, g.PAS = 300, 5
code3 = subprocess.Popen([sys.executable, "-c", "import sys; sys.exit(3)"], creationflags=0x08000000)
verifier(g.surveiller(code3, time.time(), []) == 3, "vrai processus qui demande un redémarrage : code 3 rendu tel quel")
print(f"\n{ok} / {total} essais réussis.")
