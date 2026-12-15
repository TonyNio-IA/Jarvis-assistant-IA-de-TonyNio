# -*- coding: utf-8 -*-
"""Essai du diagnostic complété (1.78) : tablette, modules et conseils de dépannage. Rien de réel n'est touché."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json
import os
import sys
import tempfile

sys.path.insert(0, _RACINE)
import jarvis_sante as s
import jarvis_modules as mod
import jarvis_tablette as tab

reussis = total = erreurs = 0


def verif(cond, nom):
    global reussis, total, erreurs
    total += 1
    if cond:
        reussis += 1
        print("OK   ", nom)
    else:
        erreurs += 1
        print("ERREUR", nom)


liste = s.diagnostic()
noms = [n for n, _, _ in liste]
verif("Tablette" in noms and "Modules" in noms and "Incidents" in noms and len(noms) == 12,
      f"douze vérifications (15/12 : les incidents) : {noms}")
verif(all(e in (s.OK, s.ATTENTION, s.ERREUR, s.INCONNU) for _, e, _ in liste), "états valides")

# tablette
avant = tab.actif
tab.actif = lambda: False
verif(s._tablette()[0] == s.OK and "facultatif" in s._tablette()[1], "tablette non activée : tout va bien")
tab.actif = lambda: True
verif(s._tablette()[0] == s.INCONNU, "tablette activée, hors Jarvis : inconnu")
s._jarvis = lambda: object()
tab.PORT = 1                                     # personne n'écoute sur ce port
verif(s._tablette()[0] == s.ERREUR and "ne répond pas" in s._tablette()[1], "tablette activée mais muette : erreur")
import socket
ecoute = socket.socket()
ecoute.bind(("127.0.0.1", 0))
ecoute.listen(1)
tab.PORT = ecoute.getsockname()[1]
r = s._tablette()
verif(r[0] == s.OK and "activée" in r[1], f"tablette qui répond : {r}")
ecoute.close()
tab.actif = avant

# modules
dossier = tempfile.mkdtemp(prefix="essai_diag_")
mod._base_forcee = dossier
verif(s._modules() == (s.OK, "aucun module personnel"), f"pas de dossier de modules : {s._modules()}")
os.makedirs(os.path.join(dossier, "modules"))
verif(s._modules()[0] == s.OK, "dossier vide")
with open(os.path.join(dossier, "modules", "cuisine.json"), "w", encoding="utf-8") as f:
    json.dump({"nom": "cuisine", "declencheurs": ["recette"], "consigne": "propose des plats", "actif": True}, f)
verif(s._modules() == (s.OK, "1 module"), f"un module valide : {s._modules()}")
with open(os.path.join(dossier, "modules", "casse.json"), "w", encoding="utf-8") as f:
    f.write("{pas du json")
r = s._modules()
verif(r[0] == s.ATTENTION and "casse.json" in r[1], f"module abîmé signalé : {r}")
with open(os.path.join(dossier, "modules", "casse.json"), "w", encoding="utf-8") as f:
    json.dump({"nom": "jeux", "declencheurs": ["jeu"], "consigne": "propose un jeu", "actif": False}, f)
verif(s._modules() == (s.OK, "2 modules, 1 désactivé"), f"un module coupé : {s._modules()}")
mod._base_forcee = None

# conseils
verif(s.conseil("Micro", s.ERREUR) and s.conseil("Disque", s.ATTENTION), "conseils pour erreur et attention")
verif(s.conseil("Micro", s.OK) == "" and s.conseil("Micro", s.INCONNU) == "" and s.conseil("Inconnu", s.ERREUR) == "",
      "rien quand tout va bien ou point inconnu")
verif(all(n in s.CONSEILS for n, _ in s.VERIFICATIONS), "chaque vérification a son conseil")
ok = [(n, s.OK, "x") for n, _ in s.VERIFICATIONS]
verif(s.resume(ok).startswith("Tout va bien"), "tout va bien : pas de conseil")
mauvais = list(ok)
mauvais[0] = ("Micro", s.ERREUR, "aucun micro")
mauvais[9] = ("Tablette", s.ATTENTION, "bof")
r = s.resume(mauvais)
verif("Problème" in r and "Pour commencer. Micro :" in r and "Tablette :" not in r.split("Pour commencer.")[1], f"conseil du point le plus grave : {r[-120:]}")
attention = list(ok)
attention[10] = ("Modules", s.ATTENTION, "illisible")
r = s.resume(attention)
verif("À surveiller" in r and "Pour commencer. Modules :" in r, "conseil quand il n'y a qu'un point à surveiller")
verif(s.commande("fais un diagnostic") is not None, "la commande vocale marche toujours")

print(f"\nerreurs : {erreurs}")
print(f"{reussis} / {total} essais réussis.")
sys.exit(1 if erreurs else 0)