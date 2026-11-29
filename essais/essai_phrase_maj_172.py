# -*- coding: utf-8 -*-
"""La phrase dite après la mise à jour vers la 1.72 (sans réseau : les notes et la version sont simulées)."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_maj, jarvis_enfant
bons = faux = 0


def v(nom, c, d=""):
    global bons, faux
    bons += bool(c); faux += not c
    print("  ok   " if c else "  ÉCHEC", nom, d)


jarvis_maj.FICHIER_SUIVI = os.path.join(tempfile.mkdtemp(), "suivi.json")
jarvis_maj.notes_de = lambda v: "- **Thème** : x\n"
jarvis_maj.notes_depuis = lambda a, b: []
jarvis_maj.oublier_echecs = lambda: None


def bilan(depuis, actuelle):
    jarvis_maj.version_actuelle = lambda: actuelle
    with open(jarvis_maj.FICHIER_SUIVI, "w") as f:
        json.dump({"depuis": depuis, "vers": actuelle}, f)
    return jarvis_maj.bilan_au_demarrage()


r = bilan("1.71", "1.72")
v("1.71 -> 1.72 : phrase du chat", r and "le créateur de Jarvis répond maintenant en direct" in r and "Les nouveautés" not in r, r)
v("commence par le bilan", r.startswith("Mise à jour terminée : je suis maintenant en version 1.72."))
r = bilan("1.47", "1.72")
v("1.47 -> 1.72 : phrase du chat aussi", "répond maintenant en direct" in r)
r = bilan("1.72", "1.73")
v("1.72 -> 1.73 : plus la phrase (dite une seule fois)", "répond maintenant en direct" not in r and "Les nouveautés : thème" in r, r)
r = bilan("1.70", "1.71")
v("1.70 -> 1.71 : inchangé", "répond maintenant en direct" not in r)
vrai = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
r = bilan("1.71", "1.72")
v("mode enfant : pas de phrase du chat", "répond maintenant en direct" not in r, r)
jarvis_enfant.actif = vrai
print(f"\n{bons} bons, {faux} échecs")
sys.exit(1 if faux else 0)
